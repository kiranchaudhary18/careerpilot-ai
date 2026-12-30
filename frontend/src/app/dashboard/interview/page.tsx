import { Suspense } from "react";
import { InterviewPrepClient } from "@/components/interview/InterviewPrepClient";

export default function InterviewPreparationPage() {
  return (
    <Suspense
      fallback={
        <div className="rounded-xl border border-olive/16 bg-cream-elevated p-8 text-sm text-olive/72">
          Loading interview workspace...
        </div>
      }
    >
      <InterviewPrepClient />
    </Suspense>
  );
}
