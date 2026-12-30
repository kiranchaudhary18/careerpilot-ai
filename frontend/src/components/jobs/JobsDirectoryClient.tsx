"use client";

import * as React from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import {
  AlertCircle,
  Bookmark,
  BookmarkCheck,
  Briefcase,
  Calendar,
  ChevronLeft,
  ChevronRight,
  ExternalLink,
  Globe,
  Loader2,
  MapPin,
  Search,
  Sparkles,
} from "lucide-react";
import { PageHeader } from "@/components/shared/PageHeader";
import { EmptyState } from "@/components/shared/EmptyState";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { apiRequest } from "@/lib/api-client";
import type {
  ResumeRecord,
  SavedJobRecord,
  UnifiedDiscoveryResponse,
  UnifiedJobRecord,
} from "@/types/api";

type DiscoveryTab = "all" | "india" | "remote" | "saved";

function formatRemoteBadge(status: UnifiedJobRecord["remote_status"]): string | null {
  if (status === "remote_worldwide") return "Remote · Worldwide";
  if (status === "remote_regional") return "Remote · Regional";
  if (status === "onsite") return "On-site";
  return null;
}

function formatDate(raw: string | null): string | null {
  if (!raw) return null;
  return raw.slice(0, 10);
}

function providerLabel(provider: UnifiedJobRecord["provider"]): string {
  return provider === "jobicy" ? "Jobicy" : "Youth4work";
}

export function JobsDirectoryClient() {
  const searchParams = useSearchParams();
  const initialQuery = searchParams.get("q") || "React Developer";

  const [tab, setTab] = React.useState<DiscoveryTab>("all");
  const [query, setQuery] = React.useState(initialQuery);
  const [location, setLocation] = React.useState("");
  const [jobType, setJobType] = React.useState("");
  const [providerFilter, setProviderFilter] = React.useState("all");
  const [remoteOnly, setRemoteOnly] = React.useState(false);
  const [skillsFilter, setSkillsFilter] = React.useState("");
  const [minMatch, setMinMatch] = React.useState(0);
  const [useResumeQueries, setUseResumeQueries] = React.useState(false);
  const [page, setPage] = React.useState(1);

  const [data, setData] = React.useState<UnifiedDiscoveryResponse | null>(null);
  const [savedJobs, setSavedJobs] = React.useState<SavedJobRecord[]>([]);
  const [resumes, setResumes] = React.useState<ResumeRecord[]>([]);
  const [selectedResumeId, setSelectedResumeId] = React.useState("");

  const [loading, setLoading] = React.useState(true);
  const [savingId, setSavingId] = React.useState<string | null>(null);
  const [error, setError] = React.useState<string | null>(null);
  const [notice, setNotice] = React.useState<string | null>(null);
  const activeAbortRef = React.useRef<AbortController | null>(null);

  const runDiscovery = React.useCallback(
    async (opts: {
      scope: "all" | "india" | "remote";
      nextPage: number;
      q: string;
      loc: string;
      jt: string;
      prov: string;
      remote: boolean;
      sk: string;
      mm: number;
      resumeMode: boolean;
      rid: string;
    }) => {
      // Cancel any superseded discovery request to prevent race conditions & wasted work.
      activeAbortRef.current?.abort();
      const controller = new AbortController();
      activeAbortRef.current = controller;

      setLoading(true);
      setError(null);
      try {
        const qs = new URLSearchParams({
          scope: opts.scope,
          page: String(opts.nextPage),
          page_size: "20",
        });
        if (opts.resumeMode) {
          qs.set("use_resume_queries", "true");
        } else if (opts.q.trim()) {
          qs.set("query", opts.q.trim());
        }
        if (opts.loc.trim()) qs.set("location", opts.loc.trim());
        if (opts.jt.trim()) qs.set("type", opts.jt.trim());
        if (opts.prov && opts.prov !== "all") qs.set("provider", opts.prov);
        if (opts.remote) qs.set("remote_only", "true");
        if (opts.sk.trim()) qs.set("skills", opts.sk.trim());
        if (opts.mm > 0) qs.set("min_match_score", String(opts.mm));
        if (opts.rid) qs.set("resume_id", opts.rid);

        const resp = await apiRequest<UnifiedDiscoveryResponse>(
          `/api/v1/jobs/discover?${qs.toString()}`,
          { signal: controller.signal }
        );
        if (activeAbortRef.current !== controller) return;
        setData(resp);
        setPage(resp.page);
        setUseResumeQueries(opts.resumeMode);
      } catch (err) {
        if (err instanceof DOMException && err.name === "AbortError") return;
        if (activeAbortRef.current !== controller) return;
        setData(null);
        setError(err instanceof Error ? err.message : "Failed to load live jobs from providers.");
      } finally {
        if (activeAbortRef.current === controller) {
          setLoading(false);
        }
      }
    },
    []
  );

  React.useEffect(() => {
    let active = true;
    (async () => {
      try {
        const [resList, savedList] = await Promise.all([
          apiRequest<ResumeRecord[]>("/api/v1/resumes/").catch(() => [] as ResumeRecord[]),
          apiRequest<SavedJobRecord[]>("/api/v1/jobs/saved").catch(() => [] as SavedJobRecord[]),
        ]);
        if (!active) return;
        setResumes(resList);
        setSavedJobs(savedList);
        const rid = resList[0]?.id || "";
        if (rid) setSelectedResumeId(rid);

        const qs = new URLSearchParams({
          scope: "all",
          query: initialQuery,
          page: "1",
          page_size: "20",
        });
        if (rid) qs.set("resume_id", rid);
        const resp = await apiRequest<UnifiedDiscoveryResponse>(
          `/api/v1/jobs/discover?${qs.toString()}`
        );
        if (active) setData(resp);
      } catch (err) {
        if (active) {
          setError(err instanceof Error ? err.message : "Unable to load live jobs.");
        }
      } finally {
        if (active) setLoading(false);
      }
    })();
    return () => {
      active = false;
    };
  }, [initialQuery]);

  const handleTabChange = (nextTab: DiscoveryTab) => {
    setTab(nextTab);
    setNotice(null);
    if (nextTab === "saved") return;
    void runDiscovery({
      scope: nextTab,
      nextPage: 1,
      q: query,
      loc: location,
      jt: jobType,
      prov: providerFilter,
      remote: remoteOnly,
      sk: skillsFilter,
      mm: minMatch,
      resumeMode: useResumeQueries,
      rid: selectedResumeId,
    });
  };

  const handleSearchSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    setNotice(null);
    const activeScope = tab === "saved" ? "all" : tab;
    setTab(activeScope);
    void runDiscovery({
      scope: activeScope,
      nextPage: 1,
      q: query,
      loc: location,
      jt: jobType,
      prov: providerFilter,
      remote: remoteOnly,
      sk: skillsFilter,
      mm: minMatch,
      resumeMode: false,
      rid: selectedResumeId,
    });
  };

  const handleMatchFromResume = () => {
    setNotice(null);
    const activeScope = tab === "saved" ? "all" : tab;
    setTab(activeScope);
    void runDiscovery({
      scope: activeScope,
      nextPage: 1,
      q: query,
      loc: location,
      jt: jobType,
      prov: providerFilter,
      remote: remoteOnly,
      sk: skillsFilter,
      mm: minMatch,
      resumeMode: true,
      rid: selectedResumeId,
    });
  };

  const handleSaveJob = async (job: UnifiedJobRecord) => {
    if (job.saved) {
      setNotice("This job is already bookmarked. Manage bookmarks in the Saved tab.");
      return;
    }
    setError(null);
    setSavingId(job.qualified_id);
    try {
      const saved = await apiRequest<SavedJobRecord>(
        `/api/v1/jobs/discover/${encodeURIComponent(job.qualified_id)}/save`,
        { method: "POST" }
      );
      setData((prev) =>
        prev
          ? {
              ...prev,
              items: prev.items.map((it) =>
                it.qualified_id === job.qualified_id ? { ...it, saved: true } : it
              ),
            }
          : prev
      );
      setSavedJobs((prev) =>
        prev.some((s) => s.job_id === saved.job_id) ? prev : [saved, ...prev]
      );
      setNotice(`Saved "${job.title}" (${providerLabel(job.provider)}) to your bookmarks.`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save job.");
    } finally {
      setSavingId(null);
    }
  };

  const handleRemoveSaved = async (internalJobId: string) => {
    setError(null);
    try {
      await apiRequest(`/api/v1/jobs/${encodeURIComponent(internalJobId)}/save`, {
        method: "DELETE",
      });
      setSavedJobs((prev) => prev.filter((s) => s.job_id !== internalJobId));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to remove saved job.");
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Live Job Matching"
        description="Unified real-time job discovery from Youth4work (India) and Jobicy (remote & global), matched deterministically to your resume."
        badge={<Badge variant="lime">Youth4work + Jobicy</Badge>}
        actions={
          <div className="flex flex-wrap items-center gap-2.5">
            {resumes.length > 0 && (
              <select
                value={selectedResumeId}
                onChange={(e) => setSelectedResumeId(e.target.value)}
                aria-label="Select resume"
                className="h-10 rounded-lg border border-olive/24 bg-cream-muted px-3 text-xs text-olive"
              >
                {resumes.map((r) => (
                  <option key={r.id} value={r.id}>
                    {r.original_filename}
                  </option>
                ))}
              </select>
            )}
            <Button variant="primary" onClick={handleMatchFromResume} disabled={loading}>
              <Sparkles className="h-4 w-4" />
              Match from My Resume
            </Button>
          </div>
        }
      />

      {/* Provider health strip */}
      {data?.providers && data.providers.length > 0 && (
        <div className="flex flex-wrap items-center gap-2 text-xs">
          {data.providers.map((p) => (
            <a
              key={p.provider}
              href={p.attribution_url}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center gap-2 rounded-lg border border-olive/20 bg-cream-elevated px-3 py-1.5 text-olive hover:border-sage/50"
            >
              <span
                className={`h-2 w-2 rounded-full ${
                  p.status === "operational" ? "bg-sage" : "bg-sage/45"
                }`}
              />
              <span className="font-semibold">{p.display_name}</span>
              <span className="text-olive/70">
                {p.status === "operational" ? `${p.count_returned} fetched` : "Unavailable"}
              </span>
            </a>
          ))}
          {data.duplicates_removed > 0 && (
            <span className="text-olive/65">
              · {data.duplicates_removed} duplicate{data.duplicates_removed === 1 ? "" : "s"} removed
            </span>
          )}
          {data.closed_filtered > 0 && (
            <span className="text-olive/65">
              · {data.closed_filtered} closed hidden
            </span>
          )}
        </div>
      )}

      {/* Tabs */}
      <div className="flex flex-wrap items-center gap-2">
        {(
          [
            { id: "all", label: "All Jobs" },
            { id: "india", label: "India Jobs (Youth4work)" },
            { id: "remote", label: "Remote Jobs (Jobicy)" },
            { id: "saved", label: `Saved Jobs (${savedJobs.length})` },
          ] as Array<{ id: DiscoveryTab; label: string }>
        ).map((t) => (
          <button
            key={t.id}
            type="button"
            onClick={() => handleTabChange(t.id)}
            className={`rounded-lg px-4 py-2 text-xs font-semibold cursor-pointer ${
              tab === t.id
                ? "bg-olive text-cream"
                : "border border-olive/24 bg-cream-elevated text-olive hover:border-sage/40"
            }`}
          >
            {t.label}
          </button>
        ))}
      </div>

      {data?.is_stale && (
        <div
          role="status"
          className="rounded-xl border border-olive/24 bg-cream-elevated px-4 py-2.5 text-xs text-olive/80"
        >
          Showing cached listings while fresh data refreshes in the background
          {data.stale_providers?.length ? ` (${data.stale_providers.join(", ")})` : ""}.
        </div>
      )}
      {data?.partial_failure && data.notice && (
        <div
          role="status"
          className="flex items-start gap-2.5 rounded-xl border border-dashed border-sage/55 bg-cream-muted px-4 py-3 text-xs text-olive"
        >
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-olive" />
          <span>Partial provider outage — showing live results from available source. {data.notice}</span>
        </div>
      )}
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
          className="rounded-xl border border-sage/35 bg-sage/10 px-4 py-3 text-sm text-olive"
        >
          {notice}
        </div>
      )}

      {tab !== "saved" && (
        <>
          <Card>
            <form onSubmit={handleSearchSubmit} className="grid gap-3 sm:grid-cols-2 lg:grid-cols-7">
              <div className="lg:col-span-2">
                <label className="mb-1 block text-xs font-semibold text-olive">
                  Role / Keywords
                </label>
                <input
                  type="text"
                  value={query}
                  onChange={(e) => setQuery(e.target.value)}
                  placeholder="e.g., React Developer"
                  className="h-10 w-full rounded-lg border border-olive/24 bg-cream-muted px-3 text-sm text-olive placeholder:text-olive/50"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-semibold text-olive">Provider</label>
                <select
                  value={providerFilter}
                  onChange={(e) => setProviderFilter(e.target.value)}
                  className="h-10 w-full rounded-lg border border-olive/24 bg-cream-muted px-3 text-sm text-olive"
                >
                  <option value="all">All Providers</option>
                  <option value="youth4work">Youth4work</option>
                  <option value="jobicy">Jobicy</option>
                </select>
              </div>
              <div>
                <label className="mb-1 block text-xs font-semibold text-olive">Location</label>
                <input
                  type="text"
                  value={location}
                  onChange={(e) => setLocation(e.target.value)}
                  placeholder="City or country"
                  className="h-10 w-full rounded-lg border border-olive/24 bg-cream-muted px-3 text-sm text-olive placeholder:text-olive/50"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-semibold text-olive">Job Type</label>
                <select
                  value={jobType}
                  onChange={(e) => setJobType(e.target.value)}
                  className="h-10 w-full rounded-lg border border-olive/24 bg-cream-muted px-3 text-sm text-olive"
                >
                  <option value="">All Types</option>
                  <option value="full-time">Full-time</option>
                  <option value="part-time">Part-time</option>
                  <option value="internship">Internship</option>
                  <option value="work-from-home">Work from home</option>
                </select>
              </div>
              <div>
                <label className="mb-1 block text-xs font-semibold text-olive">Skills</label>
                <input
                  type="text"
                  value={skillsFilter}
                  onChange={(e) => setSkillsFilter(e.target.value)}
                  placeholder="Python, React"
                  className="h-10 w-full rounded-lg border border-olive/24 bg-cream-muted px-3 text-sm text-olive placeholder:text-olive/50"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-semibold text-olive">
                  Min Match (%)
                </label>
                <div className="flex gap-2">
                  <input
                    type="number"
                    min={0}
                    max={100}
                    value={minMatch}
                    onChange={(e) =>
                      setMinMatch(Math.max(0, Math.min(100, Number(e.target.value) || 0)))
                    }
                    className="h-10 w-full rounded-lg border border-olive/24 bg-cream-muted px-2.5 text-sm text-olive"
                  />
                  <Button type="submit" variant="primary" className="shrink-0 px-3" disabled={loading}>
                    <Search className="h-4 w-4" />
                  </Button>
                </div>
              </div>
            </form>

            <div className="mt-3 flex flex-wrap items-center justify-between gap-2 text-xs text-olive/70">
              <label className="inline-flex items-center gap-2 cursor-pointer text-olive">
                <input
                  type="checkbox"
                  checked={remoteOnly}
                  onChange={(e) => setRemoteOnly(e.target.checked)}
                  className="h-4 w-4 rounded accent-[#3D4A32]"
                />
                Remote listings only
              </label>
              <span>
                {data?.resume_id_used
                  ? "Deterministic match: 45% skills · 20% role · 15% experience · 5% education · 15% preferences"
                  : "Upload & analyze a resume to unlock match percentages"}
              </span>
            </div>
          </Card>

          {loading ? (
            <div className="flex items-center justify-center gap-2 py-16 text-sm text-olive/75">
              <Loader2 className="h-5 w-5 animate-spin text-olive" />
              Fetching live jobs from Youth4work and Jobicy...
            </div>
          ) : !data || data.items.length === 0 ? (
            <EmptyState
              icon={<Briefcase className="h-5 w-5" />}
              title="No matching live jobs found"
              description="Try another tab, clear the location/provider filter, or lower the minimum match score."
            />
          ) : (
            <>
              <div className="space-y-4">
                {data.items.map((job) => {
                  const remoteLabel = formatRemoteBadge(job.remote_status);
                  const posted = formatDate(job.published_date);
                  const applyUrl = job.application_url || job.job_url;
                  return (
                    <Card
                      key={job.qualified_id}
                      padding="md"
                      className="hover:border-olive/40 transition-colors"
                    >
                      <div className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
                        <div className="min-w-0">
                          <div className="flex flex-wrap items-center gap-2">
                            <Link
                              href={`/dashboard/jobs/discover/${encodeURIComponent(job.qualified_id)}`}
                              className="text-base font-semibold text-olive hover:text-olive hover:underline underline-offset-4"
                            >
                              {job.title}
                            </Link>
                            <Badge variant={job.provider === "jobicy" ? "outline" : "default"}>
                              {providerLabel(job.provider)}
                            </Badge>
                            {remoteLabel && (
                              <Badge variant="default">
                                <Globe className="mr-1 h-3 w-3" />
                                {remoteLabel}
                              </Badge>
                            )}
                            {job.job_status === "unknown" && (
                              <Badge variant="warning">Status Unverified</Badge>
                            )}
                          </div>

                          <p className="mt-1 text-sm text-olive/78">
                            {job.company}
                            {job.salary ? ` · ${job.salary}` : ""}
                          </p>

                          <div className="mt-2 flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-olive/70">
                            {job.location && (
                              <span className="inline-flex items-center gap-1">
                                <MapPin className="h-3.5 w-3.5" />
                                {job.location}
                              </span>
                            )}
                            {job.job_type && (
                              <span className="inline-flex items-center gap-1 capitalize">
                                <Briefcase className="h-3.5 w-3.5" />
                                {job.job_type}
                              </span>
                            )}
                            {job.experience_years && <span>{job.experience_years}</span>}
                            {posted && (
                              <span className="inline-flex items-center gap-1">
                                <Calendar className="h-3.5 w-3.5" />
                                Posted {posted}
                              </span>
                            )}
                          </div>
                        </div>

                        <div className="flex flex-wrap items-center gap-2 shrink-0">
                          {job.match && (
                            <Badge variant="lime">
                              {Math.round(job.match.match_percentage)}% Match
                            </Badge>
                          )}
                          <Button
                            size="sm"
                            variant={job.saved ? "dark" : "secondary"}
                            disabled={savingId === job.qualified_id}
                            onClick={() => void handleSaveJob(job)}
                          >
                            {job.saved ? (
                              <BookmarkCheck className="h-4 w-4 text-olive" />
                            ) : (
                              <Bookmark className="h-4 w-4" />
                            )}
                            {job.saved ? "Saved" : "Save"}
                          </Button>
                        </div>
                      </div>

                      {job.match ? (
                        <div className="mt-3 space-y-2 border-t border-olive/14 pt-3 text-xs">
                          <p className="text-olive/75">{job.match.match_explanation}</p>
                          <div className="flex flex-wrap gap-1.5">
                            {job.match.matched_skills.slice(0, 5).map((s) => (
                              <Badge key={`m-${s}`} variant="success">
                                ✓ {s}
                              </Badge>
                            ))}
                            {job.match.missing_skills.slice(0, 4).map((s) => (
                              <Badge key={`x-${s}`} variant="warning">
                                Missing: {s}
                              </Badge>
                            ))}
                          </div>
                        </div>
                      ) : (
                        job.skills.length > 0 && (
                          <div className="mt-3 flex flex-wrap gap-1.5 border-t border-olive/14 pt-3">
                            {job.skills.slice(0, 6).map((s) => (
                              <Badge key={s} variant="default">
                                {s}
                              </Badge>
                            ))}
                          </div>
                        )
                      )}

                      <div className="mt-4 flex flex-wrap items-center justify-between gap-2 border-t border-olive/14 pt-3">
                        <span className="text-[11px] text-olive/60">
                          Source: {providerLabel(job.provider)} · ID {job.qualified_id}
                        </span>
                        <div className="flex flex-wrap items-center gap-2">
                          <Link
                            href={`/dashboard/jobs/discover/${encodeURIComponent(job.qualified_id)}`}
                            className="inline-flex h-9 items-center justify-center rounded-lg border border-olive/28 bg-cream px-3.5 text-xs font-semibold text-olive hover:border-sage"
                          >
                            Job Details
                          </Link>
                          {applyUrl && (
                            <a
                              href={applyUrl}
                              target="_blank"
                              rel="noopener noreferrer"
                              className="inline-flex h-9 items-center justify-center gap-1.5 rounded-lg bg-olive px-4 text-xs font-semibold text-cream hover:bg-olive-soft"
                            >
                              Apply on {providerLabel(job.provider)}
                              <ExternalLink className="h-3.5 w-3.5" />
                            </a>
                          )}
                        </div>
                      </div>
                    </Card>
                  );
                })}
              </div>

              <div className="flex items-center justify-between pt-2">
                <Button
                  size="sm"
                  variant="secondary"
                  disabled={page <= 1 || loading}
                  onClick={() =>
                    void runDiscovery({
                      scope: tab,
                      nextPage: page - 1,
                      q: query,
                      loc: location,
                      jt: jobType,
                      prov: providerFilter,
                      remote: remoteOnly,
                      sk: skillsFilter,
                      mm: minMatch,
                      resumeMode: useResumeQueries,
                      rid: selectedResumeId,
                    })
                  }
                >
                  <ChevronLeft className="h-4 w-4" />
                  Previous
                </Button>
                <span className="text-xs text-olive/72">
                  Page {page} · {data.total} total live results
                </span>
                <Button
                  size="sm"
                  variant="secondary"
                  disabled={!data.has_more || loading}
                  onClick={() =>
                    void runDiscovery({
                      scope: tab,
                      nextPage: page + 1,
                      q: query,
                      loc: location,
                      jt: jobType,
                      prov: providerFilter,
                      remote: remoteOnly,
                      sk: skillsFilter,
                      mm: minMatch,
                      resumeMode: useResumeQueries,
                      rid: selectedResumeId,
                    })
                  }
                >
                  Next
                  <ChevronRight className="h-4 w-4" />
                </Button>
              </div>
            </>
          )}
        </>
      )}

      {tab === "saved" &&
        (savedJobs.length === 0 ? (
          <EmptyState
            icon={<Bookmark className="h-5 w-5" />}
            title="No saved jobs yet"
            description="Bookmark any Youth4work or Jobicy listing to keep track of it here."
          />
        ) : (
          <div className="space-y-4">
            {savedJobs.map((s) => (
              <Card key={s.id} padding="md">
                <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <p className="text-base font-semibold text-olive">{s.job.title}</p>
                      <Badge variant="outline">{s.job.source}</Badge>
                    </div>
                    <p className="text-sm text-olive/75">
                      {s.job.company_name} · {s.job.location} · {s.job.employment_type}
                    </p>
                  </div>
                  <div className="flex gap-2">
                    {s.job.job_url && (
                      <a
                        href={s.job.job_url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="inline-flex h-9 items-center gap-1.5 rounded-lg bg-olive px-3.5 text-xs font-semibold text-cream hover:bg-olive-soft"
                      >
                        Apply
                        <ExternalLink className="h-3.5 w-3.5" />
                      </a>
                    )}
                    <Button
                      size="sm"
                      variant="danger"
                      onClick={() => void handleRemoveSaved(s.job_id)}
                    >
                      Remove
                    </Button>
                  </div>
                </div>
              </Card>
            ))}
          </div>
        ))}
    </div>
  );
}
