"use client";

import * as React from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import {
  AlertCircle,
  AlertTriangle,
  ArrowLeft,
  Bookmark,
  BookmarkCheck,
  Briefcase,
  Calendar,
  CheckCircle2,
  ExternalLink,
  Loader2,
  MapPin,
  Sparkles,
} from "lucide-react";
import { ProgressCircle } from "@/components/shared/ProgressCircle";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/Card";
import { apiRequest } from "@/lib/api-client";
import type { LiveJobDetailResponse } from "@/types/api";

export default function LiveJobDetailPage() {
  const params = useParams<{ jobId: string }>();
  const jobId = params?.jobId ? String(params.jobId) : "";

  const [job, setJob] = React.useState<LiveJobDetailResponse | null>(null);
  const [loading, setLoading] = React.useState(true);
  const [saving, setSaving] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);

  React.useEffect(() => {
    if (!jobId) return;
    let active = true;
    (async () => {
      try {
        const detail = await apiRequest<LiveJobDetailResponse>(
          `/api/v1/jobs/live/${encodeURIComponent(jobId)}`
        );
        if (active) setJob(detail);
      } catch (err) {
        if (active) {
          setError(err instanceof Error ? err.message : "Failed to load Youth4work job details.");
        }
      } finally {
        if (active) setLoading(false);
      }
    })();
    return () => {
      active = false;
    };
  }, [jobId]);

  const handleSave = async () => {
    if (!job || job.saved) return;
    setSaving(true);
    try {
      await apiRequest(`/api/v1/jobs/live/${job.job_id}/save`, { method: "POST" });
      setJob((prev) => (prev ? { ...prev, saved: true } : prev));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save job.");
    } finally {
      setSaving(false);
    }
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center gap-2 py-20 text-sm text-olive/75">
        <Loader2 className="h-5 w-5 animate-spin text-olive" />
        Fetching complete job details from Youth4work...
      </div>
    );
  }

  if (error || !job) {
    return (
      <div className="space-y-4">
        <Link
          href="/dashboard/jobs"
          className="inline-flex h-9 items-center gap-1.5 rounded-lg border border-olive/28 px-3 text-xs font-medium text-olive"
        >
          <ArrowLeft className="h-4 w-4" />
          Back to Live Jobs
        </Link>
        <div
          role="alert"
          className="flex items-start gap-2.5 rounded-xl border border-dashed border-sage/60 bg-cream-muted px-4 py-4 text-sm text-olive"
        >
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-olive" />
          <span>{error || "This job posting was not found or may have expired."}</span>
        </div>
      </div>
    );
  }

  const applyLink = job.apply_url || job.url;

  return (
    <div className="space-y-6">
      <Card padding="lg">
        <div className="flex flex-col gap-5 lg:flex-row lg:items-start lg:justify-between">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h1 className="text-2xl font-bold tracking-tight text-olive">{job.title}</h1>
              <Badge variant="lime">Youth4work Live</Badge>
            </div>
            <p className="mt-1 text-sm font-medium text-olive/80">{job.company}</p>
            <div className="mt-3 flex flex-wrap gap-x-5 gap-y-2 text-xs text-olive/78">
              {(job.city || job.state) && (
                <span className="inline-flex items-center gap-1">
                  <MapPin className="h-3.5 w-3.5" />
                  {[job.city, job.state].filter(Boolean).join(", ")}
                </span>
              )}
              {job.job_type && (
                <span className="inline-flex items-center gap-1">
                  <Briefcase className="h-3.5 w-3.5" />
                  {job.job_type}
                </span>
              )}
              {job.experience_years && <span>Experience: {job.experience_years} yrs</span>}
              {job.salary_display && <span>Salary: {job.salary_display}</span>}
              {job.posted && (
                <span className="inline-flex items-center gap-1">
                  <Calendar className="h-3.5 w-3.5" />
                  Posted {job.posted}
                </span>
              )}
            </div>
          </div>
          {job.match && (
            <Badge variant="lime" className="self-start text-sm px-3 py-1">
              {Math.round(job.match.match_percentage)}% Match
            </Badge>
          )}
        </div>

        <div className="mt-5 flex flex-wrap items-center gap-2.5 border-t border-olive/14 pt-4">
          <Link
            href="/dashboard/jobs"
            className="inline-flex h-10 items-center gap-2 rounded-lg border border-olive/28 bg-cream px-4 text-sm font-medium text-olive"
          >
            <ArrowLeft className="h-4 w-4" />
            Back to Jobs
          </Link>
          <Button variant={job.saved ? "dark" : "secondary"} disabled={saving || job.saved} onClick={() => void handleSave()}>
            {job.saved ? <BookmarkCheck className="h-4 w-4 text-olive" /> : <Bookmark className="h-4 w-4" />}
            {job.saved ? "Saved" : "Save Job"}
          </Button>
          {applyLink && (
            <a
              href={applyLink}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex h-10 items-center gap-2 rounded-lg bg-olive px-5 text-sm font-semibold text-cream hover:bg-olive-soft"
            >
              Apply on Youth4work
              <ExternalLink className="h-4 w-4" />
            </a>
          )}
        </div>
        <p className="mt-2 text-[11px] text-olive/65">
          Clicking Apply opens the original Youth4work posting in a new tab. CareerPilot AI never submits applications automatically.
        </p>
      </Card>

      <div className="grid gap-6 lg:grid-cols-12 lg:items-start">
        <div className="space-y-6 lg:col-span-8">
          <Card>
            <CardHeader className="mb-3"><CardTitle>Job Description</CardTitle></CardHeader>
            <p className="text-sm leading-relaxed text-olive/88 whitespace-pre-wrap">
              {job.description || job.summary || "No detailed description provided by Youth4work."}
            </p>
          </Card>

          {job.company_about && (
            <Card>
              <CardHeader className="mb-3">
                <CardTitle>About {job.company}</CardTitle>
              </CardHeader>
              <p className="text-sm leading-relaxed text-olive/82 whitespace-pre-wrap">
                {job.company_about}
              </p>
              {job.company_website && (
                <a
                  href={job.company_website}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="mt-3 inline-flex items-center gap-1.5 text-xs font-semibold text-olive hover:underline"
                >
                  Visit Company Website
                  <ExternalLink className="h-3.5 w-3.5" />
                </a>
              )}
            </Card>
          )}

          {job.skills.length > 0 && (
            <Card>
              <CardHeader className="mb-3"><CardTitle>Listed Skills</CardTitle></CardHeader>
              <div className="flex flex-wrap gap-2">
                {job.skills.map((s) => (
                  <Badge key={s} variant="default">{s}</Badge>
                ))}
              </div>
            </Card>
          )}

          {job.courses.length > 0 && (
            <Card>
              <CardHeader className="mb-3"><CardTitle>Education / Courses</CardTitle></CardHeader>
              <div className="flex flex-wrap gap-2">
                {job.courses.map((c) => (
                  <Badge key={c} variant="outline">{c}</Badge>
                ))}
              </div>
            </Card>
          )}
        </div>

        <aside className="space-y-6 lg:col-span-4">
          <Card>
            <CardHeader className="mb-3">
              <div>
                <CardTitle className="flex items-center gap-2">
                  <Sparkles className="h-4 w-4 text-olive" />
                  Resume Match Analysis
                </CardTitle>
                <CardDescription>45% skills · 20% role · 15% exp · 5% edu · 15% pref</CardDescription>
              </div>
            </CardHeader>
            {job.match ? (
              <>
                <div className="flex justify-center py-2">
                  <ProgressCircle value={Math.round(job.match.match_percentage)} size={140} strokeWidth={12} label="match" />
                </div>
                <p className="mt-2 text-xs text-olive/78 text-center">{job.match.experience_compatibility}</p>
                <div className="mt-4 space-y-2 border-t border-olive/14 pt-3 text-xs">
                  {Object.entries(job.match.score_breakdown).map(([k, v]) => (
                    <div key={k} className="flex justify-between capitalize">
                      <span className="text-olive/75">{k}</span>
                      <span className="font-semibold text-olive">{Math.round(v)}%</span>
                    </div>
                  ))}
                </div>
                <div className="mt-4 space-y-3 border-t border-olive/14 pt-3">
                  <div>
                    <p className="text-xs font-semibold flex items-center gap-1.5 text-olive">
                      <CheckCircle2 className="h-3.5 w-3.5 text-olive" /> Matched ({job.match.matched_skills.length})
                    </p>
                    <div className="mt-1.5 flex flex-wrap gap-1.5">
                      {job.match.matched_skills.map((s) => <Badge key={s} variant="success">{s}</Badge>)}
                    </div>
                  </div>
                  <div>
                    <p className="text-xs font-semibold flex items-center gap-1.5 text-olive">
                      <AlertTriangle className="h-3.5 w-3.5 text-olive/75" /> Missing ({job.match.missing_skills.length})
                    </p>
                    <div className="mt-1.5 flex flex-wrap gap-1.5">
                      {job.match.missing_skills.map((s) => <Badge key={s} variant="warning">{s}</Badge>)}
                    </div>
                  </div>
                </div>
              </>
            ) : (
              <p className="text-xs text-olive/72">
                Upload and analyze your resume to see deterministic compatibility scores for this Youth4work posting.
              </p>
            )}
          </Card>
        </aside>
      </div>
    </div>
  );
}
