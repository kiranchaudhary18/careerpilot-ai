"use client";

import * as React from "react";
import { useSearchParams } from "next/navigation";
import {
  AlertCircle,
  ArrowRight,
  CheckCircle2,
  History,
  Loader2,
  Mic,
  Play,
  Send,
  Trash2,
  Trophy,
} from "lucide-react";
import { VoiceInterviewRoom } from "@/components/interview/VoiceInterviewRoom";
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
import { Input } from "@/components/ui/Input";
import { Textarea } from "@/components/ui/Textarea";
import { apiRequest } from "@/lib/api-client";
import type {
  FinalInterviewReport,
  InterviewSessionDetail,
  InterviewSessionSummary,
  PaginatedResponse,
  ResumeRecord,
} from "@/types/api";

export function InterviewPrepClient() {
  const searchParams = useSearchParams();
  const initialRole = searchParams.get("role") || "Backend Software Engineer";
  const applyUrlParam = searchParams.get("applyUrl") || "";
  const applyCompanyParam = searchParams.get("company") || "";
  const applyProviderParam = searchParams.get("provider") || "";
  const hasSafeApplyJob = /^https?:\/\//i.test(applyUrlParam.trim());
  const jobApplyContext = React.useMemo(
    () =>
      hasSafeApplyJob
        ? {
            title: initialRole,
            company: applyCompanyParam || undefined,
            provider: applyProviderParam || undefined,
            applyUrl: applyUrlParam.trim(),
          }
        : null,
    [applyCompanyParam, applyProviderParam, applyUrlParam, hasSafeApplyJob, initialRole]
  );

  const [targetRole, setTargetRole] = React.useState(initialRole);
  const [interviewType, setInterviewType] = React.useState("mixed");
  const [difficulty, setDifficulty] = React.useState<"beginner" | "intermediate" | "advanced">("intermediate");
  const [maxQuestions, setMaxQuestions] = React.useState(5);
  const [resumes, setResumes] = React.useState<ResumeRecord[]>([]);
  const [selectedResumeId, setSelectedResumeId] = React.useState("");

  const [sessions, setSessions] = React.useState<InterviewSessionSummary[]>([]);
  const [activeSession, setActiveSession] = React.useState<InterviewSessionDetail | null>(null);
  const [report, setReport] = React.useState<FinalInterviewReport | null>(null);
  const [answerDraft, setAnswerDraft] = React.useState("");

  const [loading, setLoading] = React.useState(true);
  const [voiceMode, setVoiceMode] = React.useState(hasSafeApplyJob);
  const [busy, setBusy] = React.useState<string | null>(null);
  const [error, setError] = React.useState<string | null>(null);
  const [notice, setNotice] = React.useState<string | null>(null);

  const loadData = React.useCallback(async () => {
    setLoading(true);
    try {
      const [sessRes, resumesRes] = await Promise.all([
        apiRequest<PaginatedResponse<InterviewSessionSummary>>("/api/v1/interviews/sessions?page_size=20"),
        apiRequest<ResumeRecord[]>("/api/v1/resumes/").catch(() => [] as ResumeRecord[]),
      ]);
      setSessions(sessRes.items);
      setResumes(resumesRes);
      if (resumesRes.length > 0 && !selectedResumeId) {
        setSelectedResumeId(resumesRes[0].id);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load interview sessions.");
    } finally {
      setLoading(false);
    }
  }, [selectedResumeId]);

  React.useEffect(() => {
    let active = true;
    (async () => {
      try {
        const [sessRes, resumesRes] = await Promise.all([
          apiRequest<PaginatedResponse<InterviewSessionSummary>>("/api/v1/interviews/sessions?page_size=20"),
          apiRequest<ResumeRecord[]>("/api/v1/resumes/").catch(() => [] as ResumeRecord[]),
        ]);
        if (!active) return;
        setSessions(sessRes.items);
        setResumes(resumesRes);
        if (resumesRes.length > 0) setSelectedResumeId(resumesRes[0].id);
      } catch (err) {
        if (active) setError(err instanceof Error ? err.message : "Failed to load interview sessions.");
      } finally {
        if (active) setLoading(false);
      }
    })();
    return () => {
      active = false;
    };
  }, []);

  const openSession = async (sessionId: string) => {
    setError(null);
    setNotice(null);
    setReport(null);
    setBusy("open");
    try {
      const detail = await apiRequest<InterviewSessionDetail>(
        `/api/v1/interviews/sessions/${encodeURIComponent(sessionId)}`
      );
      setActiveSession(detail);
      setAnswerDraft("");
      if (detail.has_report) {
        const rep = await apiRequest<FinalInterviewReport>(
          `/api/v1/interviews/sessions/${encodeURIComponent(sessionId)}/report`
        ).catch(() => null);
        setReport(rep);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load session.");
    } finally {
      setBusy(null);
    }
  };

  const handleStartSession = async () => {
    if (!targetRole.trim()) {
      setError("Enter a target role before starting an interview.");
      return;
    }
    setError(null);
    setNotice(null);
    setReport(null);
    setBusy("start");
    try {
      const detail = await apiRequest<InterviewSessionDetail>("/api/v1/interviews/sessions", {
        method: "POST",
        body: {
          target_role: targetRole.trim(),
          resume_id: selectedResumeId || undefined,
          interview_type: interviewType,
          difficulty,
          max_questions: maxQuestions,
          max_follow_up_depth: 2,
        },
      });
      setActiveSession(detail);
      setAnswerDraft("");
      setNotice("Mock interview started. Answer question 1 below.");
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to start mock interview.");
    } finally {
      setBusy(null);
    }
  };

  const handleSubmitAnswer = async () => {
    if (!activeSession || !answerDraft.trim()) return;
    const currentQ = activeSession.questions[activeSession.questions.length - 1];
    if (!currentQ || currentQ.answered) return;

    setError(null);
    setNotice(null);
    setBusy("answer");
    try {
      const resp = await apiRequest<{
        session_id: string;
        score: number;
        current_difficulty: string;
        recommend_follow_up: boolean;
      }>(`/api/v1/interviews/sessions/${encodeURIComponent(activeSession.id)}/answer`, {
        method: "POST",
        body: {
          question_id: currentQ.id,
          answer_text: answerDraft.trim(),
        },
      });
      setAnswerDraft("");
      setNotice(
        `Answer evaluated: ${resp.score}/10. Next difficulty: ${resp.current_difficulty}.`
      );
      await openSession(activeSession.id);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to evaluate answer.");
    } finally {
      setBusy(null);
    }
  };

  const handleNextQuestion = async () => {
    if (!activeSession) return;
    setError(null);
    setNotice(null);
    setBusy("next");
    try {
      await apiRequest(
        `/api/v1/interviews/sessions/${encodeURIComponent(activeSession.id)}/next-question`,
        { method: "POST" }
      );
      await openSession(activeSession.id);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to generate next question.");
    } finally {
      setBusy(null);
    }
  };

  const handleComplete = async () => {
    if (!activeSession) return;
    setError(null);
    setNotice(null);
    setBusy("complete");
    try {
      const rep = await apiRequest<FinalInterviewReport>(
        `/api/v1/interviews/sessions/${encodeURIComponent(activeSession.id)}/complete`,
        { method: "POST" }
      );
      setReport(rep);
      setNotice(`Interview completed. Final score: ${Math.round(rep.overall_score)}/100.`);
      await openSession(activeSession.id);
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to complete interview.");
    } finally {
      setBusy(null);
    }
  };

  const handleDeleteSession = async (id: string) => {
    setError(null);
    try {
      await apiRequest(`/api/v1/interviews/sessions/${encodeURIComponent(id)}`, {
        method: "DELETE",
      });
      if (activeSession?.id === id) {
        setActiveSession(null);
        setReport(null);
      }
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to delete session.");
    }
  };

  const latestQuestion =
    activeSession && activeSession.questions.length > 0
      ? activeSession.questions[activeSession.questions.length - 1]
      : null;

  if (voiceMode) {
    return (
      <VoiceInterviewRoom
        resumes={resumes}
        defaultResumeId={selectedResumeId}
        jobContext={jobApplyContext}
        onExit={() => setVoiceMode(false)}
        onSessionCompleted={() => {
          void loadData();
        }}
      />
    );
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title="Interview Preparation"
        description="Practice adaptive mock interviews with answer evaluation, follow-up questions, and scored feedback."
        badge={<Badge variant="lime">Mock Interviewer</Badge>}
        actions={
          <Button variant="primary" onClick={() => setVoiceMode(true)}>
            <Mic className="h-4 w-4" />
            Start Voice Interview
          </Button>
        }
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

      {/* Start new session */}
      <Card>
        <CardHeader className="mb-3">
          <div>
            <CardTitle>Start Adaptive Mock Interview</CardTitle>
            <CardDescription>Questions adapt to your performance and optional uploaded resume</CardDescription>
          </div>
        </CardHeader>
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5 lg:items-end">
          <Input
            label="Target Role"
            value={targetRole}
            onChange={(e) => setTargetRole(e.target.value)}
            placeholder="Backend Engineer"
          />
          <div>
            <label className="mb-1.5 block text-xs font-semibold text-olive">Interview Type</label>
            <select
              value={interviewType}
              onChange={(e) => setInterviewType(e.target.value)}
              className="h-10 w-full rounded-lg border border-olive/24 bg-cream-muted px-3 text-sm text-olive"
            >
              <option value="mixed">Mixed</option>
              <option value="technical">Technical</option>
              <option value="behavioral">Behavioral</option>
              <option value="dsa">DSA / Coding</option>
              <option value="system_design">System Design</option>
              <option value="ai_ml">AI / ML / LLM</option>
            </select>
          </div>
          <div>
            <label className="mb-1.5 block text-xs font-semibold text-olive">Difficulty</label>
            <select
              value={difficulty}
              onChange={(e) => setDifficulty(e.target.value as typeof difficulty)}
              className="h-10 w-full rounded-lg border border-olive/24 bg-cream-muted px-3 text-sm text-olive"
            >
              <option value="beginner">Beginner</option>
              <option value="intermediate">Intermediate</option>
              <option value="advanced">Advanced</option>
            </select>
          </div>
          <div>
            <label className="mb-1.5 block text-xs font-semibold text-olive">Resume (Optional)</label>
            <select
              value={selectedResumeId}
              onChange={(e) => setSelectedResumeId(e.target.value)}
              className="h-10 w-full rounded-lg border border-olive/24 bg-cream-muted px-3 text-sm text-olive"
            >
              <option value="">No resume attached</option>
              {resumes.map((r) => (
                <option key={r.id} value={r.id}>{r.original_filename}</option>
              ))}
            </select>
          </div>
          <Button variant="primary" onClick={() => void handleStartSession()} disabled={busy === "start"}>
            {busy === "start" ? (
              <>
                <Loader2 className="h-4 w-4 animate-spin" />
                Starting...
              </>
            ) : (
              <>
                <Play className="h-4 w-4" />
                Start Interview
              </>
            )}
          </Button>
        </div>
        <div className="mt-3 flex items-center gap-3 text-xs text-olive/70">
          <label htmlFor="max-q">Max questions:</label>
          <input
            id="max-q"
            type="number"
            min={2}
            max={12}
            value={maxQuestions}
            onChange={(e) => setMaxQuestions(Math.max(2, Math.min(12, Number(e.target.value) || 5)))}
            className="h-8 w-16 rounded-lg border border-olive/24 bg-cream-muted px-2 text-xs text-olive"
          />
        </div>
      </Card>

      {/* Active session workspace */}
      {activeSession && latestQuestion && (
        <div className="grid gap-6 lg:grid-cols-12 lg:items-start">
          <Card className="lg:col-span-7 space-y-5">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex flex-wrap items-center gap-2">
                <Badge variant="lime">{latestQuestion.category}</Badge>
                <Badge variant="default">{latestQuestion.difficulty}</Badge>
                {latestQuestion.is_follow_up && <Badge variant="outline">Follow-up</Badge>}
              </div>
              <span className="font-mono text-xs text-olive/70">
                Q{latestQuestion.question_order} / {activeSession.max_questions}
              </span>
            </div>

            <div className="rounded-xl border border-olive/16 bg-cream p-5">
              <p className="text-base font-semibold leading-relaxed text-olive">
                {latestQuestion.question_text}
              </p>
              {latestQuestion.why_asked && (
                <p className="mt-2.5 text-xs text-olive/70">
                  Why asked: {latestQuestion.why_asked}
                </p>
              )}
            </div>

            {!latestQuestion.answered && activeSession.status === "active" ? (
              <>
                <Textarea
                  label="Your Answer"
                  value={answerDraft}
                  onChange={(e) => setAnswerDraft(e.target.value)}
                  placeholder="Write your clear, structured answer..."
                  className="min-h-[150px]"
                  disabled={busy !== null}
                />
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <Button
                    variant="primary"
                    onClick={() => void handleSubmitAnswer()}
                    disabled={!answerDraft.trim() || busy !== null}
                  >
                    {busy === "answer" ? (
                      <>
                        <Loader2 className="h-4 w-4 animate-spin" />
                        Evaluating...
                      </>
                    ) : (
                      <>
                        <Send className="h-4 w-4" />
                        Submit Answer
                      </>
                    )}
                  </Button>
                  <Button
                    variant="secondary"
                    onClick={() => void handleComplete()}
                    disabled={busy !== null || activeSession.questions.every((q) => !q.answered)}
                  >
                    Complete & Report
                  </Button>
                </div>
              </>
            ) : (
              <div className="space-y-4">
                {latestQuestion.answer_text && (
                  <div className="rounded-lg border border-olive/14 bg-cream p-3.5 text-xs">
                    <p className="font-semibold text-olive/70 uppercase">Your Submitted Answer</p>
                    <p className="mt-1 text-olive/88 whitespace-pre-wrap">{latestQuestion.answer_text}</p>
                  </div>
                )}
                {activeSession.status === "active" && (
                  <div className="flex flex-wrap gap-3">
                    {activeSession.questions.length < activeSession.max_questions && (
                      <Button variant="primary" onClick={() => void handleNextQuestion()} disabled={busy !== null}>
                        {busy === "next" ? (
                          <>
                            <Loader2 className="h-4 w-4 animate-spin" />
                            Generating...
                          </>
                        ) : (
                          <>
                            Next Question
                            <ArrowRight className="h-4 w-4" />
                          </>
                        )}
                      </Button>
                    )}
                    <Button variant="secondary" onClick={() => void handleComplete()} disabled={busy !== null}>
                      <Trophy className="h-4 w-4" />
                      Complete & Generate Report
                    </Button>
                  </div>
                )}
              </div>
            )}
          </Card>

          <Card className="lg:col-span-5 space-y-4">
            <CardHeader className="mb-0">
              <CardTitle>AI Evaluation Feedback</CardTitle>
            </CardHeader>
            {latestQuestion.answered && latestQuestion.evaluation ? (
              <div className="space-y-3 text-xs">
                <div className="flex items-center justify-between rounded-lg border border-sage/40 bg-sage/10 px-3.5 py-2.5">
                  <span className="font-semibold text-olive">Question Score</span>
                  <span className="text-base font-bold text-olive">
                    {latestQuestion.answer_score ?? 0}/10
                  </span>
                </div>
                {Array.isArray(latestQuestion.evaluation.correct_points) && (
                  <div>
                    <p className="font-semibold text-olive mb-1">What Was Correct</p>
                    <ul className="space-y-1 text-olive/82 list-disc pl-4">
                      {(latestQuestion.evaluation.correct_points as string[]).map((p, i) => (
                        <li key={i}>{p}</li>
                      ))}
                    </ul>
                  </div>
                )}
                {Array.isArray(latestQuestion.evaluation.missing_important_points) &&
                  latestQuestion.evaluation.missing_important_points.length > 0 && (
                    <div>
                      <p className="font-semibold text-olive mb-1">Missing Points</p>
                      <ul className="space-y-1 text-olive/82 list-disc pl-4">
                        {(latestQuestion.evaluation.missing_important_points as string[]).map((p, i) => (
                          <li key={i}>{p}</li>
                        ))}
                      </ul>
                    </div>
                  )}
                {typeof latestQuestion.evaluation.suggested_ideal_answer === "string" && (
                  <div className="rounded-lg border border-olive/14 bg-cream p-3">
                    <p className="font-semibold text-olive mb-1">Suggested Strong Answer</p>
                    <p className="text-olive/85 leading-relaxed">
                      {latestQuestion.evaluation.suggested_ideal_answer}
                    </p>
                  </div>
                )}
              </div>
            ) : (
              <p className="text-xs text-olive/72">
                Submit your answer to receive rubric scoring, missing points, and answer guidance.
              </p>
            )}
          </Card>
        </div>
      )}

      {/* Completed final report */}
      {report && (
        <Card>
          <CardHeader>
            <div>
              <CardTitle className="flex items-center gap-2">
                <Trophy className="h-5 w-5 text-olive" />
                Final Interview Report
              </CardTitle>
              <CardDescription>{report.scoring_explanation}</CardDescription>
            </div>
            <Badge variant="lime" className="text-sm px-3 py-1">
              {Math.round(report.overall_score)}/100
            </Badge>
          </CardHeader>
          <div className="grid gap-3 sm:grid-cols-4 text-xs mb-5">
            <div className="rounded-lg border border-olive/14 bg-cream p-3">
              <p className="text-olive/68">Technical Knowledge</p>
              <p className="mt-1 text-lg font-bold text-olive">{Math.round(report.technical_knowledge_score)}</p>
            </div>
            <div className="rounded-lg border border-olive/14 bg-cream p-3">
              <p className="text-olive/68">Problem Solving</p>
              <p className="mt-1 text-lg font-bold text-olive">{Math.round(report.problem_solving_score)}</p>
            </div>
            <div className="rounded-lg border border-olive/14 bg-cream p-3">
              <p className="text-olive/68">Communication</p>
              <p className="mt-1 text-lg font-bold text-olive">{Math.round(report.communication_score)}</p>
            </div>
            <div className="rounded-lg border border-olive/14 bg-cream p-3">
              <p className="text-olive/68">Project Explanation</p>
              <p className="mt-1 text-lg font-bold text-olive">{Math.round(report.project_explanation_score)}</p>
            </div>
          </div>
          <div className="grid gap-4 sm:grid-cols-2 text-xs">
            <div>
              <p className="font-semibold text-olive mb-1.5">Strong Areas</p>
              <ul className="space-y-1 text-olive/85">
                {report.strong_areas.map((a, i) => (
                  <li key={i} className="flex items-start gap-1.5"><CheckCircle2 className="h-3.5 w-3.5 mt-0.5 text-olive shrink-0" />{a}</li>
                ))}
              </ul>
            </div>
            <div>
              <p className="font-semibold text-olive mb-1.5">Preparation Plan</p>
              <ul className="space-y-1 text-olive/85 list-disc pl-4">
                {report.personalized_preparation_plan.map((p, i) => <li key={i}>{p}</li>)}
              </ul>
            </div>
          </div>
        </Card>
      )}

      {/* Session history */}
      <Card>
        <CardHeader className="mb-3">
          <div>
            <CardTitle className="flex items-center gap-2">
              <History className="h-4 w-4 text-olive/70" />
              Your Interview Sessions ({sessions.length})
            </CardTitle>
            <CardDescription>Saved interview history</CardDescription>
          </div>
        </CardHeader>

        {loading ? (
          <div className="flex items-center gap-2 py-8 text-xs text-olive/70">
            <Loader2 className="h-4 w-4 animate-spin" /> Loading sessions...
          </div>
        ) : sessions.length === 0 ? (
          <EmptyState
            icon={<History className="h-5 w-5" />}
            title="No mock interviews yet"
            description="Configure your target role above and start your first real AI mock interview."
          />
        ) : (
          <div className="space-y-2.5">
            {sessions.map((s) => (
              <div
                key={s.id}
                className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-olive/14 bg-cream px-4 py-3 text-xs sm:text-sm"
              >
                <div className="min-w-0">
                  <p className="font-semibold text-olive">{s.target_role}</p>
                  <p className="text-xs text-olive/68">
                    {s.interview_type} · {s.difficulty} · {new Date(s.created_at).toLocaleDateString()}
                  </p>
                </div>
                <div className="flex items-center gap-2">
                  <Badge variant={s.status === "completed" ? "lime" : "default"}>
                    {s.total_score != null ? `${Math.round(s.total_score)}/100` : s.status}
                  </Badge>
                  <Button size="sm" variant="secondary" onClick={() => void openSession(s.id)}>
                    {s.status === "completed" ? "View Report" : "Continue"}
                  </Button>
                  <button
                    type="button"
                    onClick={() => void handleDeleteSession(s.id)}
                    aria-label="Delete session"
                    className="rounded-lg p-1.5 text-olive/65 hover:bg-sage/12 hover:text-olive cursor-pointer"
                  >
                    <Trash2 className="h-4 w-4" />
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </Card>
    </div>
  );
}
