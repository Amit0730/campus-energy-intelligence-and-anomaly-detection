"use client";

import React, { useEffect, useState } from "react";
import { Bar, BarChart, CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { BatteryCharging } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/Card";
import { Input, Select } from "@/components/ui/Input";
import { ErrorState, PageHeader } from "@/components/shared/EmptyState";
import { MetricCard } from "@/components/shared/MetricCard";
import {
  CHART_AXIS_PROPS,
  CHART_COLORS,
  CHART_GRID_PROPS,
  ChartLegend,
  NxChartTooltip,
} from "@/components/charts/ChartTheme";

export function MicrogridOptView({ title = "Smart Microgrid & MILP Energy Optimization" }: { title?: string }) {
  const [objective, setObjective] = useState("multi_objective");
  const [batteryCap, setBatteryCap] = useState(500);
  const [gridLimit, setGridLimit] = useState(1400);
  const [evDemand, setEvDemand] = useState(180);
  const [solarScale, setSolarScale] = useState(1.0);
  const [result, setResult] = useState<any>(null);
  const [history, setHistory] = useState<any[]>([]);
  const [err, setErr] = useState("");
  const [solving, setSolving] = useState(false);

  useEffect(() => {
    apiFetch("/optimization/schedules").then((r) => setHistory(r.schedules || [])).catch(() => undefined);
  }, []);

  async function runOptimize(e: React.FormEvent) {
    e.preventDefault();
    setErr("");
    setSolving(true);
    try {
      const res = await apiFetch("/optimization/microgrid", {
        method: "POST",
        body: JSON.stringify({
          horizon_hours: 24,
          objective,
          battery_capacity_kwh: batteryCap,
          grid_import_limit_kw: gridLimit,
          ev_demand_kwh: evDemand,
          solar_scale: solarScale,
        }),
      });
      setResult(res);
      const list = await apiFetch("/optimization/schedules");
      setHistory(list.schedules || []);
    } catch (e: any) {
      setErr(e.message || "Sign in as Operator or Researcher to run MILP optimization.");
    } finally {
      setSolving(false);
    }
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title={
          <>
            <BatteryCharging className="w-5 h-5 text-nx-action" />
            <span>{title}</span>
          </>
        }
        badge={<Badge intent="info">OR-Tools CBC MILP</Badge>}
        subtitle="Deterministic OR-Tools CBC Mixed-Integer Linear Programming · Solar PV + BESS + EV + Flexible Loads + Independent Constraint Verification"
      />

      <Card noPadding>
        <form
          onSubmit={runOptimize}
          className="p-5 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-6 gap-3 items-end"
        >
          <Select label="Objective" value={objective} onChange={(e) => setObjective(e.target.value)}>
            <option value="multi_objective">Multi-Objective</option>
            <option value="cost">Minimize Cost</option>
            <option value="peak">Minimize Peak kW</option>
            <option value="carbon">Minimize Carbon</option>
          </Select>

          <Input
            label="BESS Capacity (kWh)"
            type="number"
            value={batteryCap}
            onChange={(e) => setBatteryCap(Number(e.target.value))}
          />

          <Input
            label="Grid Import Cap (kW)"
            type="number"
            value={gridLimit}
            onChange={(e) => setGridLimit(Number(e.target.value))}
          />

          <Input
            label="EV Demand (kWh)"
            type="number"
            value={evDemand}
            onChange={(e) => setEvDemand(Number(e.target.value))}
          />

          <Input
            label="Solar Scale (x)"
            type="number"
            step="0.25"
            value={solarScale}
            onChange={(e) => setSolarScale(Number(e.target.value))}
          />

          <Button type="submit" variant="primary" size="md" loading={solving} fullWidth>
            Solve & Verify MILP
          </Button>
        </form>
      </Card>

      {err && <ErrorState message={err} />}

      {result && (
        <div className="space-y-5">
          {result.status === "Infeasible" ? (
            <ErrorState title="Infeasible Scenario" message={result.reason} />
          ) : (
            <>
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
                <MetricCard
                  compact
                  label="Solver & Verification"
                  value={`${result.status} · ${result.verified ? "Verified" : "Unverified"}`}
                  intent={result.verified ? "positive" : "warning"}
                  description={result.savings_label}
                />
                <MetricCard
                  compact
                  label="Simulated Cost Savings"
                  value={`₹ ${result.cost_savings_inr}`}
                  intent="positive"
                  trend="up"
                  trendInverse
                  trendValue={`${result.cost_savings_pct}%`}
                />
                <MetricCard
                  compact
                  label="Peak Reduction"
                  value={`${result.peak_before_kw} → ${result.peak_after_kw}`}
                  unit="kW"
                />
                <MetricCard
                  compact
                  label="Simulated Carbon Delta"
                  value={result.carbon_reduction_kg}
                  unit="kg CO₂"
                  intent="positive"
                />
              </div>

              <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
                <Card noPadding>
                  <div className="p-5 space-y-4">
                    <CardHeader className="mb-0">
                      <div>
                        <CardTitle>Baseline vs. Optimized Grid Import (kW)</CardTitle>
                        <CardDescription>24-hour dispatch profile under demand cap constraints</CardDescription>
                      </div>
                      <ChartLegend
                        items={[
                          { label: "Baseline", color: CHART_COLORS.baseline },
                          { label: "MILP Optimized", color: CHART_COLORS.actual },
                        ]}
                      />
                    </CardHeader>
                    <div className="h-64">
                      <ResponsiveContainer width="100%" height="100%">
                        <LineChart data={result.schedule}>
                          <CartesianGrid {...CHART_GRID_PROPS} />
                          <XAxis dataKey="hour" {...CHART_AXIS_PROPS} />
                          <YAxis {...CHART_AXIS_PROPS} />
                          <Tooltip content={<NxChartTooltip unit="kW" />} />
                          <Line
                            type="monotone"
                            dataKey="baseline_net_kw"
                            name="Unoptimized Grid (kW)"
                            stroke={CHART_COLORS.baseline}
                            strokeWidth={1.75}
                            dot={false}
                          />
                          <Line
                            type="monotone"
                            dataKey="optimized_grid_kw"
                            name="MILP Optimized Grid (kW)"
                            stroke={CHART_COLORS.actual}
                            strokeWidth={2.5}
                            dot={false}
                          />
                        </LineChart>
                      </ResponsiveContainer>
                    </div>
                  </div>
                </Card>

                <Card noPadding>
                  <div className="p-5 space-y-4">
                    <CardHeader className="mb-0">
                      <div>
                        <CardTitle>BESS State of Charge (%) & EV Dispatch (kW)</CardTitle>
                        <CardDescription>Coordinated battery cycling & managed EV charging</CardDescription>
                      </div>
                      <ChartLegend
                        items={[
                          { label: "Battery SoC %", color: CHART_COLORS.battery },
                          { label: "EV Charge kW", color: CHART_COLORS.grid },
                        ]}
                      />
                    </CardHeader>
                    <div className="h-64">
                      <ResponsiveContainer width="100%" height="100%">
                        <BarChart data={result.schedule}>
                          <CartesianGrid {...CHART_GRID_PROPS} />
                          <XAxis dataKey="hour" {...CHART_AXIS_PROPS} />
                          <YAxis {...CHART_AXIS_PROPS} />
                          <Tooltip content={<NxChartTooltip />} />
                          <Bar dataKey="battery_soc_pct" name="Battery SoC (%)" fill={CHART_COLORS.battery} radius={[3, 3, 0, 0]} />
                          <Bar dataKey="ev_charge_kw" name="EV Charge (kW)" fill={CHART_COLORS.grid} radius={[3, 3, 0, 0]} />
                        </BarChart>
                      </ResponsiveContainer>
                    </div>
                  </div>
                </Card>
              </div>
            </>
          )}
        </div>
      )}

      {history.length > 0 && (
        <Card noPadding>
          <div className="p-5 space-y-3">
            <CardHeader className="mb-0">
              <CardTitle>Persisted Optimization Runs</CardTitle>
            </CardHeader>
            <div className="nx-table-wrap">
              <table className="nx-table">
                <thead>
                  <tr>
                    <th>Schedule ID</th>
                    <th>Objective</th>
                    <th>Status</th>
                    <th>Cost Before → After (₹)</th>
                    <th>Peak Before → After (kW)</th>
                  </tr>
                </thead>
                <tbody>
                  {history.map((h) => (
                    <tr key={h.schedule_id}>
                      <td className="font-mono-tech">{h.schedule_id}</td>
                      <td className="capitalize">{h.objective}</td>
                      <td>
                        <Badge intent={h.status === "Optimal" ? "success" : "warning"} size="sm">
                          {h.status}
                        </Badge>
                      </td>
                      <td className="font-mono-tech">
                        {h.cost_before_inr} → {h.cost_after_inr}
                      </td>
                      <td className="font-mono-tech">
                        {h.peak_before_kw} → {h.peak_after_kw}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </Card>
      )}
    </div>
  );
}
