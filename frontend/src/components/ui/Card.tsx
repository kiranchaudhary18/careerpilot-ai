import * as React from "react";
import { cn } from "@/lib/utils";

export interface CardProps extends React.HTMLAttributes<HTMLDivElement> {
  padding?: "none" | "sm" | "md" | "lg";
  surface?: "white" | "canvas" | "dark";
}

const paddingClasses = {
  none: "",
  sm: "p-4",
  md: "p-5 sm:p-6",
  lg: "p-6 sm:p-8",
};

const surfaceClasses = {
  white:
    "bg-cream-elevated text-olive border border-olive/12 shadow-[0_2px_10px_rgba(61,74,50,0.05)]",
  canvas: "bg-cream text-olive border border-olive/10",
  dark: "bg-olive text-cream border border-olive-deep shadow-[0_4px_16px_rgba(61,74,50,0.14)]",
};

export function Card({
  className,
  padding = "md",
  surface = "white",
  ...props
}: CardProps) {
  return (
    <div
      className={cn(
        "rounded-xl transition-shadow duration-150",
        surfaceClasses[surface],
        paddingClasses[padding],
        className
      )}
      {...props}
    />
  );
}

export function CardHeader({
  className,
  ...props
}: React.HTMLAttributes<HTMLDivElement>) {
  return (
    <div
      className={cn("flex items-start justify-between gap-4 mb-4", className)}
      {...props}
    />
  );
}

export function CardTitle({
  className,
  ...props
}: React.HTMLAttributes<HTMLHeadingElement>) {
  return (
    <h3
      className={cn("text-base font-semibold tracking-tight text-olive", className)}
      {...props}
    />
  );
}

export function CardDescription({
  className,
  ...props
}: React.HTMLAttributes<HTMLParagraphElement>) {
  return (
    <p className={cn("text-sm text-olive/68 mt-0.5", className)} {...props} />
  );
}
