/**
 * CAMPUS NEXUS — Shared MetricCard (KPI card)
 * Shows a primary value, label, optional trend indicator, and optional sparkline area.
 */
import React from "react";
import { TrendingDown, TrendingUp, Minus } from "lucide-react";

type Trend = "up" | "down" | "flat";
type Intent = "normal" | "positive" | "warning" | "critical" | "info";

interface MetricCardProps {
  label: string;
  value: string | number;
  unit?: string;
  trend?: Trend;
  trendValue?: string;
  trendInverse?: boolean; // true = "up is good" (solar, savings)
  intent?: Intent;
  description?: string;
  icon?: React.ReactNode;
  className?: string;
  compact?: boolean;
}

const INTENT_VALUE_CLS: Record<Intent, string> = {
  normal:   "text-nx-text",
  positive: "text-[var(--color-success)]",
  warning:  "text-[var(--color-warning)]",
  critical: "text-[var(--color-critical)]",
  info:     "text-[var(--color-info)]",
};

function getTrendCls(trend: Trend, inverse: boolean) {
  if (trend === "flat") return "text-nx-text-muted";
  const isGood = inverse ? trend === "up" : trend === "down";
  return isGood ? "text-[var(--color-success)]" : "text-[var(--color-critical)]";
}

export function MetricCard({
  label,
  value,
  unit,
  trend,
  trendValue,
  trendInverse = false,
  intent = "normal",
  description,
  icon,
  className = "",
  compact = false,
}: MetricCardProps) {
  const trendCls = trend ? getTrendCls(trend, trendInverse) : "";
  const TrendIcon =
    trend === "up" ? TrendingUp : trend === "down" ? TrendingDown : Minus;

  return (
    <div
      className={[
        "bg-nx-surface border border-nx-border rounded-md shadow-xs",
        "flex flex-col gap-1 transition-shadow hover:shadow-sm",
        compact ? "p-3" : "p-4",
        className,
      ].join(" ")}
    >
      {/* Header row */}
      <div className="flex items-center justify-between gap-2">
        <span className="text-xs font-semibold text-nx-text-muted tracking-wide uppercase">
          {label}
        </span>
        {icon && (
          <span className="w-8 h-8 rounded-xs flex items-center justify-center bg-nx-surface-2 text-nx-action shrink-0">
            {icon}
          </span>
        )}
      </div>

      {/* Value */}
      <div className="flex items-baseline gap-1 mt-1">
        <span
          className={[
            compact ? "text-2xl" : "text-3xl",
            "font-bold tracking-tight tabular-nums leading-none",
            INTENT_VALUE_CLS[intent],
          ].join(" ")}
          data-metric
        >
          {value}
        </span>
        {unit && (
          <span className="text-xs font-medium text-nx-text-muted">{unit}</span>
        )}
      </div>

      {/* Trend + description */}
      {(trend || description) && (
        <div className="flex items-center gap-1 mt-1">
          {trend && (
            <span className={["inline-flex items-center gap-0.5 text-xs font-semibold", trendCls].join(" ")}>
              <TrendIcon className="w-3.5 h-3.5" aria-hidden="true" />
              {trendValue && <span>{trendValue}</span>}
            </span>
          )}
          {description && (
            <span className="text-xs text-nx-text-muted truncate">{description}</span>
          )}
        </div>
      )}
    </div>
  );
}
