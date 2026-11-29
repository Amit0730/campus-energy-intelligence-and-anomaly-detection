"use client";

import React, { useEffect, useState } from "react";
import { Area, ComposedChart, CartesianGrid, Line, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { apiFetch } from "@/lib/api";
import { Badge } from "@/components/ui/Badge";
import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/Card";
import { Select } from "@/components/ui/Input";
import { PageHeader } from "@/components/shared/EmptyState";
import { MetricCard } from "@/components/shared/MetricCard";
import {
  CHART_AXIS_PROPS,
  CHART_COLORS,
  CHART_GRID_PROPS,
  ChartLegend,
  NxChartTooltip,
} from "@/components/charts/ChartTheme";

export function ForecastingView() {
  const [building, setBuilding] = useState("Academic_Block_1");
  const [horizon, setHorizon] = useState<1 | 6 | 24 | 168>(24);
  const [forecast, setForecast] = useState<any>(null);
  const [benchmarks, setBenchmarks] = useState<any>(null);

  useEffect(() => {
    apiFetch("/ml/benchmarks").then(setBenchmarks).catch(() => undefined);
  }, []);

  useEffect(() => {
    apiFetch("/ml/forecast", {
      method: "POST",
      body: JSON.stringify({ building_id: building, horizon_hours: horizon, protocol: "midnight_day_ahead" }),
    })
      .then(setForecast)
      .catch(() => undefined);
  }, [building, horizon]);

  return (
    <div className="space-y-6">
      <PageHeader
        title="NEXUS Energy Forecasting"
        badge={<Badge intent="info" dot>Midnight-Origin Protocol</Badge>}
        subtitle="Strict Midnight-Origin Day-Ahead Protocol (Zero Future Lag Leakage) + Conformalized Quantile Regression (80% CQR)"
        actions={
          <div className="flex flex-wrap items-center gap-2 w-full sm:w-auto">
            <div className="w-full sm:w-52">
              <Select aria-label="Target building" value={building} onChange={(e) => setBuilding(e.target.value)}>
                {[
                  "Academic_Block_1",
                  "Central_Library",
                  "Hostel_Girls_Block",
                  "Hostel_Boys_Block",
                  "Dining_Hall_Mess",
                  "Research_Data_Center",
                  "Sports_Complex",
                  "Admin_Auditorium",
                ].map((b) => (
                  <option key={b} value={b}>
                    {b.replaceAll("_", " ")}
                  </option>
                ))}
              </Select>
            </div>
            <div className="w-full sm:w-40">
              <Select
                aria-label="Forecast horizon"
                value={horizon}
                onChange={(e) => setHorizon(Number(e.target.value) as 1 | 6 | 24 | 168)}
              >
                <option value={1}>1 Hour</option>
                <option value={6}>6 Hours</option>
                <option value={24}>24 Hours</option>
                <option value={168}>7 Days (168h)</option>
              </Select>
            </div>
          </div>
        }
      />

      {forecast && (
        <>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            <MetricCard compact label="Winner Model" value={forecast.model} />
            <MetricCard compact label="Expected Total" value={forecast.total_kwh} unit="kWh" intent="positive" />
            <MetricCard compact label="Peak Load" value={forecast.peak_kw} unit="kW" />
            <MetricCard
              compact
              label="CQR Half-Width (80%)"
              value={`±${forecast.mean_interval_half_width_kwh}`}
              unit="kWh"
            />
          </div>

          <Card noPadding>
            <div className="p-5 space-y-4">
              <CardHeader className="mb-0">
                <div>
                  <CardTitle>Forecast Curve & Conformal Prediction Interval</CardTitle>
                  <CardDescription>
                    {building.replaceAll("_", " ")} · {horizon}h ahead under zero-leakage day-ahead origin
                  </CardDescription>
                </div>
                <ChartLegend
                  items={[
                    { label: "Expected (kWh)", color: CHART_COLORS.forecast },
                    { label: "CQR 80% Band", color: CHART_COLORS.actual },
                  ]}
                />
              </CardHeader>
              <div className="h-72">
                <ResponsiveContainer width="100%" height="100%">
                  <ComposedChart
                    data={(forecast.hourly || []).map((h: any) => ({
                      ...h,
                      cqr_band: [h.lower_80_kwh, h.upper_80_kwh],
                    }))}
                  >
                    <CartesianGrid {...CHART_GRID_PROPS} />
                    <XAxis
                      dataKey="timestamp"
                      tickFormatter={(v) => String(v).slice(11, 16)}
                      {...CHART_AXIS_PROPS}
                    />
                    <YAxis {...CHART_AXIS_PROPS} />
                    <Tooltip content={<NxChartTooltip unit="kWh" />} />
                    <Area
                      type="monotone"
                      dataKey="cqr_band"
                      name="CQR 80% Interval"
                      stroke="var(--green-400)"
                      strokeWidth={1}
                      fill={CHART_COLORS.actual}
                      fillOpacity={0.16}
                    />
                    <Line
                      type="monotone"
                      dataKey="expected_kwh"
                      name="Expected (kWh)"
                      stroke={CHART_COLORS.forecast}
                      strokeWidth={2.5}
                      dot={false}
                    />
                  </ComposedChart>
                </ResponsiveContainer>
              </div>
            </div>
          </Card>
        </>
      )}

      {benchmarks && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
          <Card noPadding>
            <div className="p-5 space-y-3">
              <CardHeader className="mb-0">
                <CardTitle>NEXUS v2 Day-Ahead Benchmark (Synthetic 8 Buildings)</CardTitle>
              </CardHeader>
              <div className="nx-table-wrap">
                <table className="nx-table">
                  <thead>
                    <tr>
                      <th>Model</th>
                      <th>Val MAE</th>
                      <th>Test MAE</th>
                      <th>Test RMSE</th>
                      <th>Test R²</th>
                    </tr>
                  </thead>
                  <tbody>
                    {benchmarks.forecast_leaderboard.map((r: any) => (
                      <tr key={r.Model}>
                        <td className="font-semibold text-nx-text">{r.Model}</td>
                        <td className="font-mono-tech">{r["Val MAE"]}</td>
                        <td className="font-mono-tech font-bold text-nx-action">{r["Test MAE"]}</td>
                        <td className="font-mono-tech">{r["Test RMSE"]}</td>
                        <td className="font-mono-tech">{r["Test R2"]}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          </Card>

          <Card noPadding>
            <div className="p-5 space-y-3">
              <CardHeader className="mb-0">
                <div>
                  <CardTitle>Honest BDG2 Fox Campus Scale-Aware Benchmark</CardTitle>
                  <CardDescription>{benchmarks.bdg2_honest_day_ahead?.audit_note}</CardDescription>
                </div>
              </CardHeader>
              <div className="nx-table-wrap">
                <table className="nx-table">
                  <thead>
                    <tr>
                      <th>Model</th>
                      <th>Macro Building R²</th>
                      <th>Pooled R² (Scale-Inflated)</th>
                      <th>Macro MAE</th>
                    </tr>
                  </thead>
                  <tbody>
                    {(benchmarks.bdg2_honest_day_ahead?.results || []).map((r: any) => (
                      <tr key={r.Model}>
                        <td className="font-semibold text-nx-text">{r.Model}</td>
                        <td className="font-mono-tech font-bold text-nx-action">{r.Macro_Per_Building_R2}</td>
                        <td className="font-mono-tech text-nx-text-muted">{r.Pooled_R2_Scale_Inflated}</td>
                        <td className="font-mono-tech">{r.Macro_Per_Building_MAE}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          </Card>
        </div>
      )}
    </div>
  );
}
