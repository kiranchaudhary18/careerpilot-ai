import * as React from "react";
import { cn } from "@/lib/utils";

export type ButtonVariant = "primary" | "secondary" | "dark" | "ghost" | "danger";
export type ButtonSize = "sm" | "md" | "lg";

export interface ButtonProps
  extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: ButtonVariant;
  size?: ButtonSize;
  fullWidth?: boolean;
}

const variantClasses: Record<ButtonVariant, string> = {
  primary:
    "bg-olive text-cream hover:bg-olive-soft border border-olive font-semibold shadow-[0_1px_2px_rgba(61,74,50,0.18)]",
  secondary:
    "bg-cream-elevated text-olive border border-olive/22 hover:bg-sage/20 hover:border-olive/40 font-medium",
  dark:
    "bg-sage/30 text-olive hover:bg-sage/45 border border-sage/60 font-semibold",
  ghost:
    "bg-transparent text-olive/80 hover:bg-sage/20 hover:text-olive border border-transparent font-medium",
  danger:
    "bg-cream-muted text-olive border border-dashed border-olive/40 hover:bg-olive hover:text-cream font-medium",
};

const sizeClasses: Record<ButtonSize, string> = {
  sm: "h-8 px-3 text-xs rounded-lg gap-1.5",
  md: "h-10 px-4 text-sm rounded-lg gap-2",
  lg: "h-11 px-5 text-sm rounded-lg gap-2",
};

export function Button({
  className,
  variant = "primary",
  size = "md",
  fullWidth = false,
  type = "button",
  ...props
}: ButtonProps) {
  return (
    <button
      type={type}
      className={cn(
        "inline-flex items-center justify-center whitespace-nowrap transition-all duration-150 cursor-pointer disabled:opacity-45 disabled:cursor-not-allowed active:scale-[0.99]",
        variantClasses[variant],
        sizeClasses[size],
        fullWidth && "w-full",
        className
      )}
      {...props}
    />
  );
}
