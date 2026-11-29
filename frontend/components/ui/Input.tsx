/**
 * CAMPUS NEXUS — Input component
 */
import React from "react";
import { ChevronDown } from "lucide-react";

interface InputProps extends React.InputHTMLAttributes<HTMLInputElement> {
  label?: string;
  error?: string;
  hint?: string;
  leftElement?: React.ReactNode;
  rightElement?: React.ReactNode;
}

export function Input({ label, error, hint, leftElement, rightElement, className = "", id, ...props }: InputProps) {
  const inputId = id ?? label?.toLowerCase().replace(/\s+/g, "-");
  return (
    <div className="flex flex-col gap-1 w-full">
      {label && (
        <label htmlFor={inputId} className="text-xs font-semibold text-nx-text-2">
          {label}
        </label>
      )}
      <div className="relative flex items-center">
        {leftElement && (
          <span className="absolute left-3 text-nx-text-muted pointer-events-none flex items-center">
            {leftElement}
          </span>
        )}
        <input
          id={inputId}
          className={[
            "w-full h-9 px-3 py-2 text-sm bg-nx-surface border rounded-sm",
            "text-nx-text placeholder:text-nx-text-muted",
            "transition-colors duration-fast",
            "focus:outline-none focus:ring-2 focus:ring-nx-action focus:border-nx-action",
            error
              ? "border-[var(--color-critical)] focus:ring-[var(--color-critical)]"
              : "border-nx-border hover:border-nx-text-muted",
            leftElement ? "pl-8" : "",
            rightElement ? "pr-8" : "",
            className,
          ].filter(Boolean).join(" ")}
          {...props}
        />
        {rightElement && (
          <span className="absolute right-3 text-nx-text-muted flex items-center">
            {rightElement}
          </span>
        )}
      </div>
      {error && <p className="text-xs text-[var(--color-critical)] font-medium">{error}</p>}
      {hint && !error && <p className="text-xs text-nx-text-muted">{hint}</p>}
    </div>
  );
}

interface SelectProps extends React.SelectHTMLAttributes<HTMLSelectElement> {
  label?: string;
  error?: string;
  hint?: string;
}

export function Select({ label, error, hint, className = "", id, children, ...props }: SelectProps) {
  const selectId = id ?? label?.toLowerCase().replace(/\s+/g, "-");
  return (
    <div className="flex flex-col gap-1 w-full">
      {label && (
        <label htmlFor={selectId} className="text-xs font-semibold text-nx-text-2">
          {label}
        </label>
      )}
      <div className="relative flex items-center">
        <select
          id={selectId}
          className={[
            "w-full h-9 pl-3 pr-8 py-2 text-sm bg-nx-surface border rounded-sm",
            "text-nx-text",
            "transition-colors duration-fast appearance-none cursor-pointer",
            "focus:outline-none focus:ring-2 focus:ring-nx-action focus:border-nx-action",
            error
              ? "border-[var(--color-critical)]"
              : "border-nx-border hover:border-nx-text-muted",
            className,
          ].filter(Boolean).join(" ")}
          {...props}
        >
          {children}
        </select>
        <ChevronDown
          className="w-4 h-4 text-nx-text-muted pointer-events-none absolute right-2.5"
          aria-hidden="true"
        />
      </div>
      {error && <p className="text-xs text-[var(--color-critical)] font-medium">{error}</p>}
      {hint && !error && <p className="text-xs text-nx-text-muted">{hint}</p>}
    </div>
  );
}
