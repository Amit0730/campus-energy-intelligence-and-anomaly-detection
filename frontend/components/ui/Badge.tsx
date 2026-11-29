/**
 * CAMPUS NEXUS — Badge component
 * intent: success | warning | critical | info | offline | maintenance | neutral
 */
import React from "react";

type Intent = "success" | "warning" | "critical" | "info" | "offline" | "maintenance" | "neutral";
type BadgeSize = "sm" | "md";

interface BadgeProps extends React.HTMLAttributes<HTMLSpanElement> {
  intent?: Intent;
  size?: BadgeSize;
  dot?: boolean;
}

const INTENT_CLS: Record<Intent, string> = {
  success:     "bg-[var(--color-success-bg)] text-[var(--color-success-text)] border border-[var(--color-success-border)]",
  warning:     "bg-[var(--color-warning-bg)] text-[var(--color-warning-text)] border border-[var(--color-warning-border)]",
  critical:    "bg-[var(--color-critical-bg)] text-[var(--color-critical-text)] border border-[var(--color-critical-border)]",
  info:        "bg-[var(--color-info-bg)] text-[var(--color-info-text)] border border-[var(--color-info-border)]",
  offline:     "bg-[var(--color-offline-bg)] text-[var(--color-offline-text)] border border-[var(--color-offline-border)]",
  maintenance: "bg-[var(--color-maintenance-bg)] text-[var(--color-maintenance-text)] border border-[var(--color-maintenance-border)]",
  neutral:     "bg-nx-surface-2 text-nx-text-2 border border-nx-border",
};

const DOT_CLS: Record<Intent, string> = {
  success:     "bg-[var(--color-success)]",
  warning:     "bg-[var(--color-warning)]",
  critical:    "bg-[var(--color-critical)]",
  info:        "bg-[var(--color-info)]",
  offline:     "bg-[var(--color-offline)]",
  maintenance: "bg-[var(--color-maintenance)]",
  neutral:     "bg-nx-text-muted",
};

const SIZE_CLS: Record<BadgeSize, string> = {
  sm: "px-1.5 py-0.5 text-2xs",
  md: "px-2 py-0.5 text-xs",
};

export function Badge({ intent = "neutral", size = "md", dot, className = "", children, ...props }: BadgeProps) {
  return (
    <span
      className={[
        "inline-flex items-center gap-1 font-semibold rounded-pill leading-none",
        INTENT_CLS[intent],
        SIZE_CLS[size],
        className,
      ].filter(Boolean).join(" ")}
      {...props}
    >
      {dot && (
        <span className={["w-1.5 h-1.5 rounded-full shrink-0", DOT_CLS[intent]].join(" ")} aria-hidden="true" />
      )}
      {children}
    </span>
  );
}
