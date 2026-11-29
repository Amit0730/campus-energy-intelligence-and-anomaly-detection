/**
 * CAMPUS NEXUS — BuildingCard
 * Displays a building summary with live consumption, status, anomaly count.
 */
import React from "react";
import { Badge } from "@/components/ui/Badge";
import { Building2, Zap, AlertTriangle } from "lucide-react";

type BuildingStatus = "normal" | "warning" | "critical" | "offline" | "maintenance";

interface BuildingCardProps {
  id: string;
  name: string;
  type?: string;
  currentKw: number;
  baselineKw?: number;
  anomalyCount?: number;
  status?: BuildingStatus;
  occupancy?: number; // 0–100%
  onClick?: () => void;
  className?: string;
}

const STATUS_INTENT: Record<BuildingStatus, "success" | "warning" | "critical" | "offline" | "maintenance"> = {
  normal:      "success",
  warning:     "warning",
  critical:    "critical",
  offline:     "offline",
  maintenance: "maintenance",
};

const STATUS_LABEL: Record<BuildingStatus, string> = {
  normal:      "Normal",
  warning:     "Warning",
  critical:    "Alert",
  offline:     "Offline",
  maintenance: "Maintenance",
};

function UsageBar({ value, baseline }: { value: number; baseline?: number }) {
  const max = baseline ? Math.max(value, baseline) * 1.1 : value * 1.3 || 10;
  const pct = Math.min((value / max) * 100, 100);
  const isHigh = baseline && value > baseline * 1.1;
  return (
    <div className="w-full h-1.5 bg-[var(--chart-track)] rounded-pill overflow-hidden">
      <div
        className={`h-full rounded-pill transition-all ${isHigh ? "bg-[var(--color-warning)]" : "bg-[var(--chart-actual)]"}`}
        style={{ width: `${pct}%` }}
        aria-label={`${pct.toFixed(0)}% of maximum`}
      />
    </div>
  );
}

export function BuildingCard({
  id,
  name,
  type,
  currentKw,
  baselineKw,
  anomalyCount = 0,
  status = "normal",
  occupancy,
  onClick,
  className = "",
}: BuildingCardProps) {
  return (
    <div
      role={onClick ? "button" : undefined}
      tabIndex={onClick ? 0 : undefined}
      onClick={onClick}
      onKeyDown={onClick ? (e) => e.key === "Enter" && onClick() : undefined}
      className={[
        "bg-nx-surface border border-nx-border rounded-md p-4 space-y-3",
        "transition-shadow hover:shadow-sm",
        onClick ? "cursor-pointer hover:border-nx-action/40" : "",
        className,
      ].filter(Boolean).join(" ")}
    >
      {/* Header */}
      <div className="flex items-start justify-between gap-2">
        <div className="flex items-center gap-2 min-w-0">
          <span className="w-7 h-7 rounded-xs flex items-center justify-center bg-nx-surface-2 text-nx-action shrink-0">
            <Building2 className="w-3.5 h-3.5" />
          </span>
          <div className="min-w-0">
            <div className="text-sm font-semibold text-nx-text truncate">{name}</div>
            {type && <div className="text-2xs text-nx-text-muted">{type}</div>}
          </div>
        </div>
        <Badge intent={STATUS_INTENT[status]} size="sm" dot>
          {STATUS_LABEL[status]}
        </Badge>
      </div>

      {/* Consumption */}
      <div className="space-y-1">
        <div className="flex items-baseline justify-between gap-1">
          <div className="flex items-baseline gap-1">
            <span className="text-xl font-bold tabular-nums text-nx-text" data-metric>
              {currentKw.toFixed(1)}
            </span>
            <span className="text-xs text-nx-text-muted">kW</span>
          </div>
          {baselineKw !== undefined && (
            <span className="text-xs text-nx-text-muted">
              Baseline: {baselineKw.toFixed(0)} kW
            </span>
          )}
        </div>
        <UsageBar value={currentKw} baseline={baselineKw} />
      </div>

      {/* Footer row */}
      <div className="flex items-center justify-between gap-2 text-xs text-nx-text-muted">
        {anomalyCount > 0 ? (
          <span className="flex items-center gap-1 text-[var(--color-warning)] font-semibold">
            <AlertTriangle className="w-3.5 h-3.5" />
            {anomalyCount} anomal{anomalyCount === 1 ? "y" : "ies"}
          </span>
        ) : (
          <span className="flex items-center gap-1 text-[var(--color-success)]">
            <Zap className="w-3 h-3" />
            No anomalies
          </span>
        )}
        {occupancy !== undefined && (
          <span>Occupancy {occupancy}%</span>
        )}
      </div>
    </div>
  );
}
