"use client";

import React, { useEffect, useState } from "react";
import { FlaskConical, Play } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/Card";
import { Input, Select } from "@/components/ui/Input";
import { ErrorState, PageHeader } from "@/components/shared/EmptyState";

export function SimulationLabView() {
  const [catalog, setCatalog] = useState<any[]>([]);
  const [scenario, setScenario] = useState("extreme_heatwave");
  const [building, setBuilding] = useState("Academic_Block_1");
  const [seed, setSeed] = useState(42);
  const [severity, setSeverity] = useState(1.0);
  const [result, setResult] = useState<any>(null);
  const [experiments, setExperiments] = useState<any[]>([]);
  const [err, setErr] = useState("");
  const [running, setRunning] = useState(false);

  useEffect(() => {
    Promise.all([apiFetch("/simulations/catalog"), apiFetch("/simulations/experiments")])
      .then(([c, e]) => {
        setCatalog(c.scenarios || []);
        setExperiments(e.experiments || []);
      })
      .catch(() => undefined);
  }, []);

  async function runSim(e: React.FormEvent) {
    e.preventDefault();
    setErr("");
    setRunning(true);
    try {
      const res = await apiFetch("/simulations/run", {
        method: "POST",
        body: JSON.stringify({
          scenario_type: scenario,
          building_id: building,
          seed,
          severity_multiplier: severity,
          duration_hours: 24,
        }),
      });
      setResult(res);
      const list = await apiFetch("/simulations/experiments");
      setExperiments(list.experiments || []);
    } catch (ex: any) {
      setErr(ex.message || "Sign in to execute Simulation Laboratory scenarios.");
    } finally {
      setRunning(false);
    }
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title={
          <>
            <FlaskConical className="w-5 h-5 text-nx-action" />
            <span>Energy Intelligence Simulation Laboratory</span>
          </>
        }
        badge={<Badge intent="warning" dot>Isolated Sandbox</Badge>}
        subtitle="Reproducible 14-Scenario Stress Testing (Baseline → Event Injection → Agent Assessment → MILP Comparison)"
      />

      <Card noPadding>
        <form
          onSubmit={runSim}
          className="p-5 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3 items-end"
        >
          <Select
            label="Scenario (14 Event Types)"
            value={scenario}
            onChange={(e) => setScenario(e.target.value)}
          >
            {catalog.map((c) => (
              <option key={c.type} value={c.type}>
                {c.type.replaceAll("_", " ")}
              </option>
            ))}
          </Select>

          <Select
            label="Target Building"
            value={building}
            onChange={(e) => setBuilding(e.target.value)}
          >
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

          <Input
            label="Random Seed"
            type="number"
            value={seed}
            onChange={(e) => setSeed(Number(e.target.value))}
          />

          <div className="flex flex-col gap-1.5 pb-1">
            <div className="flex justify-between text-xs font-semibold text-nx-text-2">
              <span>Severity</span>
              <span className="font-mono-tech text-nx-action">{severity}x</span>
            </div>
            <input
              type="range"
              min={0.4}
              max={2.5}
              step={0.1}
              value={severity}
              onChange={(e) => setSeverity(Number(e.target.value))}
              className="w-full accent-[var(--color-action)]"
            />
          </div>

          <Button
            type="submit"
            variant="primary"
            size="md"
            loading={running}
            leftIcon={<Play className="w-3.5 h-3.5" />}
            fullWidth
          >
            Run Experiment
          </Button>
        </form>
      </Card>

      {err && <ErrorState message={err} />}

      {result && (
        <Card noPadding>
          <div className="p-5 space-y-4 text-xs">
            <CardHeader className="mb-0">
              <div>
                <CardTitle>
                  <span className="font-mono-tech">{result.experiment_id}</span> — {result.description}
                </CardTitle>
                <CardDescription className="text-[var(--color-warning)] font-medium mt-0.5">
                  {result.disclaimer}
                </CardDescription>
              </div>
              <Badge intent={result.optimized_outcome.status === "Optimal" ? "success" : "warning"}>
                {result.optimized_outcome.status}
              </Badge>
            </CardHeader>

            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
              <div className="p-3.5 rounded-sm bg-nx-surface-2 border border-nx-border-sub space-y-1">
                <div className="nx-section-title mb-1.5">1. Baseline</div>
                <div className="font-mono-tech">Total Load: {result.baseline.total_load_kwh} kWh</div>
                <div className="font-mono-tech">Peak Net: {result.baseline.peak_net_kw} kW</div>
              </div>
              <div className="p-3.5 rounded-sm bg-[var(--color-warning-bg)] border border-[var(--color-warning-border)] text-[var(--color-warning-text)] space-y-1">
                <div className="font-bold uppercase tracking-wider text-2xs mb-1.5">
                  2. Unoptimized Stress Outcome
                </div>
                <div className="font-mono-tech">
                  Total Load: {result.unoptimized_consequences.total_load_kwh} kWh
                </div>
                <div className="font-mono-tech">
                  Peak Net: {result.unoptimized_consequences.peak_net_kw} kW
                </div>
                <div className="font-mono-tech">Cost: ₹ {result.unoptimized_consequences.cost_inr}</div>
              </div>
              <div className="p-3.5 rounded-sm bg-nx-sel-bg border border-nx-action/30 text-nx-sel-text space-y-1">
                <div className="font-bold uppercase tracking-wider text-2xs mb-1.5">
                  3. Optimized Response ({result.optimized_outcome.status})
                </div>
                <div>Response: {result.nexus_ai_assessment.recommended_response}</div>
                {result.optimized_outcome.cost_after_inr !== undefined && (
                  <div className="font-mono-tech font-bold">
                    Optimized Cost: ₹ {result.optimized_outcome.cost_after_inr}
                  </div>
                )}
              </div>
            </div>
          </div>
        </Card>
      )}

      <Card noPadding>
        <div className="p-5 space-y-3">
          <CardHeader className="mb-0">
            <CardTitle>Recorded Simulation Experiments</CardTitle>
          </CardHeader>
          <div className="nx-table-wrap">
            <table className="nx-table">
              <thead>
                <tr>
                  <th>ID</th>
                  <th>Scenario</th>
                  <th>Building</th>
                  <th>Seed</th>
                  <th>Opt Status</th>
                </tr>
              </thead>
              <tbody>
                {experiments.map((ex) => (
                  <tr key={ex.experiment_id}>
                    <td className="font-mono-tech">{ex.experiment_id}</td>
                    <td className="font-semibold text-nx-text capitalize">
                      {ex.scenario_type.replaceAll("_", " ")}
                    </td>
                    <td>{ex.building_id}</td>
                    <td className="font-mono-tech">{ex.seed}</td>
                    <td>
                      <Badge intent={ex.optimized?.status === "Optimal" ? "success" : "neutral"} size="sm">
                        {ex.optimized?.status || "Logged"}
                      </Badge>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </Card>
    </div>
  );
}
