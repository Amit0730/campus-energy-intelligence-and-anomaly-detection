"use client";

import React, { useEffect, useState } from "react";
import { AlertTriangle, ShieldAlert } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { Badge } from "@/components/ui/Badge";
import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/Card";
import { Select } from "@/components/ui/Input";
import { PageHeader } from "@/components/shared/EmptyState";
import { MetricCard } from "@/components/shared/MetricCard";

export function AnomaliesView() {
  const [building, setBuilding] = useState("Academic_Block_1");
  const [liveCheck, setLiveCheck] = useState<any>(null);
  const [benchmarks, setBenchmarks] = useState<any>(null);

  useEffect(() => {
    apiFetch("/ml/benchmarks").then(setBenchmarks).catch(() => undefined);
  }, []);

  useEffect(() => {
    apiFetch(`/ml/anomalies/detect/${building}`).then(setLiveCheck).catch(() => undefined);
  }, [building]);

  const sent = benchmarks?.sentinel_evaluation;

  return (
    <div className="space-y-6">
      <PageHeader
        title={
          <>
            <ShieldAlert className="w-5 h-5 text-nx-action" />
            <span>NEXUS Sentinel Anomaly Intelligence</span>
          </>
        }
        badge={<Badge intent="success" dot>Multi-Detector Ensemble</Badge>}
        subtitle="Per-building MAD Residuals + Sub-meter Structural Baselines + Isolation Forest + PyTorch Autoencoder + CUSUM"
        actions={
          <div className="w-full sm:w-56">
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
        }
      />

      {sent && (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          <MetricCard
            label="Precision"
            value={`${(sent.point_level.Precision * 100).toFixed(2)}%`}
            intent="positive"
          />
          <MetricCard
            label="Recall (Point / Incident)"
            value={`${(sent.point_level.Recall * 100).toFixed(1)}% / ${(sent.incident_level.incident_recall * 100).toFixed(1)}%`}
            intent="positive"
          />
          <MetricCard label="F1 Score" value={sent.point_level.F1} intent="positive" />
          <MetricCard
            label="False Positives / Misses"
            value={`${sent.point_level.FP} / ${sent.point_level.FN}`}
          />
        </div>
      )}

      {sent?.per_fault_class && (
        <Card noPadding>
          <div className="p-5 space-y-3">
            <CardHeader className="mb-0">
              <div>
                <CardTitle>Recall by Fault Archetype (Solving Lighting Relay & Baseload Creep Weakness)</CardTitle>
                <CardDescription>Audited per-class detection coverage across synthetic fault injections</CardDescription>
              </div>
            </CardHeader>
            <div className="nx-table-wrap">
              <table className="nx-table">
                <thead>
                  <tr>
                    <th>Fault Archetype</th>
                    <th>Test Events</th>
                    <th>Caught</th>
                    <th>Recall %</th>
                  </tr>
                </thead>
                <tbody>
                  {sent.per_fault_class.map((c: any) => (
                    <tr key={c.fault_type}>
                      <td className="font-semibold text-nx-text">{c.fault_type}</td>
                      <td className="font-mono-tech">{c.total}</td>
                      <td className="font-mono-tech">{c.caught}</td>
                      <td className="font-mono-tech font-bold text-nx-action">{c.recall_pct}%</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </Card>
      )}

      {liveCheck && (
        <Card noPadding>
          <div className="p-5 space-y-4">
            <CardHeader className="mb-0">
              <div>
                <CardTitle>Latest Sentinel & Diagnostic Inspection ({building.replaceAll("_", " ")})</CardTitle>
                <CardDescription>Association-only attribution paired with diagnostic fault ranking</CardDescription>
              </div>
              <Badge intent={liveCheck.status === "Anomalous" ? "critical" : "success"} dot>
                {liveCheck.status} · Score {liveCheck.score}
              </Badge>
            </CardHeader>

            <div className="flex items-start gap-2 text-xs text-[var(--color-warning-text)] bg-[var(--color-warning-bg)] border border-[var(--color-warning-border)] p-3 rounded-sm">
              <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" />
              <span>
                {liveCheck.diagnosis?.causal_warning} · {liveCheck.diagnosis?.synthetic_label_disclosure}
              </span>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-xs">
              <div className="space-y-1.5">
                <div className="nx-section-title mb-2">Ranked Diagnostic Hypotheses</div>
                {liveCheck.diagnosis?.ranked_diagnoses?.map((d: any) => (
                  <div
                    key={d.fault_class}
                    className="flex justify-between items-center p-2.5 rounded-sm bg-nx-surface-2 border border-nx-border-sub"
                  >
                    <span className="font-medium text-nx-text">{d.fault_class}</span>
                    <span className="font-mono-tech font-bold text-nx-action">
                      {(d.probability * 100).toFixed(1)}%
                    </span>
                  </div>
                ))}
              </div>
              <div className="space-y-1.5">
                <div className="nx-section-title mb-2">SHAP Feature Attributions (Association Only)</div>
                {liveCheck.diagnosis?.shap_attributions?.map((s: any) => (
                  <div
                    key={s.feature}
                    className="flex justify-between items-center p-2.5 rounded-sm bg-nx-surface-2 border border-nx-border-sub"
                  >
                    <span className="font-mono-tech text-nx-text-2">{s.feature}</span>
                    <span className="font-mono-tech font-bold text-nx-text">{s.shap_contribution}</span>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </Card>
      )}
    </div>
  );
}
