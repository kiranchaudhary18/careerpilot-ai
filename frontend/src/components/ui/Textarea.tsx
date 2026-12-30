import * as React from "react";
import { cn } from "@/lib/utils";

export interface TextareaProps
  extends React.TextareaHTMLAttributes<HTMLTextAreaElement> {
  label?: string;
  helperText?: string;
}

export function Textarea({
  className,
  label,
  helperText,
  id,
  ...props
}: TextareaProps) {
  const generatedId = React.useId();
  const textareaId = id ?? generatedId;

  return (
    <div className="w-full">
      {label && (
        <label
          htmlFor={textareaId}
          className="mb-1.5 block text-xs font-semibold text-olive"
        >
          {label}
        </label>
      )}
      <textarea
        id={textareaId}
        className={cn(
          "min-h-[112px] w-full rounded-lg border border-olive/20 bg-cream-muted/55 px-3 py-2.5 text-sm text-olive placeholder:text-olive/45 transition-colors focus:border-olive focus:bg-cream-elevated focus:outline-none disabled:cursor-not-allowed disabled:opacity-50 resize-y",
          className
        )}
        {...props}
      />
      {helperText && (
        <p className="mt-1 text-xs text-olive/65">{helperText}</p>
      )}
    </div>
  );
}
