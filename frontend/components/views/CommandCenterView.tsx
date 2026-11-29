"use client";

import React, { useEffect, useState } from "react";
import { Area, AreaChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Activity, AlertTriangle, Building2, Radio, Sun, Zap } from "lucide-react";
import { apiFetch, getWebSocketUrl } from "@/lib/api";
import { Badge } from "@/components/ui/Badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/Card";
import { Select } from "@/components/ui/Input";
import { SkeletonCard, SkeletonKPI } from "@/components/ui/Skeleton";
import { BuildingCard } from "@/components/shared/BuildingCard";
import { ErrorState, PageHeader } from "@/components/shared/EmptyState";
import { MetricCard } from "@/components/shared/MetricCard";
import {
  CHART_AXIS_PROPS,
  CHART_COLORS,
  CHART_GRID_PROPS,
  ChartLegend,
  NxChartTooltip,
} from "@/components/charts/ChartTheme";

export function CommandCenterView() {
  const [dataset, setDataset] = useState<"synthetic" | "bdg2">("synthetic");
  const [days, setDays] = useState(30);
  const [overview, setOverview] = useState<any>(null);
  const [risks, setRisks] = useState<any[]>([]);
  const [benchmarks, setBenchmarks] = useState<any>(null);
  const [liveFeed, setLiveFeed] = useState<any[]>([]);
  const [error, setError] = useState("");
  const [buildingView, setBuildingView] = useState<"table" | "cards">("table");

  function fetchAll() {
    setError("");
    Promise.all([
      apiFetch(`/analytics/overview?dataset=${dataset}&days=${days}`),
      apiFetch("/ml/health-and-risk"),
      apiFetch("/ml/benchmarks"),
    ])
      .then(([ov, hr, bm]) => {
        setOverview(ov);
        setRisks(hr.campus_risk || []);
        setBenchmarks(bm);
        setLiveFeed(ov.latest_live_readings || []);
      })
      .catch((e) => setError(e.message));
  }

  useEffect(() => {
    fetchAll();
  }, [dataset, days]);

  useEffect(() => {
    const wsUrl = getWebSocketUrl("telemetry");
    if (!wsUrl) return;
    let ws: WebSocket | null = null;
    try {
      ws = new WebSocket(wsUrl);
      ws.onmessage = (ev) => {
        try {
          const msg = JSON.parse(ev.data);
          if (msg.event_type === "reading" && msg.payload) {
            setLiveFeed((prev) => [msg.payload, ...prev.slice(0, 11)]);
          }
        } catch {
          // ignore malformed event
        }
      };
    } catch {
      // fallback polling already populates initial readings
    }
    return () => {
      ws?.close();
    };
  }, []);

  if (error) {
    return <ErrorState title="Command Center Telemetry Error" message={error} onRetry={fetchAll} />;
  }

  if (!overview) {
    return (
      <div className="space-y-6" aria-busy="true">
        <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
          <SkeletonKPI />
          <SkeletonKPI />
          <SkeletonKPI />
          <SkeletonKPI />
        </div>
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
          <div className="lg:col-span-2">
            <SkeletonCard rows={6} />
          </div>
          <SkeletonCard rows={6} />
        </div>
      </div>
    );
  }

  const s = overview.summary;

  return (
    <div className="space-y-6">
      <PageHeader
        title="Campus Command Center"
        badge={
          <Badge intent={dataset === "bdg2" ? "info" : "neutral"} dot>
            {overview.data_origin_label}
          </Badge>
        }
        subtitle="Unified operational energy intelligence across telemetry, solar PV, anomaly risk, and forecasting uncertainty."
        actions={
          <div className="flex flex-wrap items-center gap-2 w-full sm:w-auto">
            <div className="w-full sm:w-60">
              <Select
                aria-label="Dataset Source"
                value={dataset}
                onChange={(e) => setDataset(e.target.value as "synthetic" | "bdg2")}
              >
                <option value="synthetic">Synthetic 8-Building Campus</option>
                <option value="bdg2">Real BDG2 Fox Campus (2016-2017)</option>
              </Select>
            </div>
            <div className="w-full sm:w-36">
              <Select
                aria-label="Time Window"
                value={days}
                onChange={(e) => setDays(Number(e.target.value))}
              >
                <option value={14}>Last 14 Days</option>
                <option value={30}>Last 30 Days</option>
                <option value={90}>Last 90 Days</option>
              </Select>
            </div>
          </div>
        }
      />

      {/* Primary KPI Row */}
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        <MetricCard
          label="Gross Campus Demand"
          value={(s.gross_energy_kwh / 1000).toFixed(1)}
          unit="MWh"
          icon={<Zap className="w-4 h-4" />}
          description={`${days}-day window · ${overview.buildings.length} buildings`}
        />
        <MetricCard
          label="Solar PV Generation"
          value={(s.solar_generation_kwh / 1000).toFixed(1)}
          unit="MWh"
          intent="positive"
          trend="up"
          trendInverse
          trendValue={`${s.solar_offset_pct}%`}
          icon={<Sun className="w-4 h-4 text-[var(--chart-solar)]" />}
          description="renewable offset"
        />
        <MetricCard
          label="Active Incidents"
          value={s.active_incidents}
          intent={s.active_incidents > 0 ? "warning" : "normal"}
          icon={<AlertTriangle className="w-4 h-4 text-[var(--color-warning)]" />}
          description={`Sentinel F1: ${benchmarks?.sentinel_evaluation?.point_level?.F1 ?? "N/A"}`}
        />
        <MetricCard
          label="Day-Ahead Uncertainty"
          value={`±${benchmarks?.cqr_summary?.mean_half_width_kwh ?? "—"}`}
          unit="kWh"
          icon={<Activity className="w-4 h-4" />}
          description={`CQR Coverage: ${((benchmarks?.cqr_summary?.empirical_coverage ?? 0) * 100).toFixed(1)}%`}
        />
      </div>

      {/* Main Demand Chart + Risk & Live Stream */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
        <Card className="lg:col-span-2" noPadding>
          <div className="p-5 space-y-4">
            <CardHeader className="mb-0">
              <div>
                <CardTitle>Daily Gross Load vs. Solar PV & Net Grid Import</CardTitle>
                <CardDescription>Aggregated from local DuckDB / Parquet analytical warehouse</CardDescription>
              </div>
              <ChartLegend
                items={[
                  { label: "Gross Load", color: CHART_COLORS.actual },
                  { label: "Net Grid", color: CHART_COLORS.grid },
                  { label: "Solar PV", color: CHART_COLORS.solar },
                ]}
              />
            </CardHeader>
            <div className="h-72">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={overview.daily_series}>
                  <CartesianGrid {...CHART_GRID_PROPS} />
                  <XAxis dataKey="day" {...CHART_AXIS_PROPS} />
                  <YAxis {...CHART_AXIS_PROPS} />
                  <Tooltip content={<NxChartTooltip unit="kWh" />} />
                  <Area
                    type="monotone"
                    dataKey="gross_kwh"
                    name="Gross Load (kWh)"
                    stroke={CHART_COLORS.actual}
                    strokeWidth={2}
                    fill={CHART_COLORS.actual}
                    fillOpacity={0.14}
                  />
                  <Area
                    type="monotone"
                    dataKey="net_grid_kwh"
                    name="Net Grid (kWh)"
                    stroke={CHART_COLORS.grid}
                    strokeWidth={1.75}
                    fill={CHART_COLORS.grid}
                    fillOpacity={0.08}
                  />
                  <Area
                    type="monotone"
                    dataKey="solar_kwh"
                    name="Solar PV (kWh)"
                    stroke={CHART_COLORS.solar}
                    strokeWidth={1.75}
                    fill={CHART_COLORS.solar}
                    fillOpacity={0.18}
                  />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          </div>
        </Card>

        <Card noPadding>
          <div className="p-5 space-y-3">
            <CardHeader className="mb-0">
              <div>
                <CardTitle>Operational Risk Ranking</CardTitle>
                <CardDescription>Live contract maximum demand & health risk</CardDescription>
              </div>
              <Radio className="w-4 h-4 text-nx-action nx-pulse-green" aria-hidden="true" />
            </CardHeader>
            <CardContent className="space-y-2 max-h-72 overflow-y-auto pr-1">
              {risks.map((r) => {
                const tierIntent =
                  r.risk_tier === "Critical"
                    ? "critical"
                    : r.risk_tier === "Elevated"
                    ? "warning"
                    : "success";
                return (
                  <div
                    key={r.building_id}
                    className="flex items-center justify-between gap-2 p-2.5 rounded-sm bg-nx-surface-2 border border-nx-border-sub text-xs"
                  >
                    <div className="min-w-0">
                      <div className="font-semibold text-nx-text truncate">{r.building_name}</div>
                      <div className="font-mono-tech text-2xs text-nx-text-muted tabular-nums">
                        {r.current_apparent_kva} / {r.cmd_limit_kva} kVA
                      </div>
                    </div>
                    <Badge intent={tierIntent} size="sm" dot>
                      {r.risk_score}
                    </Badge>
                  </div>
                );
              })}
            </CardContent>
          </div>
        </Card>
      </div>

      {/* Building Performance Matrix */}
      <Card noPadding>
        <div className="p-5 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <CardTitle className="flex items-center gap-2">
                <Building2 className="w-4 h-4 text-nx-action" />
                Building Energy & EUI Performance Matrix
              </CardTitle>
              <CardDescription>
                Mean load, peak load, energy use intensity (kWh/m²/yr), and average power factor
              </CardDescription>
            </div>
            <div className="inline-flex rounded-sm border border-nx-border overflow-hidden text-xs font-semibold">
              <button
                type="button"
                onClick={() => setBuildingView("table")}
                className={`px-3 py-1 transition-colors ${
                  buildingView === "table"
                    ? "bg-nx-action text-nx-action-fg"
                    : "bg-nx-surface text-nx-text-2 hover:bg-nx-surface-2"
                }`}
              >
                Matrix Table
              </button>
              <button
                type="button"
                onClick={() => setBuildingView("cards")}
                className={`px-3 py-1 transition-colors ${
                  buildingView === "cards"
                    ? "bg-nx-action text-nx-action-fg"
                    : "bg-nx-surface text-nx-text-2 hover:bg-nx-surface-2"
                }`}
              >
                Building Cards
              </button>
            </div>
          </div>

          {buildingView === "table" ? (
            <div className="nx-table-wrap">
              <table className="nx-table">
                <thead>
                  <tr>
                    <th>Building</th>
                    <th>Type</th>
                    <th>Area (m²)</th>
                    <th>Mean (kWh)</th>
                    <th>Peak (kWh)</th>
                    <th>EUI (kWh/m²/yr)</th>
                    <th>Avg PF</th>
                  </tr>
                </thead>
                <tbody>
                  {overview.buildings.map((b: any) => (
                    <tr key={b.building_id}>
                      <td className="font-semibold text-nx-text">{b.building_id.replaceAll("_", " ")}</td>
                      <td className="text-nx-text-2">{b.building_type}</td>
                      <td className="font-mono-tech">{Number(b.area_sqm).toLocaleString()}</td>
                      <td className="font-mono-tech">{b.avg_kwh}</td>
                      <td className="font-mono-tech">{b.peak_kwh}</td>
                      <td className="font-mono-tech font-bold text-nx-action">{b.eui_kwh_m2_yr}</td>
                      <td className="font-mono-tech">{b.avg_pf}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
              {overview.buildings.map((b: any) => {
                const risk = risks.find((r) => r.building_id === b.building_id);
                const status =
                  risk?.risk_tier === "Critical"
                    ? "critical"
                    : risk?.risk_tier === "Elevated"
                    ? "warning"
                    : "normal";
                return (
                  <BuildingCard
                    key={b.building_id}
                    id={b.building_id}
                    name={b.building_id.replaceAll("_", " ")}
                    type={b.building_type}
                    currentKw={Number(b.avg_kwh)}
                    baselineKw={Number(b.peak_kwh)}
                    status={status}
                  />
                );
              })}
            </div>
          )}

          {liveFeed.length > 0 && (
            <p className="text-2xs font-mono-tech text-nx-text-muted pt-1">
              Latest live telemetry event: {liveFeed[0].building_id} · {liveFeed[0].total_power_kwh} kWh (
              {liveFeed[0].data_source})
            </p>
          )}
        </div>
      </Card>
    </div>
  );
}
