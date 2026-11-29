/**
 * CAMPUS NEXUS — Button component
 * Variants: primary | secondary | outline | ghost | destructive
 * Sizes: sm | md | lg
 * All interaction states handled via CSS tokens — no hardcoded colors.
 */
import React from "react";

type Variant = "primary" | "secondary" | "outline" | "ghost" | "destructive";
type Size = "sm" | "md" | "lg";

interface ButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: Variant;
  size?: Size;
  loading?: boolean;
  leftIcon?: React.ReactNode;
  rightIcon?: React.ReactNode;
  fullWidth?: boolean;
}

const BASE =
  "inline-flex items-center justify-center gap-2 font-semibold rounded-sm transition-all " +
  "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-nx-action focus-visible:ring-offset-1 " +
  "disabled:pointer-events-none disabled:opacity-50 select-none shrink-0";

const VARIANTS: Record<Variant, string> = {
  primary:
    "bg-nx-action text-nx-action-fg hover:bg-nx-action-hov active:scale-[0.98] shadow-xs",
  secondary:
    "bg-nx-sel-bg text-nx-sel-text border border-nx-action/30 hover:bg-green-100 active:scale-[0.98]",
  outline:
    "bg-transparent text-nx-action border border-nx-action hover:bg-nx-sel-bg active:scale-[0.98]",
  ghost:
    "bg-transparent text-nx-text-2 hover:bg-nx-surface-2 hover:text-nx-text active:scale-[0.98]",
  destructive:
    "bg-[var(--color-critical)] text-white hover:opacity-90 active:scale-[0.98] shadow-xs",
};

const SIZES: Record<Size, string> = {
  sm: "h-7 px-3 text-xs",
  md: "h-9 px-4 text-sm",
  lg: "h-11 px-5 text-base",
};

const ICON_SIZES: Record<Size, string> = {
  sm: "w-3.5 h-3.5",
  md: "w-4 h-4",
  lg: "w-5 h-5",
};

export function Button({
  variant = "primary",
  size = "md",
  loading = false,
  leftIcon,
  rightIcon,
  fullWidth,
  className = "",
  children,
  disabled,
  ...props
}: ButtonProps) {
  const cls = [
    BASE,
    VARIANTS[variant],
    SIZES[size],
    fullWidth ? "w-full" : "",
    className,
  ]
    .filter(Boolean)
    .join(" ");

  return (
    <button className={cls} disabled={disabled || loading} {...props}>
      {loading ? (
        <svg
          className={`animate-spin ${ICON_SIZES[size]}`}
          fill="none"
          viewBox="0 0 24 24"
          aria-hidden="true"
        >
          <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
          <path
            className="opacity-75"
            fill="currentColor"
            d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z"
          />
        </svg>
      ) : (
        leftIcon && <span className={`shrink-0 ${ICON_SIZES[size]}`}>{leftIcon}</span>
      )}
      {children && <span>{children}</span>}
      {rightIcon && !loading && (
        <span className={`shrink-0 ${ICON_SIZES[size]}`}>{rightIcon}</span>
      )}
    </button>
  );
}
