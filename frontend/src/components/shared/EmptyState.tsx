import * as React from "react";
import { cn } from "@/lib/utils";

export interface EmptyStateProps {
  icon: React.ReactNode;
  title: string;
  description: string;
  action?: React.ReactNode;
  className?: string;
}

export function EmptyState({
  icon,
  title,
  description,
  action,
  className,
}: EmptyStateProps) {
  return (
    <div
      className={cn(
        "flex flex-col items-center justify-center rounded-xl border border-dashed border-olive/24 bg-cream-elevated px-6 py-12 text-center",
        className
      )}
    >
      <div className="flex h-12 w-12 items-center justify-center rounded-xl bg-sage/28 text-olive">
        {icon}
      </div>
      <h3 className="mt-4 text-base font-semibold text-olive">{title}</h3>
      <p className="mt-1.5 max-w-sm text-sm text-olive/68">{description}</p>
      {action && <div className="mt-5">{action}</div>}
    </div>
  );
}
