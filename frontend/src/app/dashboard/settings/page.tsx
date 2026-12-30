"use client";

import * as React from "react";
import { AlertCircle, Check, Database, Loader2, Sparkles, User } from "lucide-react";
import { PageHeader } from "@/components/shared/PageHeader";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import {
  Card,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/Card";
import { Input } from "@/components/ui/Input";
import { useAuth } from "@/lib/auth-context";
import { apiRequest, formatUserInitials } from "@/lib/api-client";
import type {
  AuthUser,
  CareerContextRecord,
  ProviderHealthResponse,
  ReadinessProbeResponse,
} from "@/types/api";

export default function SettingsPage() {
  const { user, refreshUser } = useAuth();
  const [fullName, setFullName] = React.useState(user?.full_name || "");
  const [targetRole, setTargetRole] = React.useState("");
  const [preferredLocation, setPreferredLocation] = React.useState("");
  const [employmentType, setEmploymentType] = React.useState("");
  const [experienceLevel, setExperienceLevel] = React.useState("");
  const [learningGoals, setLearningGoals] = React.useState("");

  const [providerHealth, setProviderHealth] = React.useState<ProviderHealthResponse | null>(null);
  const [readiness, setReadiness] = React.useState<ReadinessProbeResponse | null>(null);
  const [loading, setLoading] = React.useState(true);
  const [saving, setSaving] = React.useState(false);
  const [savedMsg, setSavedMsg] = React.useState<string | null>(null);
  const [error, setError] = React.useState<string | null>(null);

  React.useEffect(() => {
    let active = true;
    (async () => {
      try {
        const [me, ctx, ph, ready] = await Promise.all([
          apiRequest<AuthUser>("/api/v1/users/me"),
          apiRequest<CareerContextRecord>("/api/v1/assistant/context").catch(() => null),
          apiRequest<ProviderHealthResponse>("/api/v1/ai/provider-health").catch(() => null),
          apiRequest<ReadinessProbeResponse>("/health/ready", { skipAuth: true }).catch(() => null),
        ]);
        if (!active) return;
        setFullName(me.full_name);
        if (ctx) {
          setTargetRole(ctx.target_role || "");
          setPreferredLocation(ctx.preferred_location || "");
          setEmploymentType(ctx.preferred_employment_type || "");
          setExperienceLevel(ctx.experience_level || "");
          setLearningGoals((ctx.learning_goals || []).join(", "));
        }
        setProviderHealth(ph);
        setReadiness(ready);
      } catch (err) {
        if (active) setError(err instanceof Error ? err.message : "Failed to load profile settings.");
      } finally {
        if (active) setLoading(false);
      }
    })();
    return () => {
      active = false;
    };
  }, []);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setSavedMsg(null);
    setSaving(true);
    try {
      await apiRequest<AuthUser>("/api/v1/users/me", {
        method: "PATCH",
        body: { full_name: fullName.trim() },
      });
      await apiRequest<CareerContextRecord>("/api/v1/assistant/context", {
        method: "PATCH",
        body: {
          target_role: targetRole.trim() || null,
          preferred_location: preferredLocation.trim() || null,
          preferred_employment_type: employmentType.trim() || null,
          experience_level: experienceLevel.trim() || null,
          learning_goals: learningGoals.split(",").map((g) => g.trim()).filter(Boolean),
        },
      });
      await refreshUser();
      setSavedMsg("Profile and career preferences saved.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save settings.");
    } finally {
      setSaving(false);
    }
  };

  return (
    <form onSubmit={(e) => void handleSave(e)} className="space-y-6">
      <PageHeader
        title="Settings"
        description="Manage your real account profile, career preferences, and live system connection status."
        actions={
          <Button type="submit" variant="primary" disabled={saving || loading}>
            {saving ? <Loader2 className="h-4 w-4 animate-spin" /> : <Check className="h-4 w-4" />}
            {saving ? "Saving..." : "Save Changes"}
          </Button>
        }
      />

      {error && (
        <div role="alert" className="flex items-start gap-2.5 rounded-xl border border-dashed border-sage/60 bg-cream-muted px-4 py-3 text-sm text-olive">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-olive" />
          <span>{error}</span>
        </div>
      )}
      {savedMsg && (
        <div role="status" className="flex items-center gap-2 rounded-xl border border-sage/40 bg-sage/12 px-4 py-3 text-sm font-medium text-olive">
          <Check className="h-4 w-4 text-olive" />
          {savedMsg}
        </div>
      )}

      <Card>
        <CardHeader>
          <div>
            <CardTitle className="flex items-center gap-2">
              <User className="h-4 w-4 text-olive/70" />
              Account Profile
            </CardTitle>
            <CardDescription>Persisted via PATCH /api/v1/users/me</CardDescription>
          </div>
        </CardHeader>
        <div className="mb-5 flex items-center gap-4 rounded-xl border border-olive/16 bg-cream p-4">
          <div className="flex h-14 w-14 shrink-0 items-center justify-center rounded-xl border border-olive/25 bg-sage/14 text-lg font-bold text-olive">
            {formatUserInitials(fullName || user?.full_name)}
          </div>
          <div>
            <p className="text-sm font-semibold text-olive">{user?.full_name}</p>
            <p className="text-xs text-olive/70">{user?.email}</p>
          </div>
        </div>
        <div className="grid gap-4 sm:grid-cols-2">
          <Input
            label="Full Name"
            required
            value={fullName}
            onChange={(e) => setFullName(e.target.value)}
            disabled={loading}
          />
          <Input
            label="Email Address"
            type="email"
            value={user?.email || ""}
            disabled
            helperText="Account email is read-only."
          />
        </div>
      </Card>

      <Card>
        <CardHeader>
          <div>
            <CardTitle>Career Context & Preferences</CardTitle>
            <CardDescription>Used by the LangGraph agent and matching engine</CardDescription>
          </div>
        </CardHeader>
        <div className="grid gap-4 sm:grid-cols-2">
          <Input
            label="Target Role"
            value={targetRole}
            onChange={(e) => setTargetRole(e.target.value)}
            placeholder="e.g., Full-Stack Engineer"
          />
          <Input
            label="Preferred Location"
            value={preferredLocation}
            onChange={(e) => setPreferredLocation(e.target.value)}
            placeholder="e.g., Remote"
          />
          <Input
            label="Preferred Employment Type"
            value={employmentType}
            onChange={(e) => setEmploymentType(e.target.value)}
            placeholder="e.g., Full-time"
          />
          <Input
            label="Experience Level"
            value={experienceLevel}
            onChange={(e) => setExperienceLevel(e.target.value)}
            placeholder="e.g., mid"
          />
          <div className="sm:col-span-2">
            <Input
              label="Learning Goals (comma-separated)"
              value={learningGoals}
              onChange={(e) => setLearningGoals(e.target.value)}
              placeholder="e.g., LangGraph, PostgreSQL indexing, System design"
            />
          </div>
        </div>
      </Card>

      <Card>
        <CardHeader className="mb-3">
          <div>
            <CardTitle className="flex items-center gap-2">
              <Database className="h-4 w-4 text-olive/70" />
              Live System Status
            </CardTitle>
            <CardDescription>Real backend readiness metadata (no secrets exposed)</CardDescription>
          </div>
        </CardHeader>
        <div className="grid gap-3 sm:grid-cols-3 text-xs">
          <div className="rounded-xl border border-olive/16 bg-cream p-3.5 space-y-1.5">
            <p className="text-olive/70">Cloud Database (Neon)</p>
            <Badge variant={readiness?.checks.database === "ok" ? "lime" : "warning"}>
              {readiness?.checks.database || "unavailable"}
            </Badge>
          </div>
          <div className="rounded-xl border border-olive/16 bg-cream p-3.5 space-y-1.5">
            <p className="text-olive/70 flex items-center gap-1">
              <Sparkles className="h-3.5 w-3.5 text-olive" /> LLM Provider
            </p>
            <Badge variant={providerHealth?.configured ? "lime" : "warning"}>
              {providerHealth ? `${providerHealth.provider_name} · ${providerHealth.model_name}` : "unavailable"}
            </Badge>
          </div>
          <div className="rounded-xl border border-olive/16 bg-cream p-3.5 space-y-1.5">
            <p className="text-olive/70">Embeddings Provider</p>
            <Badge variant={providerHealth?.embedding_configured ? "lime" : "warning"}>
              {providerHealth
                ? `${providerHealth.embedding_provider}: ${providerHealth.embedding_configured ? "configured" : "not configured"}`
                : "unavailable"}
            </Badge>
          </div>
        </div>
      </Card>
    </form>
  );
}
