import * as React from "react";
import { cn } from "@/lib/utils";

export interface StatCardProps {
  label: string;
  value: string;
  change?: string;
  changeLabel?: string;
  icon?: React.ReactNode;
  tone?: "neutral" | "lime" | "dark";
  className?: string;
}

export function StatCard({
  label,
  value,
  change,
  changeLabel,
  icon,
  tone = "neutral",
  className,
}: StatCardProps) {
  const isSage = tone === "lime";
  const isDark = tone === "dark";

  return (
    <div
      className={cn(
        "rounded-xl border p-5 transition-all duration-150 hover:shadow-[0_6px_20px_rgba(61,74,50,0.08)]",
        isDark
          ? "border-olive-deep bg-olive text-cream"
          : isSage
          ? "border-sage/55 bg-sage/20 text-olive"
          : "border-olive/12 bg-cream-elevated text-olive shadow-[0_2px_10px_rgba(61,74,50,0.04)]",
        className
      )}
    >
      <div className="flex items-start justify-between gap-3">
        <p
          className={cn(
            "text-xs font-semibold uppercase tracking-[0.08em]",
            isDark ? "text-cream/75" : "text-olive/70"
          )}
        >
          {label}
        </p>
        {icon && (
          <span
            className={cn(
              "inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-lg",
              isDark
                ? "bg-sage/25 text-cream"
                : isSage
                ? "bg-olive text-cream"
                : "bg-sage/28 text-olive"
            )}
          >
            {icon}
          </span>
        )}
      </div>

      <p
        className={cn(
          "mt-3 text-3xl font-bold tracking-tight",
          isDark ? "text-cream" : "text-olive"
        )}
      >
        {value}
      </p>

      {(change || changeLabel) && (
        <div className="mt-2.5 flex flex-wrap items-center gap-1.5 text-xs">
          {change && (
            <span
              className={cn(
                "rounded-md px-2 py-0.5 font-semibold",
                isDark
                  ? "bg-sage text-olive"
                  : isSage
                  ? "bg-olive/12 text-olive"
                  : "bg-sage/25 text-olive"
              )}
            >
              {change}
            </span>
          )}
          {changeLabel && (
            <span className={isDark ? "text-cream/70" : "text-olive/65"}>
              {changeLabel}
            </span>
          )}
        </div>
      )}
    </div>
  );
}
