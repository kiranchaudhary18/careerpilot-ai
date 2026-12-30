import { Suspense } from "react";
import { DashboardLayout } from "@/components/layout/DashboardLayout";

export default function DashboardRouteLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <Suspense
      fallback={
        <div className="min-h-screen bg-cream text-olive flex items-center justify-center text-sm text-olive/75">
          Loading workspace...
        </div>
      }
    >
      <DashboardLayout>{children}</DashboardLayout>
    </Suspense>
  );
}
