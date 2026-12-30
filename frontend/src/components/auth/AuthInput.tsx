"use client";

import * as React from "react";
import { AnimatePresence, motion } from "framer-motion";
import { Eye, EyeOff } from "lucide-react";
import { cn } from "@/lib/utils";

export interface AuthInputProps
  extends Omit<React.InputHTMLAttributes<HTMLInputElement>, "size"> {
  label: string;
  leftIcon?: React.ReactNode;
  error?: string;
  helperText?: string;
  isPassword?: boolean;
}

export function AuthInput({
  label,
  id,
  leftIcon,
  error,
  helperText,
  isPassword = false,
  type = "text",
  className,
  ...props
}: AuthInputProps) {
  const generatedId = React.useId();
  const inputId = id || generatedId;
  const messageId = `${inputId}-msg`;
  const [visible, setVisible] = React.useState(false);

  const resolvedType = isPassword ? (visible ? "text" : "password") : type;

  return (
    <div className="space-y-1">
      <label
        htmlFor={inputId}
        className="block text-[11.5px] font-semibold tracking-wide text-olive/85"
      >
        {label}
      </label>

      <div className="relative">
        {leftIcon && (
          <span
            aria-hidden="true"
            className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-olive/45"
          >
            {leftIcon}
          </span>
        )}

        <input
          id={inputId}
          type={resolvedType}
          aria-invalid={Boolean(error)}
          aria-describedby={error || helperText ? messageId : undefined}
          className={cn(
            "h-10 w-full rounded-xl border bg-cream-elevated text-sm text-olive placeholder:text-olive/42 transition-all duration-200",
            "focus:border-olive focus:bg-cream-elevated focus:outline-none focus:ring-4 focus:ring-sage/30",
            "disabled:cursor-not-allowed disabled:opacity-60",
            leftIcon ? "pl-9" : "pl-3.5",
            isPassword ? "pr-10" : "pr-3.5",
            error
              ? "border-olive bg-cream-muted/70 focus:border-olive focus:ring-olive/18"
              : "border-olive/18 hover:border-olive/35",
            className
          )}
          {...props}
        />

        {isPassword && (
          <button
            type="button"
            onClick={() => setVisible((prev) => !prev)}
            aria-label={visible ? "Hide password" : "Show password"}
            aria-pressed={visible}
            disabled={props.disabled}
            className="absolute right-2 top-1/2 inline-flex h-8 w-8 -translate-y-1/2 cursor-pointer items-center justify-center rounded-lg text-olive/55 transition-colors hover:bg-sage/20 hover:text-olive disabled:cursor-not-allowed"
          >
            <AnimatePresence mode="wait" initial={false}>
              <motion.span
                key={visible ? "hide" : "show"}
                initial={{ opacity: 0, scale: 0.78 }}
                animate={{ opacity: 1, scale: 1 }}
                exit={{ opacity: 0, scale: 0.78 }}
                transition={{ duration: 0.14 }}
                className="inline-flex"
              >
                {visible ? (
                  <EyeOff className="h-4 w-4" />
                ) : (
                  <Eye className="h-4 w-4" />
                )}
              </motion.span>
            </AnimatePresence>
          </button>
        )}
      </div>

      {(error || helperText) && (
        <p
          id={messageId}
          role={error ? "alert" : undefined}
          className={cn(
            "text-[11px] leading-snug",
            error ? "font-semibold text-olive" : "text-olive/60"
          )}
        >
          {error || helperText}
        </p>
      )}
    </div>
  );
}
