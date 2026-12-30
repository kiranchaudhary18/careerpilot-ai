import { Suspense } from "react";
import { JobsDirectoryClient } from "@/components/jobs/JobsDirectoryClient";

export default function JobsPage() {
  return (
    <Suspense
      fallback={
        <div className="rounded-xl border border-olive/16 bg-cream-elevated p-8 text-sm text-olive/72">
          Loading job listings...
        </div>
      }
    >
      <JobsDirectoryClient />
    </Suspense>
  );
}
