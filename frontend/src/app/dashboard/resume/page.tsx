"use client";

import * as React from "react";
import Link from "next/link";
import {
  AlertCircle,
  ArrowRight,
  Briefcase,
  CheckCircle2,
  Download,
  FileDown,
  FileText,
  FolderGit2,
  GraduationCap,
  Loader2,
  RefreshCw,
  Sparkles,
  Trash2,
  UploadCloud,
  Wand2,
} from "lucide-react";
import { PageHeader } from "@/components/shared/PageHeader";
import { ProgressCircle } from "@/components/shared/ProgressCircle";
import { EmptyState } from "@/components/shared/EmptyState";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import {
  Card,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/Card";
import { Modal } from "@/components/ui/Modal";
import { Input } from "@/components/ui/Input";
import { Textarea } from "@/components/ui/Textarea";
import { ApiError, apiDownloadBlob, apiRequest } from "@/lib/api-client";
import type {
  PaginatedResponse,
  ResumeAnalysisRecord,
  ResumeRecord,
  ResumeVersionRecord,
} from "@/types/api";

const MAX_FILE_SIZE_BYTES = 5 * 1024 * 1024;
const CATEGORY_MAX: Record<string, { label: string; max: number }> = {
  skills: { label: "Skills Relevance", max: 25 },
  experience: { label: "Experience Quality", max: 20 },
  projects: { label: "Projects Quality", max: 20 },
  education: { label: "Education & Certs", max: 10 },
  achievements: { label: "Achievements", max: 15 },
  clarity: { label: "Formatting & Clarity", max: 10 },
};

function formatFileSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

function collectSkills(data: ResumeAnalysisRecord["extracted_resume_data"]): string[] {
  const s = data?.skills;
  if (!s) return [];
  return Array.from(
    new Set([
      ...(s.programming_languages || []),
      ...(s.frameworks || []),
      ...(s.libraries || []),
      ...(s.databases || []),
      ...(s.developer_tools || []),
      ...(s.cloud_technologies || []),
      ...(s.other_technical_skills || []),
      ...(s.soft_skills || []),
    ])
  );
}

export default function ResumeAnalyzerPage() {
  const inputRef = React.useRef<HTMLInputElement>(null);
  const [resumes, setResumes] = React.useState<ResumeRecord[]>([]);
  const [selectedResumeId, setSelectedResumeId] = React.useState<string | null>(null);
  const [analysis, setAnalysis] = React.useState<ResumeAnalysisRecord | null>(null);
  const [versions, setVersions] = React.useState<ResumeVersionRecord[]>([]);

  const [loadingList, setLoadingList] = React.useState(true);
  const [loadingAnalysis, setLoadingAnalysis] = React.useState(false);
  const [uploading, setUploading] = React.useState(false);
  const [analyzing, setAnalyzing] = React.useState(false);
  const [deletingId, setDeletingId] = React.useState<string | null>(null);

  const [isDragging, setIsDragging] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);
  const [notice, setNotice] = React.useState<string | null>(null);
  const [retryCountdown, setRetryCountdown] = React.useState<number>(0);
  const [dailyQuotaExhausted, setDailyQuotaExhausted] = React.useState(false);
  const analyzeInFlightRef = React.useRef(false);

  React.useEffect(() => {
    if (retryCountdown <= 0) return;
    const timer = window.setInterval(() => {
      setRetryCountdown((prev) => (prev <= 1 ? 0 : prev - 1));
    }, 1000);
    return () => window.clearInterval(timer);
  }, [retryCountdown]);

  // Improvement modal state
  const [improveOpen, setImproveOpen] = React.useState(false);
  const [improveMode, setImproveMode] = React.useState<"section" | "summary" | "cover">("section");
  const [sectionName, setSectionName] = React.useState<"summary" | "experience" | "projects" | "skills" | "achievements" | "education">("summary");
  const [originalContent, setOriginalContent] = React.useState("");
  const [targetRole, setTargetRole] = React.useState("");
  const [jobTitle, setJobTitle] = React.useState("");
  const [companyName, setCompanyName] = React.useState("");
  const [jobDescription, setJobDescription] = React.useState("");
  const [tone, setTone] = React.useState<"professional" | "enthusiastic" | "concise" | "executive">("professional");
  const [improving, setImproving] = React.useState(false);
  const [improveError, setImproveError] = React.useState<string | null>(null);
  const [versionActionId, setVersionActionId] = React.useState<string | null>(null);

  const loadVersions = React.useCallback(async (resumeId: string) => {
    try {
      const resp = await apiRequest<PaginatedResponse<ResumeVersionRecord>>(
        `/api/v1/resume-improvement/versions?resume_id=${encodeURIComponent(resumeId)}&page_size=20`
      );
      setVersions(resp.items);
    } catch {
      setVersions([]);
    }
  }, []);

  const loadAnalysis = React.useCallback(
    async (resumeId: string) => {
      setLoadingAnalysis(true);
      setAnalysis(null);
      try {
        const report = await apiRequest<ResumeAnalysisRecord>(
          `/api/v1/resumes/${encodeURIComponent(resumeId)}/analysis`
        );
        setAnalysis(report);
      } catch (err) {
        if (err instanceof ApiError && err.status === 404) {
          setAnalysis(null);
        } else {
          setError(err instanceof Error ? err.message : "Failed to load resume analysis.");
        }
      } finally {
        setLoadingAnalysis(false);
      }
      await loadVersions(resumeId);
    },
    [loadVersions]
  );

  const loadResumes = React.useCallback(
    async (preferredId?: string) => {
      setLoadingList(true);
      setError(null);
      try {
        const rows = await apiRequest<ResumeRecord[]>("/api/v1/resumes/");
        setResumes(rows);
        const nextId =
          preferredId && rows.some((r) => r.id === preferredId)
            ? preferredId
            : rows[0]?.id ?? null;
        setSelectedResumeId(nextId);
        if (nextId) {
          await loadAnalysis(nextId);
        } else {
          setAnalysis(null);
          setVersions([]);
        }
      } catch (err) {
        setError(err instanceof Error ? err.message : "Failed to load resumes.");
      } finally {
        setLoadingList(false);
      }
    },
    [loadAnalysis]
  );

  React.useEffect(() => {
    let active = true;
    (async () => {
      try {
        const rows = await apiRequest<ResumeRecord[]>("/api/v1/resumes/");
        if (!active) return;
        setResumes(rows);
        const firstId = rows[0]?.id ?? null;
        setSelectedResumeId(firstId);
        if (firstId) {
          const [report, vers] = await Promise.all([
            apiRequest<ResumeAnalysisRecord>(`/api/v1/resumes/${encodeURIComponent(firstId)}/analysis`).catch(() => null),
            apiRequest<PaginatedResponse<ResumeVersionRecord>>(
              `/api/v1/resume-improvement/versions?resume_id=${encodeURIComponent(firstId)}&page_size=20`
            ).catch(() => null),
          ]);
          if (!active) return;
          setAnalysis(report);
          setVersions(vers?.items ?? []);
        }
      } catch (err) {
        if (active) setError(err instanceof Error ? err.message : "Failed to load resumes.");
      } finally {
        if (active) setLoadingList(false);
      }
    })();
    return () => {
      active = false;
    };
  }, []);

  const handleSelectResume = async (resumeId: string) => {
    setError(null);
    setNotice(null);
    setSelectedResumeId(resumeId);
    await loadAnalysis(resumeId);
  };

  const handleUploadFile = async (file: File | undefined) => {
    if (!file) return;
    setError(null);
    setNotice(null);

    const ext = file.name.toLowerCase();
    if (!ext.endsWith(".pdf") && !ext.endsWith(".docx")) {
      setError("Unsupported format. Please upload a PDF or DOCX file.");
      return;
    }
    if (file.size > MAX_FILE_SIZE_BYTES) {
      setError("File exceeds the 5 MB maximum upload size.");
      return;
    }

    const formData = new FormData();
    formData.append("file", file);

    setUploading(true);
    try {
      const uploaded = await apiRequest<ResumeRecord>("/api/v1/resumes/upload", {
        method: "POST",
        body: formData,
      });
      setNotice(`Uploaded "${uploaded.original_filename}". Click Analyze Resume to generate your score and feedback.`);
      if (inputRef.current) inputRef.current.value = "";
      await loadResumes(uploaded.id);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to upload resume.");
    } finally {
      setUploading(false);
    }
  };

  const handleAnalyze = async (forceNew = false) => {
    if (!selectedResumeId) {
      setError("Upload or select a resume before running analysis.");
      return;
    }
    if (analyzeInFlightRef.current || retryCountdown > 0 || dailyQuotaExhausted) {
      return;
    }
    analyzeInFlightRef.current = true;
    setError(null);
    setNotice(null);
    setAnalyzing(true);
    try {
      const endpoint = forceNew
        ? `/api/v1/resumes/${encodeURIComponent(selectedResumeId)}/re-analyze`
        : `/api/v1/resumes/${encodeURIComponent(selectedResumeId)}/analyze`;
      const report = await apiRequest<ResumeAnalysisRecord>(endpoint, { method: "POST" });
      setAnalysis(report);
      setDailyQuotaExhausted(false);
      setRetryCountdown(0);
      setNotice(
        `Resume analysis completed! Your overall score is ${report.overall_score ?? "N/A"}/100.`
      );
    } catch (err) {
      if (err instanceof ApiError && err.status === 409 && !forceNew) {
        setNotice("This resume is already analyzed. Use Re-analyze to generate a new version.");
        await loadAnalysis(selectedResumeId);
      } else if (err instanceof ApiError && err.status === 429) {
        const isDaily = err.quotaType === "tpd" || err.quotaType === "rpd";
        if (isDaily) {
          setDailyQuotaExhausted(true);
          setRetryCountdown(0);
        } else {
          setRetryCountdown(err.retryAfterSeconds && err.retryAfterSeconds > 0 ? err.retryAfterSeconds : 20);
        }
        setError(err.message);
      } else {
        setError(err instanceof Error ? err.message : "Resume analysis failed.");
      }
    } finally {
      analyzeInFlightRef.current = false;
      setAnalyzing(false);
    }
  };

  const handleDeleteResume = async (resumeId: string) => {
    setError(null);
    setNotice(null);
    setDeletingId(resumeId);
    try {
      await apiRequest(`/api/v1/resumes/${encodeURIComponent(resumeId)}`, {
        method: "DELETE",
      });
      setNotice("Resume deleted.");
      await loadResumes();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to delete resume.");
    } finally {
      setDeletingId(null);
    }
  };

  const handleDownloadReport = () => {
    if (!analysis) return;
    const selectedResume = resumes.find((r) => r.id === analysis.resume_id);
    const detail = analysis.analysis_result;
    const scores = analysis.category_scores;
    const lines = [
      "CareerPilot AI — Resume Analysis Report",
      `File: ${selectedResume?.original_filename ?? analysis.resume_id}`,
      `Generated: ${new Date(analysis.created_at).toLocaleString()}`,
      `Overall Score: ${analysis.overall_score ?? "N/A"}/100`,
      "",
      "Category Scores:",
      ...(scores
        ? Object.entries(CATEGORY_MAX).map(
            ([k, meta]) => `- ${meta.label}: ${(scores as unknown as Record<string, number>)[k] ?? 0}/${meta.max}`
          )
        : ["- Unavailable"]),
      "",
      `Summary: ${detail?.summary ?? "N/A"}`,
      "",
      "Strengths:",
      ...(detail?.strengths?.map((s) => `- ${s.title}: ${s.description}`) || ["- None recorded"]),
      "",
      "Weaknesses:",
      ...(detail?.weaknesses?.map(
        (w) => `- ${w.title}: ${w.description}${w.suggestion ? ` (Suggestion: ${w.suggestion})` : ""}`
      ) || ["- None recorded"]),
      "",
      `Missing Keywords: ${(detail?.missing_keywords || []).join(", ") || "None"}`,
      "",
      "ATS Suggestions:",
      ...(detail?.ats_suggestions?.map((t) => `- ${t}`) || ["- None"]),
      "",
      "Recommended Actions:",
      ...(detail?.recommended_actions?.map((t) => `- ${t}`) || ["- None"]),
    ];
    const blob = new Blob([lines.join("\n")], { type: "text/plain;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = `careerpilot-resume-analysis-${analysis.id.slice(0, 8)}.txt`;
    link.click();
    URL.revokeObjectURL(url);
  };

  const handleRunImprovement = async () => {
    if (!selectedResumeId) return;
    setImproveError(null);
    setImproving(true);
    try {
      if (improveMode === "section") {
        if (!originalContent.trim()) {
          setImproveError("Paste the resume section text you want improved.");
          setImproving(false);
          return;
        }
        await apiRequest<ResumeVersionRecord>("/api/v1/resume-improvement/improve-section", {
          method: "POST",
          body: {
            resume_id: selectedResumeId,
            section_name: sectionName,
            original_content: originalContent.trim(),
            target_role: targetRole.trim() || undefined,
          },
        });
      } else if (improveMode === "summary") {
        await apiRequest<ResumeVersionRecord>("/api/v1/resume-improvement/generate-summary", {
          method: "POST",
          body: {
            resume_id: selectedResumeId,
            target_role: targetRole.trim() || undefined,
            job_description: jobDescription.trim() || undefined,
          },
        });
      } else {
        if (!jobDescription.trim()) {
          setImproveError("Provide a job description for cover letter generation.");
          setImproving(false);
          return;
        }
        await apiRequest<ResumeVersionRecord>("/api/v1/resume-improvement/cover-letter", {
          method: "POST",
          body: {
            resume_id: selectedResumeId,
            job_title: jobTitle.trim() || "Target Role",
            company_name: companyName.trim() || undefined,
            job_description: jobDescription.trim(),
            tone,
          },
        });
      }
      await loadVersions(selectedResumeId);
      setNotice("New improvement version generated and saved as pending review.");
      setImproveOpen(false);
      setOriginalContent("");
    } catch (err) {
      setImproveError(err instanceof Error ? err.message : "Failed to generate improvement.");
    } finally {
      setImproving(false);
    }
  };

  const handleVersionAction = async (
    versionId: string,
    action: "approve" | "reject" | "export-docx" | "export-pdf"
  ) => {
    setError(null);
    setVersionActionId(versionId);
    try {
      if (action === "approve") {
        await apiRequest(`/api/v1/resume-improvement/versions/${versionId}/approve`, {
          method: "POST",
        });
        setNotice("Resume version approved and marked active.");
        if (selectedResumeId) await loadVersions(selectedResumeId);
      } else if (action === "reject") {
        await apiRequest(`/api/v1/resume-improvement/versions/${versionId}/reject`, {
          method: "POST",
          body: { reason: "Rejected by user during review" },
        });
        setNotice("Resume version rejected.");
        if (selectedResumeId) await loadVersions(selectedResumeId);
      } else {
        const fmt = action === "export-pdf" ? "pdf" : "docx";
        await apiDownloadBlob(
          `/api/v1/resume-improvement/versions/${versionId}/export?format=${fmt}`,
          `careerpilot-resume.${fmt}`
        );
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Version action failed.");
    } finally {
      setVersionActionId(null);
    }
  };

  const selectedResume = resumes.find((r) => r.id === selectedResumeId) ?? null;
  const extracted = analysis?.extracted_resume_data;
  const detail = analysis?.analysis_result;
  const allSkills = collectSkills(extracted ?? null);

  return (
    <div className="space-y-6">
      <PageHeader
        title="Resume Analysis"
        description="Upload a PDF or DOCX resume to receive structured insights, weighted rubric scoring, and improvement suggestions."
        actions={
          <>
            {analysis && (
              <Link
                href="/dashboard/jobs"
                className="inline-flex h-10 items-center justify-center gap-2 rounded-lg bg-sage px-4 text-sm font-semibold text-olive hover:bg-sage-soft transition-colors"
              >
                <Briefcase className="h-4 w-4" />
                Job Matching
                <ArrowRight className="h-3.5 w-3.5" />
              </Link>
            )}
            <Button
              variant="secondary"
              onClick={handleDownloadReport}
              disabled={!analysis}
            >
              <Download className="h-4 w-4" />
              Download Report
            </Button>
            <Button
              variant="dark"
              onClick={() => {
                setImproveError(null);
                setImproveOpen(true);
              }}
              disabled={!selectedResumeId || !analysis}
            >
              <Wand2 className="h-4 w-4 text-olive" />
              Improve Resume
            </Button>
            <Button
              variant="primary"
              onClick={() => void handleAnalyze(Boolean(analysis))}
              disabled={!selectedResumeId || analyzing || uploading || retryCountdown > 0 || dailyQuotaExhausted}
            >
              {analyzing ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin" />
                  Analyzing...
                </>
              ) : dailyQuotaExhausted ? (
                <>Daily Quota Reached</>
              ) : retryCountdown > 0 ? (
                <>Retry in {retryCountdown}s</>
              ) : analysis ? (
                <>
                  <RefreshCw className="h-4 w-4" />
                  Re-analyze Resume
                </>
              ) : (
                <>
                  <Sparkles className="h-4 w-4" />
                  Analyze Resume
                </>
              )}
            </Button>
          </>
        }
      />

      {error && (
        <div
          role="alert"
          className="flex items-start gap-2.5 rounded-xl border border-dashed border-sage/60 bg-cream-muted px-4 py-3 text-sm text-olive"
        >
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-olive" />
          <span>{error}</span>
        </div>
      )}

      {notice && (
        <div
          role="status"
          className="flex items-start gap-2.5 rounded-xl border border-sage/35 bg-sage/10 px-4 py-3 text-sm text-olive"
        >
          <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-olive" />
          <span>{notice}</span>
        </div>
      )}

      {/* Upload + Stored Resumes + Score Overview */}
      <div className="grid gap-6 lg:grid-cols-12">
        <Card className="lg:col-span-5 flex flex-col">
          <CardHeader>
            <div>
              <CardTitle>Upload Resume</CardTitle>
              <CardDescription>PDF or DOCX · Max 5 MB · Stored securely</CardDescription>
            </div>
          </CardHeader>

          <div
            onDragOver={(e) => {
              e.preventDefault();
              setIsDragging(true);
            }}
            onDragLeave={() => setIsDragging(false)}
            onDrop={(e) => {
              e.preventDefault();
              setIsDragging(false);
              void handleUploadFile(e.dataTransfer.files?.[0]);
            }}
            className={`flex flex-col items-center justify-center rounded-xl border-2 border-dashed px-6 py-8 text-center transition-colors ${
              isDragging
                ? "border-sage bg-sage/10"
                : "border-olive/28 bg-cream hover:border-olive/50"
            }`}
          >
            <span className="inline-flex h-11 w-11 items-center justify-center rounded-xl bg-sage/14 text-olive">
              {uploading ? (
                <Loader2 className="h-5 w-5 animate-spin text-olive" />
              ) : (
                <UploadCloud className="h-5 w-5" />
              )}
            </span>
            <p className="mt-3 text-sm font-semibold text-olive">
              {uploading ? "Uploading to server..." : "Drag & drop your resume here"}
            </p>
            <p className="mt-1 text-xs text-olive/70">or browse PDF / DOCX from your device</p>

            <input
              ref={inputRef}
              type="file"
              accept=".pdf,.docx,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document"
              className="hidden"
              onChange={(e) => void handleUploadFile(e.target.files?.[0])}
            />

            <Button
              variant="secondary"
              size="sm"
              className="mt-4"
              disabled={uploading}
              onClick={() => inputRef.current?.click()}
            >
              Browse Files
            </Button>
          </div>

          <div className="mt-5 space-y-2">
            <p className="text-xs font-semibold uppercase tracking-wider text-olive/70">
              Your Uploaded Resumes ({resumes.length})
            </p>
            {loadingList ? (
              <div className="flex items-center gap-2 py-3 text-xs text-olive/70">
                <Loader2 className="h-3.5 w-3.5 animate-spin" />
                Loading resumes...
              </div>
            ) : resumes.length === 0 ? (
              <p className="text-xs text-olive/68 py-2">
                No resumes uploaded yet. Upload your first PDF or DOCX above.
              </p>
            ) : (
              <div className="space-y-2 max-h-56 overflow-y-auto pr-1">
                {resumes.map((r) => {
                  const active = r.id === selectedResumeId;
                  return (
                    <div
                      key={r.id}
                      className={`flex items-center justify-between gap-2 rounded-xl border px-3 py-2.5 transition-colors ${
                        active
                          ? "border-sage bg-cream text-olive"
                          : "border-olive/16 bg-cream hover:border-olive/35"
                      }`}
                    >
                      <button
                        type="button"
                        onClick={() => void handleSelectResume(r.id)}
                        className="flex flex-1 items-center gap-2.5 min-w-0 text-left cursor-pointer"
                      >
                        <span
                          className={`inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-lg ${
                            active
                              ? "bg-olive text-cream"
                              : "bg-sage/14 text-olive"
                          }`}
                        >
                          <FileText className="h-4 w-4" />
                        </span>
                        <div className="min-w-0">
                          <p className="truncate text-xs font-semibold text-olive">
                            {r.original_filename}
                          </p>
                          <p className="text-[11px] text-olive/65">
                            {formatFileSize(r.file_size)} · {r.file_type.toUpperCase()}
                          </p>
                        </div>
                      </button>
                      <button
                        type="button"
                        disabled={deletingId === r.id}
                        onClick={() => void handleDeleteResume(r.id)}
                        aria-label={`Delete ${r.original_filename}`}
                        className="rounded-lg p-1.5 text-olive/65 hover:bg-sage/12 hover:text-olive cursor-pointer disabled:opacity-50"
                      >
                        {deletingId === r.id ? (
                          <Loader2 className="h-3.5 w-3.5 animate-spin" />
                        ) : (
                          <Trash2 className="h-3.5 w-3.5" />
                        )}
                      </button>
                    </div>
                  );
                })}
              </div>
            )}
          </div>
        </Card>

        {/* Live Analysis Score */}
        <Card className="lg:col-span-7">
          <CardHeader>
            <div>
              <CardTitle>Resume Analysis</CardTitle>
              <CardDescription>
                {analysis
                  ? selectedResume
                    ? `Report for ${selectedResume.original_filename}`
                    : "Latest completed analysis report"
                  : selectedResume
                  ? `Selected: ${selectedResume.original_filename}`
                  : "Upload a resume and run analysis to view your scores"}
              </CardDescription>
            </div>
            {analysis && (
              <div className="flex flex-wrap items-center gap-2">
                <Badge variant="lime">Analyzed</Badge>
                <Link
                  href="/dashboard/jobs"
                  className="inline-flex h-8 items-center gap-1.5 rounded-lg bg-olive px-3 text-xs font-semibold text-cream hover:bg-olive-soft transition-colors"
                >
                  Find Matching Jobs
                  <ArrowRight className="h-3.5 w-3.5" />
                </Link>
              </div>
            )}
          </CardHeader>

          {loadingAnalysis || analyzing ? (
            <div className="flex flex-col items-center justify-center py-16 text-sm text-olive/75 gap-3">
              <Loader2 className="h-6 w-6 animate-spin text-olive" />
              <p>{analyzing ? "Analyzing your resume..." : "Loading saved analysis..."}</p>
            </div>
          ) : !analysis ? (
            <EmptyState
              icon={<Sparkles className="h-5 w-5" />}
              title={selectedResume ? "No analysis yet for this resume" : "No resume selected"}
              description={
                selectedResume
                  ? "Click Analyze Resume to extract your profile details and calculate your score."
                  : "Upload a PDF or DOCX resume to begin."
              }
              action={
                selectedResume ? (
                  <Button
                    variant="primary"
                    size="sm"
                    disabled={analyzing || retryCountdown > 0 || dailyQuotaExhausted}
                    onClick={() => void handleAnalyze(false)}
                  >
                    <Sparkles className="h-4 w-4" />
                    {retryCountdown > 0 ? `Retry in ${retryCountdown}s` : dailyQuotaExhausted ? "Daily Quota Reached" : "Analyze Resume"}
                  </Button>
                ) : undefined
              }
            />
          ) : (
            <div className="grid gap-6 sm:grid-cols-12 sm:items-center">
              <div className="flex flex-col items-center sm:col-span-5">
                <ProgressCircle
                  value={analysis.overall_score ?? 0}
                  size={172}
                  strokeWidth={14}
                  label="overall score"
                  sublabel={detail?.confidence ? `Confidence: ${detail.confidence}` : undefined}
                />
              </div>

              <div className="space-y-3.5 sm:col-span-7">
                {Object.entries(CATEGORY_MAX).map(([key, meta], idx) => {
                  const val =
                    (analysis.category_scores as unknown as Record<string, number> | null)?.[key] ?? 0;
                  const pct = Math.min(100, Math.round((val / meta.max) * 100));
                  return (
                    <div key={key}>
                      <div className="flex items-center justify-between text-xs sm:text-sm">
                        <span className="font-semibold text-olive">{meta.label}</span>
                        <span className={`font-bold ${idx === 0 ? "text-olive" : "text-olive"}`}>
                          {val}/{meta.max}
                        </span>
                      </div>
                      <div className="mt-1 h-2 w-full rounded-full bg-cream-muted">
                        <div
                          className={`h-2 rounded-full ${idx === 0 ? "bg-sage" : "bg-sage/65"}`}
                          style={{ width: `${pct}%` }}
                        />
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>
          )}
        </Card>
      </div>

      {/* Real Extracted Data & Insights */}
      {analysis && (
        <section className="grid gap-6 lg:grid-cols-12">
          <Card className="lg:col-span-7 space-y-6">
            <CardHeader className="mb-0">
              <div>
                <CardTitle>Extracted Resume Information</CardTitle>
                <CardDescription>Verified extraction persisted in PostgreSQL</CardDescription>
              </div>
            </CardHeader>

            {detail?.summary && (
              <div className="rounded-xl border border-olive/16 bg-cream p-4 text-xs sm:text-sm leading-relaxed text-olive/88">
                {detail.summary}
              </div>
            )}

            <div className="rounded-xl border border-olive/16 bg-cream p-4">
              <p className="text-base font-bold text-olive">
                {extracted?.personal_information?.full_name || "Name not detected"}
              </p>
              <div className="mt-1.5 flex flex-wrap gap-x-4 gap-y-1 text-xs text-olive/75">
                {extracted?.personal_information?.email && <span>{extracted.personal_information.email}</span>}
                {extracted?.personal_information?.phone && <span>{extracted.personal_information.phone}</span>}
                {extracted?.personal_information?.location && <span>{extracted.personal_information.location}</span>}
                {extracted?.personal_information?.linkedin_url && <span>{extracted.personal_information.linkedin_url}</span>}
                {extracted?.personal_information?.github_url && <span>{extracted.personal_information.github_url}</span>}
              </div>
            </div>

            {extracted?.experience && extracted.experience.length > 0 && (
              <div>
                <h4 className="flex items-center gap-2 text-sm font-semibold text-olive">
                  <Briefcase className="h-4 w-4 text-olive/70" />
                  Experience
                </h4>
                <div className="mt-3 space-y-3">
                  {extracted.experience.map((exp, idx) => (
                    <div key={idx} className="rounded-lg border border-olive/14 bg-cream p-4">
                      <div className="flex flex-wrap items-baseline justify-between gap-2">
                        <p className="text-sm font-semibold text-olive">
                          {exp.job_title || "Role"} {exp.company ? `· ${exp.company}` : ""}
                        </p>
                        {exp.duration && <span className="text-xs text-olive/68">{exp.duration}</span>}
                      </div>
                      {(exp.responsibilities?.length || exp.achievements?.length) ? (
                        <ul className="mt-2 space-y-1 text-xs text-olive/80 list-disc pl-4">
                          {[...(exp.achievements || []), ...(exp.responsibilities || [])].map((b, i) => (
                            <li key={i}>{b}</li>
                          ))}
                        </ul>
                      ) : null}
                    </div>
                  ))}
                </div>
              </div>
            )}

            {extracted?.projects && extracted.projects.length > 0 && (
              <div>
                <h4 className="flex items-center gap-2 text-sm font-semibold text-olive">
                  <FolderGit2 className="h-4 w-4 text-olive/70" />
                  Projects
                </h4>
                <div className="mt-3 grid gap-3 sm:grid-cols-2">
                  {extracted.projects.map((proj, idx) => (
                    <div key={idx} className="rounded-lg border border-olive/14 bg-cream p-3.5">
                      <p className="text-sm font-semibold text-olive">{proj.project_name || "Project"}</p>
                      {proj.technologies && proj.technologies.length > 0 && (
                        <p className="mt-0.5 text-[11px] font-medium text-olive/68">
                          {proj.technologies.join(", ")}
                        </p>
                      )}
                      {proj.description && (
                        <p className="mt-2 text-xs text-olive/80">{proj.description}</p>
                      )}
                    </div>
                  ))}
                </div>
              </div>
            )}

            {extracted?.education && extracted.education.length > 0 && (
              <div>
                <h4 className="flex items-center gap-2 text-sm font-semibold text-olive">
                  <GraduationCap className="h-4 w-4 text-olive/70" />
                  Education
                </h4>
                <div className="mt-2.5 space-y-2">
                  {extracted.education.map((edu, idx) => (
                    <div
                      key={idx}
                      className="flex flex-wrap items-baseline justify-between gap-2 rounded-lg border border-olive/14 bg-cream px-4 py-3 text-sm"
                    >
                      <div>
                        <p className="font-semibold text-olive">
                          {[edu.degree, edu.field_of_study].filter(Boolean).join(" — ") || "Education"}
                        </p>
                        <p className="text-xs text-olive/72">{edu.institution || ""}</p>
                      </div>
                      <span className="text-xs text-olive/68">
                        {[edu.start_year, edu.end_year].filter(Boolean).join(" – ")}
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            )}

            <div>
              <h4 className="text-sm font-semibold text-olive mb-2.5">
                Extracted Skills ({allSkills.length})
              </h4>
              {allSkills.length === 0 ? (
                <p className="text-xs text-olive/68">No skills extracted from this resume.</p>
              ) : (
                <div className="flex flex-wrap gap-2">
                  {allSkills.map((skill) => (
                    <Badge key={skill} variant="default">
                      {skill}
                    </Badge>
                  ))}
                </div>
              )}
            </div>
          </Card>

          <div className="space-y-6 lg:col-span-5">
            <Card>
              <CardHeader className="mb-3">
                <div>
                  <CardTitle>Missing Keywords</CardTitle>
                  <CardDescription>Terms recommended for stronger alignment</CardDescription>
                </div>
                <Badge variant="warning">{(detail?.missing_keywords || []).length}</Badge>
              </CardHeader>
              {(detail?.missing_keywords || []).length === 0 ? (
                <p className="text-xs text-olive/70">No missing keywords flagged.</p>
              ) : (
                <div className="flex flex-wrap gap-2">
                  {(detail?.missing_keywords || []).map((k) => (
                    <Badge key={k} variant="outline">+ {k}</Badge>
                  ))}
                </div>
              )}
            </Card>

            <Card>
              <CardHeader className="mb-3">
                <CardTitle>Strengths</CardTitle>
              </CardHeader>
              <ul className="space-y-3">
                {(detail?.strengths || []).map((s, idx) => (
                  <li key={idx} className="flex items-start gap-2.5 text-xs">
                    <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-olive" />
                    <div>
                      <p className="font-semibold text-olive">{s.title}</p>
                      <p className="mt-0.5 text-olive/78 leading-relaxed">{s.description}</p>
                    </div>
                  </li>
                ))}
              </ul>
            </Card>

            <Card>
              <CardHeader className="mb-3">
                <CardTitle>Weaknesses & Improvements</CardTitle>
              </CardHeader>
              <ul className="space-y-3">
                {(detail?.weaknesses || []).map((w, idx) => (
                  <li key={idx} className="rounded-lg border border-olive/14 bg-cream p-3 text-xs">
                    <p className="font-semibold text-olive">{w.title}</p>
                    <p className="mt-1 text-olive/78">{w.description}</p>
                    {w.suggestion && (
                      <p className="mt-1.5 text-olive font-medium">Suggestion: {w.suggestion}</p>
                    )}
                  </li>
                ))}
              </ul>
            </Card>

            <Card>
              <CardHeader className="mb-3">
                <CardTitle>ATS & Recommended Actions</CardTitle>
              </CardHeader>
              <ul className="space-y-2 text-xs text-olive/85 list-disc pl-4">
                {[...(detail?.ats_suggestions || []), ...(detail?.recommended_actions || [])].map(
                  (tip, i) => (
                    <li key={i}>{tip}</li>
                  )
                )}
              </ul>
            </Card>
          </div>
        </section>
      )}

      {/* Saved AI Improvement Versions */}
      {selectedResumeId && versions.length > 0 && (
        <Card>
          <CardHeader>
            <div>
              <CardTitle>Saved Improvement Versions ({versions.length})</CardTitle>
              <CardDescription>
                Review, approve, reject, or export approved revisions as DOCX/PDF
              </CardDescription>
            </div>
          </CardHeader>
          <div className="space-y-3">
            {versions.map((v) => (
              <div
                key={v.id}
                className="flex flex-col gap-3 rounded-xl border border-olive/16 bg-cream p-4 sm:flex-row sm:items-start sm:justify-between"
              >
                <div className="space-y-1.5 min-w-0 flex-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <p className="text-sm font-semibold text-olive">
                      v{v.version_number} · {v.title}
                    </p>
                    <Badge
                      variant={
                        v.approval_status === "approved"
                          ? "lime"
                          : v.approval_status === "rejected"
                          ? "warning"
                          : "default"
                      }
                    >
                      {v.approval_status}
                    </Badge>
                    {v.is_active && <Badge variant="success">Active</Badge>}
                  </div>
                  <p className="text-xs text-olive/70">
                    Type: {v.version_type}
                  </p>
                  {typeof v.generated_content?.improved_content === "string" && (
                    <p className="mt-2 rounded-lg border border-olive/12 bg-cream-elevated p-3 text-xs text-olive/88 whitespace-pre-wrap">
                      {v.generated_content.improved_content}
                    </p>
                  )}
                  {typeof v.generated_content?.full_letter_text === "string" && (
                    <p className="mt-2 rounded-lg border border-olive/12 bg-cream-elevated p-3 text-xs text-olive/88 whitespace-pre-wrap">
                      {v.generated_content.full_letter_text}
                    </p>
                  )}
                  {Array.isArray(v.generated_content?.summaries) && (
                    <div className="mt-2 space-y-2">
                      {(v.generated_content.summaries as Array<{ style: string; summary_text: string }>).map(
                        (s, idx) => (
                          <div key={idx} className="rounded-lg border border-olive/12 bg-cream-elevated p-2.5 text-xs">
                            <span className="font-semibold uppercase text-olive">{s.style}: </span>
                            <span className="text-olive/88">{s.summary_text}</span>
                          </div>
                        )
                      )}
                    </div>
                  )}
                </div>

                <div className="flex flex-wrap gap-2 shrink-0">
                  {v.approval_status === "pending" && (
                    <>
                      <Button
                        size="sm"
                        variant="primary"
                        disabled={versionActionId === v.id}
                        onClick={() => void handleVersionAction(v.id, "approve")}
                      >
                        Approve
                      </Button>
                      <Button
                        size="sm"
                        variant="danger"
                        disabled={versionActionId === v.id}
                        onClick={() => void handleVersionAction(v.id, "reject")}
                      >
                        Reject
                      </Button>
                    </>
                  )}
                  {v.approval_status === "approved" && (
                    <>
                      <Button
                        size="sm"
                        variant="secondary"
                        disabled={versionActionId === v.id}
                        onClick={() => void handleVersionAction(v.id, "export-docx")}
                      >
                        <FileDown className="h-3.5 w-3.5" />
                        DOCX
                      </Button>
                      <Button
                        size="sm"
                        variant="secondary"
                        disabled={versionActionId === v.id}
                        onClick={() => void handleVersionAction(v.id, "export-pdf")}
                      >
                        <FileDown className="h-3.5 w-3.5" />
                        PDF
                      </Button>
                    </>
                  )}
                </div>
              </div>
            ))}
          </div>
        </Card>
      )}

      {/* Real AI Improvement Modal */}
      <Modal
        open={improveOpen}
        onClose={() => setImproveOpen(false)}
        title="Improve Resume"
        description="Generates a grounded revision saved as pending for your review."
        footer={
          <>
            <Button variant="secondary" onClick={() => setImproveOpen(false)} disabled={improving}>
              Cancel
            </Button>
            <Button variant="primary" onClick={() => void handleRunImprovement()} disabled={improving}>
              {improving ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin" />
                  Generating...
                </>
              ) : (
                <>
                  <Wand2 className="h-4 w-4" />
                  Generate Revision
                </>
              )}
            </Button>
          </>
        }
      >
        <div className="space-y-4">
          <div className="flex flex-wrap gap-2">
            {(
              [
                { id: "section", label: "Improve Section" },
                { id: "summary", label: "3 Summaries" },
                { id: "cover", label: "Cover Letter" },
              ] as const
            ).map((tab) => (
              <button
                key={tab.id}
                type="button"
                onClick={() => {
                  setImproveMode(tab.id);
                  setImproveError(null);
                }}
                className={`rounded-lg px-3 py-1.5 text-xs font-semibold cursor-pointer ${
                  improveMode === tab.id
                    ? "bg-olive text-cream"
                    : "border border-olive/24 bg-cream text-olive"
                }`}
              >
                {tab.label}
              </button>
            ))}
          </div>

          {improveError && (
            <p className="rounded-lg border border-dashed border-sage/60 bg-cream-muted px-3 py-2 text-xs text-olive">
              {improveError}
            </p>
          )}

          {improveMode === "section" && (
            <>
              <div>
                <label className="mb-1 block text-xs font-semibold text-olive">Section</label>
                <select
                  value={sectionName}
                  onChange={(e) => setSectionName(e.target.value as typeof sectionName)}
                  className="h-10 w-full rounded-lg border border-olive/24 bg-cream-muted px-3 text-sm text-olive"
                >
                  <option value="summary">Summary</option>
                  <option value="experience">Experience</option>
                  <option value="projects">Projects</option>
                  <option value="skills">Skills</option>
                  <option value="achievements">Achievements</option>
                  <option value="education">Education</option>
                </select>
              </div>
              <Input
                label="Target Role (optional)"
                value={targetRole}
                onChange={(e) => setTargetRole(e.target.value)}
                placeholder="e.g., Backend Engineer"
              />
              <Textarea
                label="Original Section Text"
                value={originalContent}
                onChange={(e) => setOriginalContent(e.target.value)}
                placeholder="Paste your existing resume section here..."
                className="min-h-[120px]"
              />
            </>
          )}

          {improveMode === "summary" && (
            <>
              <Input
                label="Target Role (optional)"
                value={targetRole}
                onChange={(e) => setTargetRole(e.target.value)}
                placeholder="e.g., Full-Stack Developer"
              />
              <Textarea
                label="Job Description (optional)"
                value={jobDescription}
                onChange={(e) => setJobDescription(e.target.value)}
                placeholder="Paste a job description for the job-specific summary..."
                className="min-h-[110px]"
              />
            </>
          )}

          {improveMode === "cover" && (
            <>
              <div className="grid gap-3 sm:grid-cols-2">
                <Input
                  label="Job Title"
                  value={jobTitle}
                  onChange={(e) => setJobTitle(e.target.value)}
                  placeholder="Software Engineer"
                />
                <Input
                  label="Company Name (optional)"
                  value={companyName}
                  onChange={(e) => setCompanyName(e.target.value)}
                  placeholder="Acme Corp"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-semibold text-olive">Tone</label>
                <select
                  value={tone}
                  onChange={(e) => setTone(e.target.value as typeof tone)}
                  className="h-10 w-full rounded-lg border border-olive/24 bg-cream-muted px-3 text-sm text-olive"
                >
                  <option value="professional">Professional</option>
                  <option value="enthusiastic">Enthusiastic</option>
                  <option value="concise">Concise</option>
                  <option value="executive">Executive</option>
                </select>
              </div>
              <Textarea
                label="Job Description"
                value={jobDescription}
                onChange={(e) => setJobDescription(e.target.value)}
                placeholder="Paste the job description..."
                className="min-h-[120px]"
              />
            </>
          )}
        </div>
      </Modal>
    </div>
  );
}
