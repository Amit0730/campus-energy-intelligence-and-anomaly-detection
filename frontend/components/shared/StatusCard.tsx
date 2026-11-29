/**
 * CAMPUS NEXUS — StatusCard (Card Variant F)
 * Displays service, hardware, or subsystem operational health.
 */
import React from "react";
import { Badge } from "@/components/ui/Badge";

type HealthState = "healthy" | "degraded" | "offline" | "disabled" | "unknown";

interface StatusCardProps {
  title: string;
  state: HealthState;
  stateLabel?: string;
  detail?: string;
  meta?: string;
  icon?: React.ReactNode;
  className?: string;
}

const STATE_INTENT: Record<HealthState, "success" | "warning" | "critical" | "offline" | "neutral"> = {
  healthy:  "success",
  degraded: "warning",
  offline:  "critical",
  disabled: "offline",
  unknown:  "neutral",
};

export function StatusCard({
  title,
  state,
  stateLabel,
  detail,
  meta,
  icon,
  className = "",
}: StatusCardProps) {
  return (
    <div
      className={[
        "bg-nx-surface border border-nx-border rounded-md p-4 flex items-start justify-between gap-3 shadow-xs",
        className,
      ].join(" ")}
    >
      <div className="flex items-start gap-2.5 min-w-0">
        {icon && (
          <span className="w-8 h-8 rounded-xs bg-nx-surface-2 text-nx-action flex items-center justify-center shrink-0">
            {icon}
          </span>
        )}
        <div className="min-w-0">
          <div className="text-xs font-semibold text-nx-text">{title}</div>
          {detail && <div className="text-xs text-nx-text-2 mt-0.5 truncate">{detail}</div>}
          {meta && <div className="text-2xs text-nx-text-muted font-mono-tech mt-1">{meta}</div>}
        </div>
      </div>
      <Badge intent={STATE_INTENT[state]} size="sm" dot>
        {stateLabel || state.charAt(0).toUpperCase() + state.slice(1)}
      </Badge>
    </div>
  );
}
