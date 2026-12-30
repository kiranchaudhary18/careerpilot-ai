"use client";

import * as React from "react";
import Link from "next/link";
import { ArrowLeft, Bookmark, BookmarkCheck, MessageSquareCode } from "lucide-react";
import { Button } from "@/components/ui/Button";
import { apiRequest } from "@/lib/api-client";

export function JobDetailsActions({
  jobId,
  jobTitle,
  initialSaved = false,
}: {
  jobId: string;
  jobTitle: string;
  initialSaved?: boolean;
}) {
  const [savedOverride, setSavedOverride] = React.useState<boolean | null>(null);
  const saved = savedOverride ?? initialSaved;
  const [busy, setBusy] = React.useState(false);

  const handleToggle = async () => {
    setBusy(true);
    try {
      await apiRequest(`/api/v1/jobs/${encodeURIComponent(jobId)}/save`, {
        method: saved ? "DELETE" : "POST",
      });
      setSavedOverride(!saved);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="flex flex-wrap items-center gap-2.5">
      <Link
        href="/dashboard/jobs"
        className="inline-flex h-10 items-center justify-center gap-2 rounded-lg border border-olive/28 bg-cream-elevated px-4 text-sm font-medium text-olive hover:bg-sage/10 hover:border-olive/50 transition-colors"
      >
        <ArrowLeft className="h-4 w-4" />
        Back to Jobs
      </Link>

      <Button
        variant={saved ? "dark" : "secondary"}
        onClick={() => void handleToggle()}
        disabled={busy}
        aria-pressed={saved}
        className={saved ? "border-sage/60 text-olive" : undefined}
      >
        {saved ? (
          <>
            <BookmarkCheck className="h-4 w-4 text-olive" />
            Saved Job
          </>
        ) : (
          <>
            <Bookmark className="h-4 w-4" />
            Save Job
          </>
        )}
      </Button>

      <Link
        href={`/dashboard/interview?role=${encodeURIComponent(jobTitle)}`}
        className="inline-flex h-10 items-center justify-center gap-2 rounded-lg bg-sage px-4 text-sm font-semibold text-olive hover:bg-olive-soft transition-colors"
      >
        <MessageSquareCode className="h-4 w-4" />
        Prepare for Interview
      </Link>
    </div>
  );
}
