/**
 * CAMPUS NEXUS — IncidentCard
 */
import React from "react";
import { Badge } from "@/components/ui/Badge";
import { AlertTriangle, CheckCircle2, Clock, Wrench } from "lucide-react";

type IncidentSeverity = "critical" | "high" | "medium" | "low";
type IncidentStatus = "open" | "investigating" | "resolved" | "scheduled";

interface IncidentCardProps {
  id: string;
  title: string;
  building?: string;
  severity?: IncidentSeverity;
  status?: IncidentStatus;
  timestamp?: string;
  description?: string;
  onClick?: () => void;
  className?: string;
}

const SEV_INTENT: Record<IncidentSeverity, "critical" | "warning" | "info" | "neutral"> = {
  critical: "critical",
  high:     "warning",
  medium:   "info",
  low:      "neutral",
};

const STATUS_ICON: Record<IncidentStatus, React.ElementType> = {
  open:          AlertTriangle,
  investigating: Clock,
  resolved:      CheckCircle2,
  scheduled:     Wrench,
};

const STATUS_INTENT: Record<IncidentStatus, "critical" | "warning" | "success" | "maintenance"> = {
  open:          "critical",
  investigating: "warning",
  resolved:      "success",
  scheduled:     "maintenance",
};

export function IncidentCard({
  id,
  title,
  building,
  severity = "medium",
  status = "open",
  timestamp,
  description,
  onClick,
  className = "",
}: IncidentCardProps) {
  const StatusIcon = STATUS_ICON[status];
  return (
    <div
      role={onClick ? "button" : undefined}
      tabIndex={onClick ? 0 : undefined}
      onClick={onClick}
      onKeyDown={onClick ? (e) => e.key === "Enter" && onClick() : undefined}
      className={[
        "bg-nx-surface border border-nx-border rounded-md p-4 space-y-2",
        "transition-shadow hover:shadow-sm",
        onClick ? "cursor-pointer hover:border-nx-action/40" : "",
        // Left accent based on severity
        severity === "critical"
          ? "border-l-2 border-l-[var(--color-critical)]"
          : severity === "high"
          ? "border-l-2 border-l-[var(--color-warning)]"
          : "",
        className,
      ].filter(Boolean).join(" ")}
    >
      <div className="flex items-start justify-between gap-2">
        <div className="flex items-start gap-2 min-w-0">
          <StatusIcon className="w-4 h-4 mt-0.5 shrink-0 text-nx-text-muted" aria-hidden="true" />
          <div className="min-w-0">
            <div className="text-sm font-semibold text-nx-text leading-snug">{title}</div>
            {building && <div className="text-xs text-nx-text-muted">{building}</div>}
          </div>
        </div>
        <div className="flex flex-col items-end gap-1 shrink-0">
          <Badge intent={SEV_INTENT[severity]} size="sm">
            {severity.charAt(0).toUpperCase() + severity.slice(1)}
          </Badge>
          <Badge intent={STATUS_INTENT[status]} size="sm">
            {status.charAt(0).toUpperCase() + status.slice(1)}
          </Badge>
        </div>
      </div>
      {description && (
        <p className="text-xs text-nx-text-muted leading-relaxed line-clamp-2">{description}</p>
      )}
      <div className="flex items-center justify-between gap-2 text-2xs text-nx-text-muted">
        <span className="font-mono-tech">{id}</span>
        {timestamp && <span>{timestamp}</span>}
      </div>
    </div>
  );
}
