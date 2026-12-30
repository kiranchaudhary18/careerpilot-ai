import { cn } from "@/lib/utils";

export interface BrandMarkProps {
  theme?: "dark" | "light";
  compact?: boolean;
  className?: string;
}

export function BrandMark({
  theme = "light",
  compact = false,
  className,
}: BrandMarkProps) {
  const isDark = theme === "dark";
  return (
    <span className={cn("inline-flex items-center gap-2.5", className)}>
      <span
        className={cn(
          "inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-lg",
          isDark ? "bg-sage text-olive" : "bg-olive text-cream"
        )}
        aria-hidden="true"
      >
        <svg
          width="16"
          height="16"
          viewBox="0 0 16 16"
          fill="none"
          xmlns="http://www.w3.org/2000/svg"
        >
          <path
            d="M2.5 13.5L13.5 2.5M13.5 2.5H6.5M13.5 2.5V9.5"
            stroke="currentColor"
            strokeWidth="2.1"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
        </svg>
      </span>
      {!compact && (
        <span
          className={cn(
            "text-[15px] font-bold tracking-tight whitespace-nowrap",
            isDark ? "text-cream" : "text-olive"
          )}
        >
          CareerPilot{" "}
          <span className={cn("font-semibold", isDark ? "text-sage" : "text-olive/70")}>
            AI
          </span>
        </span>
      )}
    </span>
  );
}
