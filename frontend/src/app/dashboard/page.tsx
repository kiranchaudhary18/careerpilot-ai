"use client";

import * as React from "react";
import Link from "next/link";
import {
  AlertCircle,
  ArrowRight,
  BookOpen,
  Briefcase,
  FileText,
  MessageSquareCode,
  Sparkles,
  Upload,
} from "lucide-react";
import { PageHeader } from "@/components/shared/PageHeader";
import { StatCard } from "@/components/shared/StatCard";
import { ProgressCircle } from "@/components/shared/ProgressCircle";
import { EmptyState } from "@/components/shared/EmptyState";
import { Badge } from "@/components/ui/Badge";
import {
  Card,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/Card";
import { JobMatchChart } from "@/components/dashboard/JobMatchChart";
import { useAuth } from "@/lib/auth-context";
import { apiRequest } from "@/lib/api-client";
import type {
  InterviewSessionSummary,
  PaginatedResponse,
  SavedJobRecord,
  UnifiedCareerProfile,
} from "@/types/api";

export default function DashboardPage() {
  const { user } = useAuth();
  const [profile, setProfile] = React.useState<UnifiedCareerProfile | null>(null);
  const [savedJobs, setSavedJobs] = React.useState<SavedJobRecord[]>([]);
  const [interviews, setInterviews] = React.useState<InterviewSessionSummary[]>([]);
  const [loadingProfile, setLoadingProfile] = React.useState(true);
  const [error, setError] = React.useState<string | null>(null);

  React.useEffect(() => {
    const controller = new AbortController();
    let active = true;

    // Load each dashboard section independently so fast data renders immediately
    // without blocking on the slowest API call.
    apiRequest<UnifiedCareerProfile>("/api/v1/career/intelligence/profile", {
      signal: controller.signal,
      cacheTtlMs: 20_000,
    })
      .then((prof) => {
        if (active) setProfile(prof);
      })
      .catch((err) => {
        if (!active || (err instanceof DOMException && err.name === "AbortError")) return;
        setError(err instanceof Error ? err.message : "Failed to load dashboard overview.");
      })
      .finally(() => {
        if (active) setLoadingProfile(false);
      });

    apiRequest<SavedJobRecord[]>("/api/v1/jobs/saved", {
      signal: controller.signal,
      cacheTtlMs: 20_000,
    })
      .then((saved) => {
        if (active) setSavedJobs(saved);
      })
      .catch(() => {});

    apiRequest<PaginatedResponse<InterviewSessionSummary>>(
      "/api/v1/interviews/sessions?page_size=5",
      { signal: controller.signal, cacheTtlMs: 20_000 }
    )
      .then((ints) => {
        if (active) setInterviews(ints.items);
      })
      .catch(() => {});

    return () => {
      active = false;
      controller.abort();
    };
  }, []);

  const firstName = user?.full_name?.trim().split(/\s+/)[0] || "there";
  const resumeScore = profile?.verified_data.resume_overall_score ?? null;
  const totalMatches = profile?.summary_counts.job_matches ?? 0;
  const completedInterviews = profile?.verified_data.completed_mock_interviews ?? 0;

  const chartData = (profile?.verified_data.top_job_matches || []).map((m, idx) => ({
    role: `Match ${idx + 1}`,
    match: Math.round(m.overall_score),
    openings: 1,
  }));

  return (
    <div className="space-y-6">
      <PageHeader
        title={`Welcome, ${firstName}!`}
        description="Your career overview, resume readiness, and job matches at a glance."
        actions={
          <>
            <Link
              href="/dashboard/jobs"
              className="inline-flex h-10 items-center justify-center rounded-lg border border-olive/28 bg-cream-elevated px-4 text-sm font-medium text-olive hover:bg-sage/10 hover:border-olive/50 transition-colors"
            >
              Browse Jobs
            </Link>
            <Link
              href="/dashboard/resume"
              className="inline-flex h-10 items-center justify-center gap-2 rounded-lg bg-olive px-4 text-sm font-semibold text-cream hover:bg-olive-soft transition-colors"
            >
              <Upload className="h-4 w-4" />
              Upload Resume
            </Link>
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

      {loadingProfile && !profile ? (
        <div className="space-y-6" aria-busy="true" aria-label="Loading dashboard">
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            {[0, 1, 2, 3].map((i) => (
              <div
                key={i}
                className="h-32 animate-pulse rounded-xl border border-olive/10 bg-cream-muted/70"
              />
            ))}
          </div>
          <div className="grid gap-6 lg:grid-cols-12">
            <div className="lg:col-span-4 h-72 animate-pulse rounded-xl bg-olive/12" />
            <div className="lg:col-span-8 h-72 animate-pulse rounded-xl border border-olive/10 bg-cream-muted/70" />
          </div>
        </div>
      ) : (
        <>
          <section className="grid gap-4 sm:grid-cols-3">
            <StatCard
              label="Resume Score"
              value={resumeScore !== null ? `${resumeScore}/100` : "Not analyzed"}
              change={resumeScore !== null ? "Latest score" : "Upload resume"}
              tone={resumeScore !== null ? "lime" : "neutral"}
              icon={<FileText className="h-4 w-4" />}
            />
            <StatCard
              label="Job Matches"
              value={String(totalMatches)}
              change={`${savedJobs.length} saved`}
              tone="neutral"
              icon={<Briefcase className="h-4 w-4" />}
            />
            <StatCard
              label="Completed Interviews"
              value={String(completedInterviews)}
              change={
                profile?.verified_data.average_interview_score != null
                  ? `Avg ${Math.round(profile.verified_data.average_interview_score)}/100`
                  : "No scores yet"
              }
              tone="neutral"
              icon={<MessageSquareCode className="h-4 w-4" />}
            />
          </section>

          {/* Quick Actions */}
          <section className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            {[
              { href: "/dashboard/resume", label: "Resume Analysis", hint: "Upload & analyze", icon: Upload, highlight: true },
              { href: "/dashboard/jobs", label: "Job Discovery", hint: "Youth4work & Jobicy", icon: Briefcase },
              { href: "/dashboard/assistant", label: "AI Career Assistant", hint: "Ask your mentor", icon: Sparkles },
              { href: "/dashboard/knowledge", label: "Knowledge Base", hint: "RAG docs & citations", icon: BookOpen },
            ].map((action) => {
              const Icon = action.icon;
              return (
                <Link
                  key={action.href}
                  href={action.href}
                  className={`group flex items-center justify-between gap-3 rounded-xl border p-4 transition-colors ${
                    action.highlight
                      ? "border-sage/40 bg-cream-elevated text-olive hover:border-sage"
                      : "border-olive/16 bg-cream-elevated text-olive hover:border-olive/40"
                  }`}
                >
                  <div className="flex items-center gap-3 min-w-0">
                    <span
                      className={`inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-lg ${
                        action.highlight ? "bg-olive text-cream" : "bg-sage/12 text-olive"
                      }`}
                    >
                      <Icon className="h-4 w-4" />
                    </span>
                    <div className="min-w-0">
                      <p className="truncate text-sm font-semibold text-olive">{action.label}</p>
                      <p className="truncate text-xs text-olive/72">{action.hint}</p>
                    </div>
                  </div>
                  <ArrowRight className={`h-4 w-4 shrink-0 ${action.highlight ? "text-olive" : "text-olive/65"}`} />
                </Link>
              );
            })}
          </section>

          <section className="grid gap-6 lg:grid-cols-12">
            <Card surface="dark" className="lg:col-span-4 flex flex-col justify-between">
              <CardHeader>
                <div>
                  <CardTitle className="text-cream">Resume Readiness</CardTitle>
                  <CardDescription className="text-cream/70">
                    Persisted latest analysis score
                  </CardDescription>
                </div>
                {resumeScore !== null && <Badge variant="lime">Live</Badge>}
              </CardHeader>

              {resumeScore !== null ? (
                <div className="flex flex-col items-center py-4">
                  <ProgressCircle
                    value={resumeScore}
                    size={160}
                    strokeWidth={14}
                    label="out of 100"
                    tone="graphite"
                  />
                </div>
              ) : (
                <div className="py-8 text-center text-xs text-cream/75">
                  No completed resume analysis yet. Upload and analyze your resume to see your real score.
                </div>
              )}

              <Link
                href="/dashboard/resume"
                className="mt-3 inline-flex w-full items-center justify-center gap-1.5 rounded-lg bg-sage py-2.5 text-xs font-semibold text-olive hover:bg-sage-soft transition-colors"
              >
                Open Resume Analyzer
                <ArrowRight className="h-3.5 w-3.5" />
              </Link>
            </Card>

            <Card className="lg:col-span-8">
              <CardHeader>
                <div>
                  <CardTitle>Top Job Match Scores</CardTitle>
                  <CardDescription>Your highest-scoring job matches</CardDescription>
                </div>
                <Link
                  href="/dashboard/jobs"
                  className="text-xs font-semibold text-olive hover:text-olive hover:underline"
                >
                  Open Job Matching
                </Link>
              </CardHeader>
              {chartData.length > 0 ? (
                <JobMatchChart data={chartData} />
              ) : (
                <EmptyState
                  icon={<Briefcase className="h-5 w-5" />}
                  title="No job matches computed yet"
                  description="Analyze a resume and run matching against jobs in the database to visualize real alignment scores."
                />
              )}
            </Card>
          </section>

          <section className="grid gap-6 lg:grid-cols-12">
            <Card className="lg:col-span-6">
              <CardHeader>
                <div>
                  <CardTitle>Verified Technical Skills</CardTitle>
                  <CardDescription>Extracted from your latest analyzed resume</CardDescription>
                </div>
                <Badge variant="default">{profile?.verified_data.technical_skills.length ?? 0}</Badge>
              </CardHeader>
              {(profile?.verified_data.technical_skills.length ?? 0) === 0 ? (
                <p className="text-xs text-olive/70">No extracted skills yet.</p>
              ) : (
                <div className="flex flex-wrap gap-2">
                  {profile?.verified_data.technical_skills.map((skill) => (
                    <Badge key={skill} variant="default">{skill}</Badge>
                  ))}
                </div>
              )}
            </Card>

            <Card className="lg:col-span-6">
              <CardHeader>
                <div>
                  <CardTitle>Recent Mock Interviews</CardTitle>
                  <CardDescription>Stored interview sessions</CardDescription>
                </div>
                <Link
                  href="/dashboard/interview"
                  className="text-xs font-semibold text-olive hover:text-olive hover:underline"
                >
                  Practice now
                </Link>
              </CardHeader>
              {interviews.length === 0 ? (
                <p className="text-xs text-olive/70">No interview sessions started yet.</p>
              ) : (
                <ul className="space-y-2.5">
                  {interviews.map((s) => (
                    <li
                      key={s.id}
                      className="flex items-center justify-between gap-3 rounded-lg border border-olive/14 bg-cream px-3.5 py-2.5 text-xs"
                    >
                      <div className="min-w-0">
                        <p className="truncate font-semibold text-olive">{s.target_role}</p>
                        <p className="text-olive/68">{s.interview_type} · {s.difficulty}</p>
                      </div>
                      <Badge variant={s.status === "completed" ? "lime" : "default"}>
                        {s.total_score != null ? `${Math.round(s.total_score)}/100` : s.status}
                      </Badge>
                    </li>
                  ))}
                </ul>
              )}
            </Card>
          </section>
        </>
      )}
    </div>
  );
}
