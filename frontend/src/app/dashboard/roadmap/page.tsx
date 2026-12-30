"use client";

import * as React from "react";
import {
  AlertCircle,
  CheckCircle2,
  ExternalLink,
  Loader2,
  Map as MapIcon,
  Plus,
  Sparkles,
  Trash2,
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
import { Input } from "@/components/ui/Input";
import { apiRequest } from "@/lib/api-client";
import type {
  CareerGoalRecord,
  CareerRoadmapDetail,
  CareerRoadmapSummary,
  ProgressOverviewResponse,
  ResumeRecord,
  VerifiedResourceItem,
} from "@/types/api";

export default function RoadmapPage() {
  const [goals, setGoals] = React.useState<CareerGoalRecord[]>([]);
  const [roadmaps, setRoadmaps] = React.useState<CareerRoadmapSummary[]>([]);
  const [activeRoadmap, setActiveRoadmap] = React.useState<CareerRoadmapDetail | null>(null);
  const [progress, setProgress] = React.useState<ProgressOverviewResponse | null>(null);
  const [resources, setResources] = React.useState<VerifiedResourceItem[]>([]);
  const [resumes, setResumes] = React.useState<ResumeRecord[]>([]);

  const [targetRole, setTargetRole] = React.useState("");
  const [experienceLevel, setExperienceLevel] = React.useState<"beginner" | "basic" | "intermediate" | "advanced">("beginner");
  const [currentSkills, setCurrentSkills] = React.useState("");
  const [targetSkills, setTargetSkills] = React.useState("");
  const [weeklyHours, setWeeklyHours] = React.useState(10);
  const [selectedResumeId, setSelectedResumeId] = React.useState("");

  const [loading, setLoading] = React.useState(true);
  const [busy, setBusy] = React.useState<string | null>(null);
  const [error, setError] = React.useState<string | null>(null);
  const [notice, setNotice] = React.useState<string | null>(null);

  const loadRoadmapDetail = React.useCallback(async (roadmapId: string) => {
    const [detail, prog] = await Promise.all([
      apiRequest<CareerRoadmapDetail>(`/api/v1/career/roadmaps/${encodeURIComponent(roadmapId)}`),
      apiRequest<ProgressOverviewResponse>(`/api/v1/career/progress?roadmap_id=${encodeURIComponent(roadmapId)}`).catch(() => null),
    ]);
    setActiveRoadmap(detail);
    setProgress(prog);
  }, []);

  const loadAll = React.useCallback(async () => {
    setLoading(true);
    try {
      const [gList, rList, resList, verList] = await Promise.all([
        apiRequest<CareerGoalRecord[]>("/api/v1/career/goals"),
        apiRequest<CareerRoadmapSummary[]>("/api/v1/career/roadmaps"),
        apiRequest<ResumeRecord[]>("/api/v1/resumes/").catch(() => [] as ResumeRecord[]),
        apiRequest<{ items: VerifiedResourceItem[]; total: number }>("/api/v1/career/recommendations/resources").catch(() => ({ items: [], total: 0 })),
      ]);
      setGoals(gList);
      setRoadmaps(rList);
      setResumes(resList);
      setResources(verList.items);
      if (resList.length > 0 && !selectedResumeId) setSelectedResumeId(resList[0].id);
      const preferred = rList.find((r) => r.is_active) || rList[0];
      if (preferred) {
        await loadRoadmapDetail(preferred.id);
      } else {
        setActiveRoadmap(null);
        setProgress(null);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load career roadmap data.");
    } finally {
      setLoading(false);
    }
  }, [loadRoadmapDetail, selectedResumeId]);

  React.useEffect(() => {
    let active = true;
    (async () => {
      try {
        const [gList, rList, resList, verList] = await Promise.all([
          apiRequest<CareerGoalRecord[]>("/api/v1/career/goals"),
          apiRequest<CareerRoadmapSummary[]>("/api/v1/career/roadmaps"),
          apiRequest<ResumeRecord[]>("/api/v1/resumes/").catch(() => [] as ResumeRecord[]),
          apiRequest<{ items: VerifiedResourceItem[]; total: number }>("/api/v1/career/recommendations/resources").catch(() => ({ items: [], total: 0 })),
        ]);
        if (!active) return;
        setGoals(gList);
        setRoadmaps(rList);
        setResumes(resList);
        setResources(verList.items);
        if (resList.length > 0) setSelectedResumeId(resList[0].id);
        const preferred = rList.find((r) => r.is_active) || rList[0];
        if (preferred) {
          const [detail, prog] = await Promise.all([
            apiRequest<CareerRoadmapDetail>(`/api/v1/career/roadmaps/${encodeURIComponent(preferred.id)}`),
            apiRequest<ProgressOverviewResponse>(`/api/v1/career/progress?roadmap_id=${encodeURIComponent(preferred.id)}`).catch(() => null),
          ]);
          if (!active) return;
          setActiveRoadmap(detail);
          setProgress(prog);
        }
      } catch (err) {
        if (active) setError(err instanceof Error ? err.message : "Failed to load career roadmap data.");
      } finally {
        if (active) setLoading(false);
      }
    })();
    return () => {
      active = false;
    };
  }, []);

  const handleCreateGoal = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!targetRole.trim()) return;
    setError(null);
    setNotice(null);
    setBusy("goal");
    try {
      await apiRequest<CareerGoalRecord>("/api/v1/career/goals", {
        method: "POST",
        body: {
          target_role: targetRole.trim(),
          current_experience_level: experienceLevel,
          current_skills: currentSkills.split(",").map((s) => s.trim()).filter(Boolean),
          target_skills: targetSkills.split(",").map((s) => s.trim()).filter(Boolean),
          weekly_hours: weeklyHours,
        },
      });
      setTargetRole("");
      setCurrentSkills("");
      setTargetSkills("");
      setNotice("Career goal created and saved in PostgreSQL.");
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to create career goal.");
    } finally {
      setBusy(null);
    }
  };

  const handleGenerateRoadmap = async (goalId: string) => {
    setError(null);
    setNotice(null);
    setBusy(`gen-${goalId}`);
    try {
      const detail = await apiRequest<CareerRoadmapDetail>("/api/v1/career/roadmaps/generate", {
        method: "POST",
        body: {
          goal_id: goalId,
          resume_id: selectedResumeId || undefined,
        },
      });
      setActiveRoadmap(detail);
      setNotice(`Generated 5-phase roadmap "${detail.title}" using ${detail.model_name}.`);
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to generate roadmap.");
    } finally {
      setBusy(null);
    }
  };

  const handleDeleteGoal = async (goalId: string) => {
    try {
      await apiRequest(`/api/v1/career/goals/${encodeURIComponent(goalId)}`, { method: "DELETE" });
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to delete goal.");
    }
  };

  const handleToggleTask = async (taskId: string, currentStatus: string, estimatedHours: number) => {
    const nextStatus = currentStatus === "completed" ? "pending" : "completed";
    setBusy(`task-${taskId}`);
    try {
      await apiRequest(`/api/v1/career/tasks/${encodeURIComponent(taskId)}/progress`, {
        method: "PATCH",
        body: {
          status: nextStatus,
          actual_hours_spent: nextStatus === "completed" ? estimatedHours : 0,
        },
      });
      if (activeRoadmap) await loadRoadmapDetail(activeRoadmap.id);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to update task progress.");
    } finally {
      setBusy(null);
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Career Roadmap"
        description="Define career goals, generate personalized 5-phase roadmaps via Groq AI, and track persisted progress."
        badge={<Badge variant="lime">Live Progress Tracking</Badge>}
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

      {/* Goal creator */}
      <Card>
        <CardHeader className="mb-3">
          <div>
            <CardTitle>Create Career Goal</CardTitle>
            <CardDescription>Saved in Neon PostgreSQL and used to tailor your AI roadmap</CardDescription>
          </div>
        </CardHeader>
        <form onSubmit={(e) => void handleCreateGoal(e)} className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          <Input
            label="Target Role"
            required
            value={targetRole}
            onChange={(e) => setTargetRole(e.target.value)}
            placeholder="e.g., AI Engineer"
          />
          <div>
            <label className="mb-1.5 block text-xs font-semibold text-olive">Experience Level</label>
            <select
              value={experienceLevel}
              onChange={(e) => setExperienceLevel(e.target.value as typeof experienceLevel)}
              className="h-10 w-full rounded-lg border border-olive/24 bg-cream-muted px-3 text-sm text-olive"
            >
              <option value="beginner">Beginner</option>
              <option value="basic">Basic</option>
              <option value="intermediate">Intermediate</option>
              <option value="advanced">Advanced</option>
            </select>
          </div>
          <Input
            label="Weekly Study Hours"
            type="number"
            min={1}
            max={60}
            value={String(weeklyHours)}
            onChange={(e) => setWeeklyHours(Math.max(1, Number(e.target.value) || 10))}
          />
          <Input
            label="Current Skills (comma-separated)"
            value={currentSkills}
            onChange={(e) => setCurrentSkills(e.target.value)}
            placeholder="Python, SQL, Git"
          />
          <Input
            label="Target Skills (comma-separated)"
            value={targetSkills}
            onChange={(e) => setTargetSkills(e.target.value)}
            placeholder="FastAPI, Docker, RAG"
          />
          <div className="flex items-end">
            <Button type="submit" variant="primary" fullWidth disabled={busy === "goal"}>
              {busy === "goal" ? <Loader2 className="h-4 w-4 animate-spin" /> : <Plus className="h-4 w-4" />}
              Save Career Goal
            </Button>
          </div>
        </form>
      </Card>

      {/* Goals list */}
      <Card>
        <CardHeader className="mb-3">
          <div>
            <CardTitle>Your Career Goals ({goals.length})</CardTitle>
            <CardDescription>Generate or regenerate a personalized Groq roadmap for any goal</CardDescription>
          </div>
          {resumes.length > 0 && (
            <select
              value={selectedResumeId}
              onChange={(e) => setSelectedResumeId(e.target.value)}
              className="h-9 rounded-lg border border-olive/24 bg-cream-muted px-2.5 text-xs text-olive"
            >
              <option value="">No resume link</option>
              {resumes.map((r) => (
                <option key={r.id} value={r.id}>{r.original_filename}</option>
              ))}
            </select>
          )}
        </CardHeader>
        {loading ? (
          <div className="flex items-center gap-2 py-6 text-xs text-olive/70">
            <Loader2 className="h-4 w-4 animate-spin" /> Loading goals...
          </div>
        ) : goals.length === 0 ? (
          <EmptyState
            icon={<MapIcon className="h-5 w-5" />}
            title="No career goals yet"
            description="Create a career goal above to generate a realistic 5-phase AI learning roadmap."
          />
        ) : (
          <div className="space-y-3">
            {goals.map((g) => (
              <div
                key={g.id}
                className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-olive/16 bg-cream px-4 py-3"
              >
                <div>
                  <p className="text-sm font-semibold text-olive">{g.target_role}</p>
                  <p className="text-xs text-olive/68">
                    {g.current_experience_level} · {g.weekly_hours} hrs/week · Target:{" "}
                    {g.target_skills.join(", ") || "General mastery"}
                  </p>
                </div>
                <div className="flex items-center gap-2">
                  <Button
                    size="sm"
                    variant="primary"
                    disabled={busy === `gen-${g.id}`}
                    onClick={() => void handleGenerateRoadmap(g.id)}
                  >
                    {busy === `gen-${g.id}` ? (
                      <>
                        <Loader2 className="h-3.5 w-3.5 animate-spin" />
                        Generating...
                      </>
                    ) : (
                      <>
                        <Sparkles className="h-3.5 w-3.5" />
                        Generate Roadmap
                      </>
                    )}
                  </Button>
                  <button
                    type="button"
                    onClick={() => void handleDeleteGoal(g.id)}
                    aria-label="Delete goal"
                    className="rounded-lg p-1.5 text-olive/65 hover:bg-sage/12 cursor-pointer"
                  >
                    <Trash2 className="h-4 w-4" />
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </Card>

      {/* Active Roadmap & Progress */}
      {activeRoadmap && (
        <div className="space-y-5">
          <Card>
            <CardHeader>
              <div>
                <CardTitle>{activeRoadmap.title}</CardTitle>
                <CardDescription>
                  {activeRoadmap.total_estimated_hours} est. hrs · ~{activeRoadmap.estimated_weeks} weeks at{" "}
                  {activeRoadmap.weekly_hours_budget} hrs/wk · Model: {activeRoadmap.model_name}
                </CardDescription>
              </div>
              <Badge variant="lime">
                {Math.round(progress?.metrics.overall_completion_percentage ?? 0)}% Complete
              </Badge>
            </CardHeader>
            {roadmaps.length > 1 && (
              <div className="mb-4 flex flex-wrap gap-2">
                {roadmaps.map((rm) => (
                  <button
                    key={rm.id}
                    type="button"
                    onClick={() => void loadRoadmapDetail(rm.id)}
                    className={`rounded-lg px-3 py-1 text-xs font-medium cursor-pointer ${
                      rm.id === activeRoadmap.id
                        ? "bg-olive text-cream font-semibold"
                        : "border border-olive/24 bg-cream text-olive"
                    }`}
                  >
                    v{rm.version_number} · {rm.target_role}
                  </button>
                ))}
              </div>
            )}
            <div className="h-2.5 w-full rounded-full bg-cream-muted mb-5">
              <div
                className="h-2.5 rounded-full bg-sage transition-all"
                style={{ width: `${Math.round(progress?.metrics.overall_completion_percentage ?? 0)}%` }}
              />
            </div>

            <div className="space-y-5">
              {activeRoadmap.phases.map((phase) => (
                <div key={phase.id} className="rounded-xl border border-olive/16 bg-cream p-4">
                  <h3 className="text-sm font-bold text-olive">
                    Phase {phase.phase_number}: {phase.title}
                  </h3>
                  <p className="mt-1 text-xs text-olive/72">{phase.description}</p>
                  <div className="mt-3 space-y-2">
                    {phase.tasks.map((task) => {
                      const done = task.status === "completed";
                      return (
                        <button
                          key={task.id}
                          type="button"
                          disabled={busy === `task-${task.id}`}
                          onClick={() => void handleToggleTask(task.id, task.status, task.estimated_hours)}
                          className="flex w-full items-start justify-between gap-3 rounded-lg border border-olive/14 bg-cream-elevated px-3.5 py-2.5 text-left hover:border-sage/50 cursor-pointer disabled:opacity-60"
                        >
                          <div className="flex items-start gap-2.5 min-w-0">
                            <CheckCircle2
                              className={`mt-0.5 h-4 w-4 shrink-0 ${
                                done ? "text-olive" : "text-olive/40"
                              }`}
                            />
                            <div className="min-w-0">
                              <p className={`text-xs font-semibold ${done ? "text-olive line-through" : "text-olive"}`}>
                                {task.title}
                              </p>
                              <p className="mt-0.5 text-[11px] text-olive/72">{task.description}</p>
                            </div>
                          </div>
                          <Badge variant={done ? "lime" : "default"} className="shrink-0">
                            {task.estimated_hours}h
                          </Badge>
                        </button>
                      );
                    })}
                  </div>
                </div>
              ))}
            </div>
          </Card>
        </div>
      )}

      {/* Verified Learning Resources */}
      {resources.length > 0 && (
        <Card>
          <CardHeader className="mb-3">
            <div>
              <CardTitle>Verified Learning Resources</CardTitle>
              <CardDescription>Curated official docs & reputable references</CardDescription>
            </div>
          </CardHeader>
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {resources.slice(0, 6).map((res, idx) => (
              <a
                key={idx}
                href={res.url}
                target="_blank"
                rel="noopener noreferrer"
                className="rounded-xl border border-olive/16 bg-cream p-3.5 hover:border-sage transition-colors"
              >
                <div className="flex items-start justify-between gap-2">
                  <p className="text-xs font-semibold text-olive">{res.title}</p>
                  <ExternalLink className="h-3.5 w-3.5 shrink-0 text-olive/60" />
                </div>
                <p className="mt-1 text-[11px] text-olive/68">{res.provider} · {res.related_skill}</p>
              </a>
            ))}
          </div>
        </Card>
      )}
    </div>
  );
}
