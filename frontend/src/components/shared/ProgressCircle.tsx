import { cn } from "@/lib/utils";

export interface ProgressCircleProps {
  value: number;
  size?: number;
  strokeWidth?: number;
  label?: string;
  sublabel?: string;
  tone?: "lime" | "graphite";
  className?: string;
}

export function ProgressCircle({
  value,
  size = 152,
  strokeWidth = 12,
  label,
  sublabel,
  tone = "lime",
  className,
}: ProgressCircleProps) {
  const clamped = Math.max(0, Math.min(100, value));
  const radius = (size - strokeWidth) / 2;
  const circumference = 2 * Math.PI * radius;
  const dashOffset = circumference - (clamped / 100) * circumference;

  return (
    <div
      className={cn("relative inline-flex items-center justify-center", className)}
      style={{ width: size, height: size }}
      role="progressbar"
      aria-valuenow={clamped}
      aria-valuemin={0}
      aria-valuemax={100}
      aria-label={label ?? "Progress score"}
    >
      <svg width={size} height={size} className="-rotate-90">
        <circle
          cx={size / 2}
          cy={size / 2}
          r={radius}
          fill="none"
          stroke={
            tone === "graphite"
              ? "rgba(246, 241, 231, 0.25)"
              : "rgba(163, 177, 138, 0.28)"
          }
          strokeWidth={strokeWidth}
        />
        <circle
          cx={size / 2}
          cy={size / 2}
          r={radius}
          fill="none"
          stroke={tone === "graphite" ? "#F6F1E7" : "#3D4A32"}
          strokeWidth={strokeWidth}
          strokeLinecap="round"
          strokeDasharray={circumference}
          strokeDashoffset={dashOffset}
          className="transition-[stroke-dashoffset] duration-500 ease-out"
        />
      </svg>
      <div className="absolute inset-0 flex flex-col items-center justify-center text-center">
        <span
          className={cn(
            "text-3xl font-bold tracking-tight",
            tone === "graphite" ? "text-cream" : "text-olive"
          )}
        >
          {clamped}
        </span>
        {label && (
          <span
            className={cn(
              "text-xs font-semibold",
              tone === "graphite" ? "text-cream/80" : "text-olive/70"
            )}
          >
            {label}
          </span>
        )}
        {sublabel && (
          <span
            className={cn(
              "mt-0.5 text-[11px]",
              tone === "graphite" ? "text-cream/65" : "text-olive/55"
            )}
          >
            {sublabel}
          </span>
        )}
      </div>
    </div>
  );
}
