"use client";

import * as React from "react";
import {
  AlertCircle,
  Eraser,
  Loader2,
  MessageSquare,
  Plus,
  Send,
  Sparkles,
  Trash2,
  Wrench,
  X,
} from "lucide-react";
import { PageHeader } from "@/components/shared/PageHeader";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { apiRequest, streamAssistantChatSSE } from "@/lib/api-client";
import type {
  ConversationDetail,
  ConversationMessage,
  ConversationSummary,
  PaginatedResponse,
} from "@/types/api";

const QUICK_PROMPTS = [
  "Get my career profile summary",
  "How can I improve my latest resume?",
  "Find matching jobs for my resume",
  "Generate Python backend interview questions",
];

export default function AssistantPage() {
  const messagesEndRef = React.useRef<HTMLDivElement>(null);
  const tempIdRef = React.useRef(0);

  const [conversations, setConversations] = React.useState<ConversationSummary[]>([]);
  const [activeId, setActiveId] = React.useState<string | null>(null);
  const [messages, setMessages] = React.useState<ConversationMessage[]>([]);
  const [draft, setDraft] = React.useState("");

  const [loadingList, setLoadingList] = React.useState(true);
  const [loadingMessages, setLoadingMessages] = React.useState(false);
  const [sending, setSending] = React.useState(false);
  const [activeTools, setActiveTools] = React.useState<Array<{ tool_name: string; status: string }>>([]);
  const [statusText, setStatusText] = React.useState<string | null>(null);
  const [error, setError] = React.useState<string | null>(null);
  const [historyOpen, setHistoryOpen] = React.useState(false);

  const loadConversations = React.useCallback(async () => {
    setLoadingList(true);
    try {
      const resp = await apiRequest<PaginatedResponse<ConversationSummary>>(
        "/api/v1/assistant/conversations?page_size=30"
      );
      setConversations(resp.items);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load conversations.");
    } finally {
      setLoadingList(false);
    }
  }, []);

  const loadConversationDetail = React.useCallback(async (conversationId: string) => {
    setLoadingMessages(true);
    setError(null);
    try {
      const detail = await apiRequest<ConversationDetail>(
        `/api/v1/assistant/conversations/${encodeURIComponent(conversationId)}?page_size=100`
      );
      setMessages(detail.messages);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load conversation messages.");
    } finally {
      setLoadingMessages(false);
    }
  }, []);

  React.useEffect(() => {
    let active = true;
    (async () => {
      try {
        const resp = await apiRequest<PaginatedResponse<ConversationSummary>>(
          "/api/v1/assistant/conversations?page_size=30"
        );
        if (active) setConversations(resp.items);
      } catch (err) {
        if (active) {
          setError(err instanceof Error ? err.message : "Failed to load conversations.");
        }
      } finally {
        if (active) setLoadingList(false);
      }
    })();
    return () => {
      active = false;
    };
  }, []);

  React.useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages.length, sending]);

  const handleSelectConversation = (id: string) => {
    setActiveId(id);
    setHistoryOpen(false);
    void loadConversationDetail(id);
  };

  const handleNewConversation = () => {
    setActiveId(null);
    setMessages([]);
    setActiveTools([]);
    setError(null);
    setHistoryOpen(false);
  };

  const handleDeleteConversation = async (id: string) => {
    try {
      await apiRequest(`/api/v1/assistant/conversations/${encodeURIComponent(id)}`, {
        method: "DELETE",
      });
      if (activeId === id) {
        setActiveId(null);
        setMessages([]);
      }
      await loadConversations();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to delete conversation.");
    }
  };

  const handleClearConversation = async () => {
    if (!activeId) return;
    try {
      await apiRequest(`/api/v1/assistant/conversations/${encodeURIComponent(activeId)}/clear`, {
        method: "POST",
      });
      setMessages([]);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to clear conversation.");
    }
  };

  const handleSend = async (overrideText?: string) => {
    const text = (overrideText ?? draft).trim();
    if (!text || sending) return;

    setError(null);
    setSending(true);
    setActiveTools([]);
    setStatusText("Connecting to LangGraph agent...");
    if (!overrideText) setDraft("");

    tempIdRef.current += 1;
    const seq = tempIdRef.current;
    const tempUserId = `temp-user-${seq}`;
    const tempAssistantId = `temp-ai-${seq}`;
    const nowIso = new Date().toISOString();

    setMessages((prev) => [
      ...prev,
      { id: tempUserId, role: "user", content: text, tool_name: null, created_at: nowIso },
      { id: tempAssistantId, role: "assistant", content: "", tool_name: null, created_at: nowIso },
    ]);

    let resolvedConvId = activeId;
    let streamError: string | null = null;

    try {
      await streamAssistantChatSSE(
        { message: text, conversation_id: activeId },
        (evt) => {
          if (evt.event === "status") {
            setStatusText(evt.message);
          } else if (evt.event === "tool") {
            setActiveTools((prev) => [...prev, { tool_name: evt.tool_name, status: evt.status }]);
          } else if (evt.event === "delta") {
            setMessages((prev) =>
              prev.map((m) =>
                m.id === tempAssistantId ? { ...m, content: m.content + evt.content } : m
              )
            );
          } else if (evt.event === "done") {
            resolvedConvId = evt.conversation_id;
          } else if (evt.event === "error") {
            streamError = evt.message;
          }
        }
      );

      if (streamError) {
        setError(streamError);
        setMessages((prev) => prev.filter((m) => m.id !== tempAssistantId || m.content.trim()));
      } else if (resolvedConvId) {
        setActiveId(resolvedConvId);
        await loadConversations();
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Assistant request failed.");
      setMessages((prev) => prev.filter((m) => m.id !== tempAssistantId));
    } finally {
      setSending(false);
      setStatusText(null);
    }
  };

  const renderHistory = () => (
    <div className="flex h-full flex-col bg-cream-muted">
      <div className="border-b border-olive/14 p-3">
        <Button variant="primary" fullWidth size="sm" onClick={handleNewConversation}>
          <Plus className="h-4 w-4" />
          New Conversation
        </Button>
      </div>
      <div className="flex-1 overflow-y-auto p-2 space-y-1">
        {loadingList ? (
          <div className="flex items-center gap-2 px-3 py-3 text-xs text-olive/70">
            <Loader2 className="h-3.5 w-3.5 animate-spin" />
            Loading history...
          </div>
        ) : conversations.length === 0 ? (
          <p className="px-3 py-3 text-xs text-olive/68">No saved conversations yet.</p>
        ) : (
          conversations.map((conv) => {
            const active = conv.id === activeId;
            return (
              <div
                key={conv.id}
                className={`flex items-center gap-1 rounded-lg px-2 py-2 ${
                  active ? "bg-olive text-cream" : "text-olive/85 hover:bg-sage/10"
                }`}
              >
                <button
                  type="button"
                  onClick={() => handleSelectConversation(conv.id)}
                  className="flex flex-1 items-center gap-2 min-w-0 text-left cursor-pointer"
                >
                  <MessageSquare className="h-4 w-4 shrink-0" />
                  <span className="truncate text-xs font-semibold">{conv.title}</span>
                </button>
                <button
                  type="button"
                  onClick={() => void handleDeleteConversation(conv.id)}
                  aria-label={`Delete ${conv.title}`}
                  className="rounded p-1 opacity-75 hover:opacity-100 cursor-pointer"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                </button>
              </div>
            );
          })
        )}
      </div>
    </div>
  );

  return (
    <div className="space-y-5">
      <PageHeader
        title="AI Career Assistant"
        description="Ask questions about your resume, job matches, skills, and interview preparation."
        badge={<Badge variant="lime">Career Mentor</Badge>}
        actions={
          <div className="flex items-center gap-2">
            {activeId && (
              <Button variant="secondary" size="sm" onClick={() => void handleClearConversation()}>
                <Eraser className="h-4 w-4" />
                Clear Chat
              </Button>
            )}
            <Button variant="secondary" size="sm" className="lg:hidden" onClick={() => setHistoryOpen(true)}>
              <MessageSquare className="h-4 w-4" />
              History
            </Button>
          </div>
        }
      />

      {error && (
        <div role="alert" className="flex items-start gap-2.5 rounded-xl border border-dashed border-sage/60 bg-cream-muted px-4 py-3 text-sm text-olive">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-olive" />
          <span>{error}</span>
        </div>
      )}

      <div className="grid min-h-[560px] overflow-hidden rounded-xl border border-olive/18 bg-cream-elevated lg:h-[calc(100vh-230px)] lg:grid-cols-12">
        <aside className="hidden border-r border-olive/14 lg:col-span-3 lg:block lg:overflow-hidden">
          {renderHistory()}
        </aside>

        <section className="flex flex-col lg:col-span-9 min-h-[540px] lg:min-h-0">
          <div className="flex items-center justify-between gap-3 border-b border-olive/14 px-5 py-3.5">
            <div className="flex items-center gap-2.5 min-w-0">
              <span className="inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-olive text-cream">
                <Sparkles className="h-4 w-4" />
              </span>
              <div className="min-w-0">
                <h2 className="truncate text-sm font-semibold text-olive">
                  {conversations.find((c) => c.id === activeId)?.title || "New conversation"}
                </h2>
                <p className="text-[11px] text-olive/68">
                  {statusText || "Connected to /api/v1/assistant/chat/stream"}
                </p>
              </div>
            </div>
            {activeTools.length > 0 && (
              <div className="hidden sm:flex flex-wrap gap-1.5">
                {activeTools.map((t, i) => (
                  <Badge key={i} variant="outline">
                    <Wrench className="h-3 w-3 mr-1" />
                    {t.tool_name} ({t.status})
                  </Badge>
                ))}
              </div>
            )}
          </div>

          <div className="flex-1 overflow-y-auto bg-cream px-4 py-5 sm:px-6 space-y-4">
            {loadingMessages ? (
              <div className="flex items-center justify-center gap-2 py-12 text-xs text-olive/70">
                <Loader2 className="h-4 w-4 animate-spin text-olive" />
                Loading messages...
              </div>
            ) : messages.length === 0 ? (
              <div className="py-12 text-center space-y-2">
                <p className="text-sm font-semibold text-olive">Ask CareerPilot AI anything</p>
                <p className="text-xs text-olive/70">
                  The agent automatically selects career tools and persists conversation history in PostgreSQL.
                </p>
              </div>
            ) : (
              messages.map((m) => {
                if (m.role === "tool") {
                  return (
                    <div key={m.id} className="flex justify-start">
                      <span className="inline-flex items-center gap-1.5 rounded-lg border border-olive/20 bg-cream-muted px-2.5 py-1 text-[11px] text-olive/75">
                        <Wrench className="h-3 w-3 text-olive" />
                        {m.content}
                      </span>
                    </div>
                  );
                }
                const isUser = m.role === "user";
                return (
                  <div key={m.id} className={`flex ${isUser ? "justify-end" : "justify-start"}`}>
                    <div
                      className={`max-w-[88%] sm:max-w-[75%] rounded-xl px-4 py-3 text-sm leading-relaxed ${
                        isUser
                          ? "bg-olive text-cream font-medium"
                          : "border border-olive/18 bg-cream-elevated text-olive"
                      }`}
                    >
                      <p className="whitespace-pre-wrap">{m.content || (sending ? "Thinking..." : "")}</p>
                    </div>
                  </div>
                );
              })
            )}
            <div ref={messagesEndRef} />
          </div>

          <div className="border-t border-olive/14 bg-cream-elevated px-4 pt-3 pb-2 sm:px-6">
            <div className="flex flex-wrap gap-2">
              {QUICK_PROMPTS.map((prompt) => (
                <button
                  key={prompt}
                  type="button"
                  disabled={sending}
                  onClick={() => void handleSend(prompt)}
                  className="rounded-lg border border-olive/24 bg-cream px-3 py-1.5 text-xs font-medium text-olive hover:border-sage hover:text-olive cursor-pointer disabled:opacity-50"
                >
                  {prompt}
                </button>
              ))}
            </div>
          </div>

          <div className="bg-cream-elevated px-4 pb-4 pt-2 sm:px-6">
            <div className="flex items-end gap-2 rounded-xl border border-olive/24 bg-cream-muted p-2 focus-within:border-sage">
              <textarea
                rows={1}
                value={draft}
                onChange={(e) => setDraft(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === "Enter" && !e.shiftKey) {
                    e.preventDefault();
                    void handleSend();
                  }
                }}
                placeholder="Ask about your resume, job matches, roadmap, or interviews..."
                disabled={sending}
                className="max-h-32 min-h-[36px] flex-1 resize-none bg-transparent py-2 text-sm text-olive placeholder:text-olive/50 focus:outline-none"
              />
              <Button variant="primary" size="sm" onClick={() => void handleSend()} disabled={!draft.trim() || sending} className="h-9 px-3.5">
                {sending ? <Loader2 className="h-4 w-4 animate-spin" /> : <Send className="h-4 w-4" />}
                <span className="hidden sm:inline">{sending ? "Streaming" : "Send"}</span>
              </Button>
            </div>
          </div>
        </section>
      </div>

      {historyOpen && (
        <div className="fixed inset-0 z-50 lg:hidden" role="dialog" aria-modal="true">
          <div className="fixed inset-0 bg-cream-muted/80" onClick={() => setHistoryOpen(false)} />
          <div className="fixed inset-y-0 left-0 z-10 w-[280px] max-w-[85vw] border-r border-olive/20 bg-cream-muted">
            <div className="flex items-center justify-between border-b border-olive/14 px-4 py-3.5">
              <span className="text-sm font-semibold text-olive">Conversations</span>
              <button type="button" onClick={() => setHistoryOpen(false)} className="rounded-lg p-1 text-olive/70 cursor-pointer">
                <X className="h-4 w-4" />
              </button>
            </div>
            <div className="h-[calc(100%-53px)]">{renderHistory()}</div>
          </div>
        </div>
      )}
    </div>
  );
}
