/**
 * CAMPUS NEXUS — Centralized Eco Intelligence Chart Theme
 * Connects Recharts directly to CSS custom properties for seamless Light / Dark theming.
 */
import React from "react";

export const CHART_COLORS = {
  actual:      "var(--chart-actual)",
  forecast:    "var(--chart-forecast)",
  baseline:    "var(--chart-baseline)",
  solar:       "var(--chart-solar)",
  grid:        "var(--chart-grid-elec)",
  battery:     "var(--chart-battery)",
  carbon:      "var(--chart-carbon)",
  anomaly:     "var(--chart-anomaly)",
  maintenance: "var(--chart-maintenance)",
  positive:    "var(--chart-positive)",
  neutral:     "var(--chart-neutral)",
  track:       "var(--chart-track)",
} as const;

export const CHART_AXIS_PROPS = {
  tick: {
    fontSize: 11,
    fill: "var(--color-text-muted)",
    fontFamily: "var(--font-jetbrains-mono), monospace",
  },
  axisLine: { stroke: "var(--color-border)" },
  tickLine: { stroke: "var(--color-border)" },
} as const;

export const CHART_GRID_PROPS = {
  strokeDasharray: "3 3",
  stroke: "var(--color-border)",
  opacity: 0.65,
} as const;

interface NxTooltipProps {
  active?: boolean;
  payload?: Array<{
    name?: string;
    value?: number | string;
    color?: string;
    dataKey?: string;
  }>;
  label?: string | number;
  unit?: string;
}

export function NxChartTooltip({ active, payload, label, unit }: NxTooltipProps) {
  if (!active || !payload || payload.length === 0) return null;

  return (
    <div className="bg-nx-elevated border border-nx-border rounded-sm px-3 py-2 shadow-md text-xs space-y-1.5">
      {label !== undefined && (
        <div className="font-mono-tech font-semibold text-nx-text border-b border-nx-border-sub pb-1">
          {label}
        </div>
      )}
      <div className="space-y-1">
        {payload.map((entry, idx) => (
          <div key={`${entry.dataKey}-${idx}`} className="flex items-center justify-between gap-4">
            <span className="flex items-center gap-1.5 text-nx-text-2">
              <span
                className="w-2 h-2 rounded-full shrink-0"
                style={{ backgroundColor: entry.color || "var(--color-action)" }}
              />
              {entry.name}
            </span>
            <span className="font-mono-tech font-semibold text-nx-text tabular-nums">
              {Array.isArray(entry.value)
                ? `${Number(entry.value[0]).toFixed(1)} – ${Number(entry.value[1]).toFixed(1)}`
                : typeof entry.value === "number"
                ? entry.value.toLocaleString(undefined, { maximumFractionDigits: 2 })
                : entry.value}
              {unit ? ` ${unit}` : ""}
            </span>
          </div>
        ))}
      </div>
    </div>
  );
}

export function ChartLegend({
  items,
}: {
  items: Array<{ label: string; color: string; dashed?: boolean }>;
}) {
  return (
    <div className="flex flex-wrap items-center gap-4 text-xs text-nx-text-2">
      {items.map((item) => (
        <div key={item.label} className="flex items-center gap-1.5">
          {item.dashed ? (
            <span
              className="w-3.5 h-0.5 inline-block border-t-2 border-dashed"
              style={{ borderColor: item.color }}
            />
          ) : (
            <span
              className="w-2.5 h-2.5 rounded-xs inline-block"
              style={{ backgroundColor: item.color }}
            />
          )}
          <span>{item.label}</span>
        </div>
      ))}
    </div>
  );
}
