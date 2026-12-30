import * as React from "react";
import { cn } from "@/lib/utils";

export type BadgeVariant =
  | "default"
  | "lime"
  | "dark"
  | "outline"
  | "success"
  | "warning"
  | "muted";

export interface BadgeProps extends React.HTMLAttributes<HTMLSpanElement> {
  variant?: BadgeVariant;
}

const badgeClasses: Record<BadgeVariant, string> = {
  default: "bg-sage/22 text-olive border border-sage/45",
  lime: "bg-sage text-olive border border-sage font-semibold",
  dark: "bg-olive text-cream border border-olive font-semibold",
  outline: "bg-transparent text-olive border border-olive/28",
  success: "bg-sage/32 text-olive border border-sage/60 font-semibold",
  warning: "bg-cream-muted text-olive border border-dashed border-olive/35",
  muted: "bg-olive/[0.06] text-olive/75 border border-olive/12",
};

export function Badge({
  className,
  variant = "default",
  ...props
}: BadgeProps) {
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1 rounded-md px-2.5 py-0.5 text-xs font-medium whitespace-nowrap",
        badgeClasses[variant],
        className
      )}
      {...props}
    />
  );
}
