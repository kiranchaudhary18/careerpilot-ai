"use client";

import * as React from "react";
import { useParams } from "next/navigation";
import {
  AlertCircle,
  AlertTriangle,
  Briefcase,
  CheckCircle2,
  Loader2,
  MapPin,
  Sparkles,
} from "lucide-react";
import { ProgressCircle } from "@/components/shared/ProgressCircle";
import { Badge } from "@/components/ui/Badge";
import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/Card";
import { JobDetailsActions } from "@/components/jobs/JobDetailsActions";
import { apiRequest } from "@/lib/api-client";
import type { JobMatchRecord, JobRecord, SavedJobRecord, SkillGapApiResponse } from "@/types/api";

export default function JobDetailsPage() {
  const params = useParams<{ id: string }>();
  const jobId = params?.id ? decodeURIComponent(params.id) : "";

  const [job, setJob] = React.useState<JobRecord | null>(null);
  const [match, setMatch] = React.useState<JobMatchRecord | null>(null);
  const [gaps, setGaps] = React.useState<SkillGapApiResponse | null>(null);
  const [saved, setSaved] = React.useState(false);
  const [loading, setLoading] = React.useState(true);
  const [error, setError] = React.useState<string | null>(null);

  React.useEffect(() => {
    if (!jobId) return;
    let active = true;
    (async () => {
      setLoading(true);
      setError(null);
      try {
        const [jobData, savedList] = await Promise.all([
          apiRequest<JobRecord>(`/api/v1/jobs/${encodeURIComponent(jobId)}`),
          apiRequest<SavedJobRecord[]>("/api/v1/jobs/saved").catch(() => [] as SavedJobRecord[]),
        ]);
        if (!active) return;
        setJob(jobData);
        setSaved(savedList.some((s) => s.job_id === jobId));

        const [matchData, gapData] = await Promise.all([
          apiRequest<JobMatchRecord>(`/api/v1/matching/jobs/${encodeURIComponent(jobId)}`).catch(() => null),
          apiRequest<SkillGapApiResponse>(`/api/v1/matching/skill-gaps/${encodeURIComponent(jobId)}`).catch(() => null),
        ]);
        if (!active) return;
        setMatch(matchData);
        setGaps(gapData);
      } catch (err) {
        if (active) setError(err instanceof Error ? err.message : "Failed to load job details.");
      } finally {
        if (active) setLoading(false);
      }
    })();
    return () => {
      active = false;
    };
  }, [jobId]);

  if (loading) {
    return (
      <div className="flex items-center justify-center gap-2 py-20 text-sm text-olive/75">
        <Loader2 className="h-5 w-5 animate-spin text-olive" />
        Loading job details...
      </div>
    );
  }

  if (error || !job) {
    return (
      <div className="flex items-start gap-2.5 rounded-xl border border-dashed border-sage/60 bg-cream-muted px-4 py-4 text-sm text-olive">
        <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-olive" />
        <span>{error || "Job listing not found."}</span>
      </div>
    );
  }

  const missingSkills = [
    ...(gaps?.report.missing_required_skills || match?.missing_skills.required || []),
    ...(gaps?.report.missing_preferred_skills || match?.missing_skills.preferred || []),
  ];

  return (
    <div className="space-y-6">
      <Card padding="lg">
        <div className="flex flex-col gap-4 lg:flex-row lg:items-start lg:justify-between">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h1 className="text-2xl font-bold tracking-tight text-olive">{job.title}</h1>
              {job.source && <Badge variant="muted">{job.source}</Badge>}
            </div>
            <p className="mt-1 text-sm text-olive/75">{job.company_name}</p>
            <div className="mt-3 flex flex-wrap gap-4 text-xs text-olive/80">
              <span className="inline-flex items-center gap-1"><MapPin className="h-3.5 w-3.5" />{job.location}</span>
              <span className="inline-flex items-center gap-1"><Briefcase className="h-3.5 w-3.5" />{job.employment_type}</span>
            </div>
          </div>
          {match && (
            <Badge variant="lime" className="self-start text-sm px-3 py-1">
              {Math.round(match.overall_score)}% Match
            </Badge>
          )}
        </div>
        <div className="mt-5 border-t border-olive/14 pt-4">
          <JobDetailsActions jobId={job.id} jobTitle={job.title} initialSaved={saved} />
        </div>
      </Card>

      <div className="grid gap-6 lg:grid-cols-12 lg:items-start">
        <div className="space-y-6 lg:col-span-8">
          <Card>
            <CardHeader className="mb-3"><CardTitle>Job Description</CardTitle></CardHeader>
            <p className="text-sm leading-relaxed text-olive/85 whitespace-pre-wrap">{job.description}</p>
          </Card>

          {job.responsibilities.length > 0 && (
            <Card>
              <CardHeader className="mb-3"><CardTitle>Responsibilities</CardTitle></CardHeader>
              <ul className="space-y-2 text-sm text-olive/85 list-disc pl-5">
                {job.responsibilities.map((item, i) => <li key={i}>{item}</li>)}
              </ul>
            </Card>
          )}

          <Card>
            <div className="grid gap-6 sm:grid-cols-2">
              <div>
                <h3 className="text-sm font-semibold text-olive">Required Skills</h3>
                <div className="mt-3 flex flex-wrap gap-2">
                  {job.required_skills.map((s) => <Badge key={s} variant="default">{s}</Badge>)}
                </div>
              </div>
              <div>
                <h3 className="text-sm font-semibold text-olive">Preferred Skills</h3>
                <div className="mt-3 flex flex-wrap gap-2">
                  {job.preferred_skills.map((s) => <Badge key={s} variant="outline">{s}</Badge>)}
                </div>
              </div>
            </div>
          </Card>
        </div>

        <aside className="space-y-6 lg:col-span-4">
          <Card>
            <CardHeader className="mb-3">
              <div>
                <CardTitle className="flex items-center gap-2">
                  <Sparkles className="h-4 w-4 text-olive" />
                  Match Breakdown
                </CardTitle>
                <CardDescription>Computed by backend hybrid engine</CardDescription>
              </div>
            </CardHeader>
            {match ? (
              <>
                <div className="flex justify-center py-2">
                  <ProgressCircle value={Math.round(match.overall_score)} size={140} strokeWidth={12} label="overall" />
                </div>
                <div className="mt-4 space-y-2 border-t border-olive/14 pt-3 text-xs">
                  <div className="flex justify-between"><span>Skills</span><span className="font-semibold text-olive">{Math.round(match.skill_score)}%</span></div>
                  <div className="flex justify-between"><span>Experience</span><span className="font-semibold">{Math.round(match.experience_score)}%</span></div>
                  <div className="flex justify-between"><span>Education</span><span className="font-semibold">{Math.round(match.education_score)}%</span></div>
                  <div className="flex justify-between"><span>Semantic</span><span className="font-semibold">{Math.round(match.semantic_score)}%</span></div>
                </div>
                <div className="mt-4 space-y-3 border-t border-olive/14 pt-3">
                  <div>
                    <p className="text-xs font-semibold flex items-center gap-1.5 text-olive">
                      <CheckCircle2 className="h-3.5 w-3.5 text-olive" /> Matching Skills
                    </p>
                    <div className="mt-1.5 flex flex-wrap gap-1.5">
                      {match.matching_skills.length > 0 ? match.matching_skills.map((s) => <Badge key={s} variant="success">{s}</Badge>) : <span className="text-xs text-olive/65">None matched</span>}
                    </div>
                  </div>
                  <div>
                    <p className="text-xs font-semibold flex items-center gap-1.5 text-olive">
                      <AlertTriangle className="h-3.5 w-3.5 text-olive/75" /> Missing Skills
                    </p>
                    <div className="mt-1.5 flex flex-wrap gap-1.5">
                      {missingSkills.length > 0 ? missingSkills.map((s) => <Badge key={s} variant="warning">{s}</Badge>) : <span className="text-xs text-olive/65">None missing</span>}
                    </div>
                  </div>
                </div>
              </>
            ) : (
              <p className="text-xs text-olive/72">
                Upload and analyze a resume on the Resume Analyzer page to view real match scores and skill gaps for this job.
              </p>
            )}
          </Card>
        </aside>
      </div>
    </div>
  );
}
