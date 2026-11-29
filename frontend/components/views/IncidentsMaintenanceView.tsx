"use client";

import React, { useEffect, useState } from "react";
import { AlertTriangle, Wrench } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/Card";
import { EmptyState, ErrorState, PageHeader } from "@/components/shared/EmptyState";

const NEXT_MAP: Record<string, string[]> = {
  Detected: ["Investigating", "Diagnosed", "Closed"],
  Investigating: ["Diagnosed", "Awaiting Approval", "Resolved"],
  Diagnosed: ["Awaiting Approval", "Scheduled", "In Progress"],
  "Awaiting Approval": ["Scheduled", "Investigating", "Closed"],
  Scheduled: ["In Progress", "Investigating"],
  "In Progress": ["Resolved", "Investigating"],
  Resolved: ["Verified", "Investigating"],
  Verified: ["Closed", "Investigating"],
  Closed: ["Investigating"],
};

function severityIntent(sev: string): "critical" | "warning" | "info" | "neutral" {
  const s = (sev || "").toLowerCase();
  if (s === "critical" || s === "high") return "critical";
  if (s === "medium" || s === "elevated") return "warning";
  return "info";
}

function stateIntent(st: string): "critical" | "warning" | "success" | "maintenance" | "info" {
  if (st === "Detected") return "critical";
  if (st === "Investigating" || st === "Diagnosed" || st === "Awaiting Approval") return "warning";
  if (st === "Scheduled" || st === "In Progress") return "maintenance";
  if (st === "Resolved" || st === "Verified" || st === "Closed") return "success";
  return "info";
}

export function IncidentsMaintenanceView({ mode = "incidents" }: { mode?: "incidents" | "maintenance" }) {
  const [incidents, setIncidents] = useState<any[]>([]);
  const [tickets, setTickets] = useState<any[]>([]);
  const [health, setHealth] = useState<any[]>([]);
  const [err, setErr] = useState("");

  async function refresh() {
    const [inc, tk, hr] = await Promise.all([
      apiFetch("/incidents?limit=30"),
      apiFetch("/maintenance/tickets"),
      apiFetch("/ml/health-and-risk"),
    ]);
    setIncidents(inc.incidents || []);
    setTickets(tk.tickets || []);
    setHealth(hr.equipment_health || []);
  }

  useEffect(() => {
    refresh().catch(() => undefined);
  }, []);

  async function transition(id: string, target: string) {
    setErr("");
    try {
      await apiFetch(`/incidents/${id}/transition`, {
        method: "POST",
        body: JSON.stringify({ target_state: target, notes: `Updated to ${target} via operations desk` }),
      });
      await refresh();
    } catch (e: any) {
      setErr(e.message || "Sign in as Engineer or Operator to transition incidents.");
    }
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title={
          <>
            {mode === "maintenance" ? (
              <Wrench className="w-5 h-5 text-nx-action" />
            ) : (
              <AlertTriangle className="w-5 h-5 text-[var(--color-warning)]" />
            )}
            <span>
              {mode === "maintenance"
                ? "Predictive Maintenance & Asset Health"
                : "9-State Incident Lifecycle Management"}
            </span>
          </>
        }
        badge={
          <Badge intent="info">
            {mode === "maintenance" ? `${tickets.length} Work Orders` : `${incidents.length} Incidents`}
          </Badge>
        }
        subtitle="Detected → Investigating → Diagnosed → Awaiting Approval → Scheduled → In Progress → Resolved → Verified → Closed (with Reopen)"
      />

      {err && <ErrorState message={err} />}

      {mode === "incidents" ? (
        incidents.length === 0 ? (
          <EmptyState description="No active or historical incidents loaded from the incident ledger." />
        ) : (
          <div className="space-y-3">
            {incidents.map((inc) => (
              <Card
                key={inc.incident_id}
                noPadding
                className={
                  severityIntent(inc.severity) === "critical"
                    ? "border-l-2 border-l-[var(--color-critical)]"
                    : "border-l-2 border-l-[var(--color-warning)]"
                }
              >
                <div className="p-4 flex flex-wrap justify-between items-start gap-4">
                  <div className="space-y-1.5 max-w-2xl">
                    <div className="flex flex-wrap items-center gap-2 text-xs">
                      <span className="font-mono-tech font-bold text-nx-text">{inc.incident_id}</span>
                      <Badge intent={stateIntent(inc.state)} size="sm" dot>
                        {inc.state}
                      </Badge>
                      <Badge intent={severityIntent(inc.severity)} size="sm">
                        {inc.severity}
                      </Badge>
                      {inc.reopen_count > 0 && (
                        <Badge intent="critical" size="sm">
                          Reopened {inc.reopen_count}x
                        </Badge>
                      )}
                    </div>
                    <div className="text-sm font-semibold text-nx-text">{inc.title}</div>
                    <div className="text-xs font-mono-tech text-nx-text-muted">
                      Loss: {inc.estimated_energy_loss_kwh} kWh · ₹{inc.financial_impact_inr} · Source:{" "}
                      {inc.source_dataset}
                    </div>
                  </div>
                  <div className="flex flex-wrap items-center gap-1.5">
                    {(NEXT_MAP[inc.state] || []).map((nxt) => (
                      <Button
                        key={nxt}
                        variant="outline"
                        size="sm"
                        onClick={() => transition(inc.incident_id, nxt)}
                      >
                        → {nxt}
                      </Button>
                    ))}
                  </div>
                </div>
              </Card>
            ))}
          </div>
        )
      ) : (
        <div className="space-y-5">
          <div className="p-3.5 rounded-sm bg-[var(--color-warning-bg)] border border-[var(--color-warning-border)] text-xs text-[var(--color-warning-text)]">
            <strong>Honest RUL Guardrail:</strong>{" "}
            {health[0]?.rul_note ||
              "Degradation slopes and maintenance priority scores are computed from telemetry without fabricating ungrounded Remaining Useful Life."}
          </div>

          <Card noPadding>
            <div className="p-5 space-y-3">
              <CardHeader className="mb-0">
                <div>
                  <CardTitle>Equipment Health & Degradation Trends (NEXUS Health)</CardTitle>
                  <CardDescription>Rolling slope analysis across chillers, AHUs, transformers, and inverters</CardDescription>
                </div>
              </CardHeader>
              <div className="nx-table-wrap">
                <table className="nx-table">
                  <thead>
                    <tr>
                      <th>Equipment</th>
                      <th>Category</th>
                      <th>Health</th>
                      <th>Slope (kW/day)</th>
                      <th>Priority</th>
                      <th>Status</th>
                    </tr>
                  </thead>
                  <tbody>
                    {health.slice(0, 16).map((eq) => (
                      <tr key={eq.equipment_id}>
                        <td className="font-semibold text-nx-text">{eq.name}</td>
                        <td className="text-nx-text-2">{eq.category}</td>
                        <td className="font-mono-tech font-bold">{eq.health_score}</td>
                        <td className="font-mono-tech">{eq.degradation_slope_kw_per_day}</td>
                        <td className="font-mono-tech font-bold text-nx-action">
                          {eq.maintenance_priority_score}
                        </td>
                        <td>
                          <Badge
                            intent={
                              eq.status === "Healthy" || eq.status === "Normal"
                                ? "success"
                                : eq.status === "Critical"
                                ? "critical"
                                : "warning"
                            }
                            size="sm"
                            dot
                          >
                            {eq.status}
                          </Badge>
                        </td>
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
                <CardTitle>Maintenance Work Orders ({tickets.length})</CardTitle>
              </CardHeader>
              <div className="nx-table-wrap">
                <table className="nx-table">
                  <thead>
                    <tr>
                      <th>Ticket</th>
                      <th>Building</th>
                      <th>Priority</th>
                      <th>Status</th>
                      <th>Title</th>
                    </tr>
                  </thead>
                  <tbody>
                    {tickets.map((t) => (
                      <tr key={t.ticket_id}>
                        <td className="font-mono-tech">{t.ticket_id}</td>
                        <td>{t.building_id}</td>
                        <td>
                          <Badge intent={severityIntent(t.priority)} size="sm">
                            {t.priority}
                          </Badge>
                        </td>
                        <td>
                          <Badge intent="maintenance" size="sm">
                            {t.status}
                          </Badge>
                        </td>
                        <td className="font-medium text-nx-text">{t.title}</td>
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
