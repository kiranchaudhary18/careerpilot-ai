"use client";

import * as React from "react";
import {
  AlertCircle,
  BookOpen,
  FileText,
  Loader2,
  Search,
  Send,
  Trash2,
  UploadCloud,
} from "lucide-react";
import { PageHeader } from "@/components/shared/PageHeader";
import { EmptyState } from "@/components/shared/EmptyState";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import {
  Card,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/Card";
import { apiRequest } from "@/lib/api-client";
import type {
  KnowledgeChatResponse,
  KnowledgeDocumentRecord,
  KnowledgeSearchResponse,
  PaginatedResponse,
} from "@/types/api";

export default function KnowledgeBasePage() {
  const fileRef = React.useRef<HTMLInputElement>(null);
  const [docs, setDocs] = React.useState<KnowledgeDocumentRecord[]>([]);
  const [docType, setDocType] = React.useState("technical_learning");

  const [searchQuery, setSearchQuery] = React.useState("");
  const [searchMode, setSearchMode] = React.useState<"keyword" | "hybrid" | "semantic">("keyword");
  const [searchResult, setSearchResult] = React.useState<KnowledgeSearchResponse | null>(null);

  const [question, setQuestion] = React.useState("");
  const [chatAnswer, setChatAnswer] = React.useState<KnowledgeChatResponse | null>(null);

  const [loading, setLoading] = React.useState(true);
  const [uploading, setUploading] = React.useState(false);
  const [searching, setSearching] = React.useState(false);
  const [asking, setAsking] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);
  const [notice, setNotice] = React.useState<string | null>(null);

  const loadDocs = React.useCallback(async () => {
    setLoading(true);
    try {
      const docsRes = await apiRequest<PaginatedResponse<KnowledgeDocumentRecord>>(
        "/api/v1/knowledge/documents?page_size=50"
      );
      setDocs(docsRes.items);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load knowledge documents.");
    } finally {
      setLoading(false);
    }
  }, []);

  React.useEffect(() => {
    let active = true;
    (async () => {
      try {
        const docsRes = await apiRequest<PaginatedResponse<KnowledgeDocumentRecord>>(
          "/api/v1/knowledge/documents?page_size=50"
        );
        if (!active) return;
        setDocs(docsRes.items);
      } catch (err) {
        if (active) {
          setError(err instanceof Error ? err.message : "Failed to load knowledge documents.");
        }
      } finally {
        if (active) setLoading(false);
      }
    })();
    return () => {
      active = false;
    };
  }, []);

  const handleUpload = async (file: File | undefined) => {
    if (!file) return;
    setError(null);
    setNotice(null);
    const form = new FormData();
    form.append("file", file);
    form.append("document_type", docType);

    setUploading(true);
    try {
      const created = await apiRequest<KnowledgeDocumentRecord>("/api/v1/knowledge/documents/upload", {
        method: "POST",
        body: form,
      });
      setNotice(`Uploaded and ingested "${created.original_filename}".`);
      if (fileRef.current) fileRef.current.value = "";
      await loadDocs();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Document upload failed.");
    } finally {
      setUploading(false);
    }
  };

  const handleDelete = async (id: string) => {
    setError(null);
    try {
      await apiRequest(`/api/v1/knowledge/documents/${encodeURIComponent(id)}`, { method: "DELETE" });
      await loadDocs();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to delete document.");
    }
  };

  const handleSearch = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!searchQuery.trim()) return;
    setError(null);
    setSearching(true);
    try {
      const resp = await apiRequest<KnowledgeSearchResponse>("/api/v1/knowledge/search", {
        method: "POST",
        body: { query: searchQuery.trim(), mode: searchMode, top_k: 5 },
      });
      setSearchResult(resp);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Knowledge search failed.");
    } finally {
      setSearching(false);
    }
  };

  const handleAsk = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!question.trim()) return;
    setError(null);
    setAsking(true);
    try {
      const resp = await apiRequest<KnowledgeChatResponse>("/api/v1/knowledge/chat", {
        method: "POST",
        body: { question: question.trim(), document_ids: [] },
      });
      setChatAnswer(resp);
    } catch (err) {
      setError(err instanceof Error ? err.message : "RAG chat failed.");
    } finally {
      setAsking(false);
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Knowledge Base"
        description="Upload PDF, DOCX, or TXT study materials, search chunks, and ask grounded questions with source citations."
      />

      {error && (
        <div role="alert" className="flex items-start gap-2.5 rounded-xl border border-dashed border-sage/60 bg-cream-muted px-4 py-3 text-sm text-olive">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-olive" />
          <span>{error}</span>
        </div>
      )}
      {notice && (
        <div role="status" className="rounded-xl border border-sage/35 bg-sage/10 px-4 py-3 text-sm text-olive">
          {notice}
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-12">
        <Card className="lg:col-span-5 space-y-4">
          <CardHeader className="mb-0">
            <div>
              <CardTitle>Upload Document</CardTitle>
              <CardDescription>PDF, DOCX, or TXT · Scoped to your account</CardDescription>
            </div>
          </CardHeader>
          <select
            value={docType}
            onChange={(e) => setDocType(e.target.value)}
            className="h-10 w-full rounded-lg border border-olive/24 bg-cream-muted px-3 text-sm text-olive"
          >
            <option value="technical_learning">Technical Learning</option>
            <option value="interview_prep">Interview Prep</option>
            <option value="career_guidance">Career Guidance</option>
            <option value="job_description">Job Description</option>
            <option value="other">Other</option>
          </select>
          <input
            ref={fileRef}
            type="file"
            accept=".pdf,.docx,.txt"
            className="hidden"
            onChange={(e) => void handleUpload(e.target.files?.[0])}
          />
          <Button
            variant="primary"
            fullWidth
            disabled={uploading}
            onClick={() => fileRef.current?.click()}
          >
            {uploading ? <Loader2 className="h-4 w-4 animate-spin" /> : <UploadCloud className="h-4 w-4" />}
            {uploading ? "Uploading & Ingesting..." : "Choose File & Upload"}
          </Button>

          <div className="border-t border-olive/14 pt-4 space-y-2">
            <p className="text-xs font-semibold uppercase tracking-wider text-olive/70">
              Your Documents ({docs.length})
            </p>
            {loading ? (
              <p className="text-xs text-olive/70">Loading documents...</p>
            ) : docs.length === 0 ? (
              <p className="text-xs text-olive/68">No knowledge documents uploaded yet.</p>
            ) : (
              docs.map((d) => (
                <div key={d.id} className="flex items-center justify-between gap-2 rounded-lg border border-olive/14 bg-cream px-3 py-2 text-xs">
                  <div className="flex items-center gap-2 min-w-0">
                    <FileText className="h-4 w-4 shrink-0 text-olive/70" />
                    <div className="min-w-0">
                      <p className="truncate font-semibold text-olive">{d.original_filename}</p>
                      <p className="text-[11px] text-olive/65">
                        {d.processing_status} · {d.total_chunks ?? 0} chunks
                      </p>
                    </div>
                  </div>
                  <button
                    type="button"
                    onClick={() => void handleDelete(d.id)}
                    aria-label="Delete document"
                    className="rounded p-1 text-olive/65 hover:bg-sage/12 cursor-pointer"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                </div>
              ))
            )}
          </div>
        </Card>

        <div className="space-y-6 lg:col-span-7">
          <Card className="space-y-4">
            <CardHeader className="mb-0">
              <div>
                <CardTitle>Ask Your Knowledge Base</CardTitle>
                <CardDescription>Grounded AI answers with source citations</CardDescription>
              </div>
            </CardHeader>
            <form onSubmit={(e) => void handleAsk(e)} className="flex gap-2">
              <input
                type="text"
                value={question}
                onChange={(e) => setQuestion(e.target.value)}
                placeholder="Ask a question grounded in your uploaded documents..."
                className="h-10 flex-1 rounded-lg border border-olive/24 bg-cream-muted px-3 text-sm text-olive placeholder:text-olive/50"
              />
              <Button type="submit" variant="primary" disabled={asking || !question.trim()}>
                {asking ? <Loader2 className="h-4 w-4 animate-spin" /> : <Send className="h-4 w-4" />}
                Ask
              </Button>
            </form>

            {chatAnswer && (
              <div className="rounded-xl border border-olive/16 bg-cream p-4 space-y-3 text-xs">
                <div className="flex items-center justify-between">
                  <span className="font-semibold text-olive">Answer</span>
                  <Badge variant={chatAnswer.has_sufficient_context ? "lime" : "warning"}>
                    {chatAnswer.has_sufficient_context ? "Grounded" : "Insufficient Context"}
                  </Badge>
                </div>
                <p className="text-sm text-olive/90 leading-relaxed whitespace-pre-wrap">
                  {chatAnswer.answer}
                </p>
                {chatAnswer.sources.length > 0 && (
                  <div className="border-t border-olive/14 pt-3 space-y-2">
                    <p className="font-semibold text-olive/75 uppercase">Sources</p>
                    {chatAnswer.sources.map((s, i) => (
                      <div key={i} className="rounded-lg border border-olive/12 bg-cream-elevated p-2.5">
                        <p className="font-semibold text-olive">
                          {s.filename} {s.page_number ? `· p.${s.page_number}` : ""}
                        </p>
                        <p className="mt-1 text-olive/80">{s.supporting_excerpt}</p>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}
          </Card>

          <Card className="space-y-4">
            <CardHeader className="mb-0">
              <div>
                <CardTitle>Search Document Chunks</CardTitle>
                <CardDescription>Keyword, semantic, or hybrid RRF retrieval</CardDescription>
              </div>
            </CardHeader>
            <form onSubmit={(e) => void handleSearch(e)} className="flex flex-wrap gap-2">
              <input
                type="text"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Search keywords or concepts..."
                className="h-10 flex-1 min-w-[180px] rounded-lg border border-olive/24 bg-cream-muted px-3 text-sm text-olive placeholder:text-olive/50"
              />
              <select
                value={searchMode}
                onChange={(e) => setSearchMode(e.target.value as typeof searchMode)}
                className="h-10 rounded-lg border border-olive/24 bg-cream-muted px-3 text-xs text-olive"
              >
                <option value="keyword">Keyword</option>
                <option value="hybrid">Hybrid RRF</option>
                <option value="semantic">Semantic</option>
              </select>
              <Button type="submit" variant="secondary" disabled={searching || !searchQuery.trim()}>
                {searching ? <Loader2 className="h-4 w-4 animate-spin" /> : <Search className="h-4 w-4" />}
                Search
              </Button>
            </form>

            {searchResult && (
              searchResult.items.length === 0 ? (
                <EmptyState
                  icon={<BookOpen className="h-5 w-5" />}
                  title="No matching chunks found"
                  description="Try a different query or upload documents first."
                />
              ) : (
                <div className="space-y-2.5">
                  {searchResult.items.map((item) => (
                    <div key={item.chunk_id} className="rounded-lg border border-olive/14 bg-cream p-3 text-xs">
                      <div className="flex justify-between gap-2 mb-1">
                        <span className="font-semibold text-olive">{item.filename}</span>
                        <span className="text-olive/65">Score: {item.final_score.toFixed(3)}</span>
                      </div>
                      <p className="text-olive/85 leading-relaxed">{item.content}</p>
                    </div>
                  ))}
                </div>
              )
            )}
          </Card>
        </div>
      </div>
    </div>
  );
}
