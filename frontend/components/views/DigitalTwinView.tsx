"use client";

import React, { useEffect, useState } from "react";
import dynamic from "next/dynamic";
import { Box } from "lucide-react";
import { apiFetch } from "@/lib/api";
import type { TwinBuilding } from "@/components/CampusTwin3D";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/Card";
import { SkeletonCard } from "@/components/ui/Skeleton";
import { PageHeader } from "@/components/shared/EmptyState";

const CampusTwin3D = dynamic(
  () => import("@/components/CampusTwin3D").then((m) => m.CampusTwin3D),
  {
    ssr: false,
    loading: () => (
      <div className="h-[500px] nx-surface flex items-center justify-center text-sm text-nx-text-muted">
        Initializing 3D WebGL scene...
      </div>
    ),
  }
);

export function DigitalTwinView() {
  const [mode, setMode] = useState<"live" | "replay">("live");
  const [offset, setOffset] = useState(0);
  const [snapshot, setSnapshot] = useState<any>(null);
  const [selected, setSelected] = useState<TwinBuilding | null>(null);

  useEffect(() => {
    apiFetch(`/digital-twin/snapshot?mode=${mode}&playback_offset_hours=${offset}`)
      .then((res) => {
        setSnapshot(res);
        setSelected((prev) => {
          const id = prev?.building_id || res.buildings?.[0]?.building_id;
          return (
            res.buildings?.find((b: TwinBuilding) => b.building_id === id) ||
            res.buildings?.[0] ||
            null
          );
        });
      })
      .catch(() => undefined);
  }, [mode, offset]);

  if (!snapshot) {
    return (
      <div className="space-y-4">
        <div className="text-sm text-nx-text-muted">Loading 3D Campus Digital Twin...</div>
        <SkeletonCard rows={8} />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title={
          <>
            <Box className="w-5 h-5 text-nx-action" />
            <span>3D Campus Digital Twin</span>
          </>
        }
        badge={
          <Badge intent={mode === "live" ? "success" : "info"} dot>
            {mode === "live" ? "Live Telemetry" : `Replay -${offset}h`}
          </Badge>
        }
        subtitle={snapshot.geometry_disclaimer}
        actions={
          <div className="flex flex-wrap items-center gap-3">
            <div className="inline-flex rounded-sm border border-nx-border overflow-hidden">
              <Button
                variant={mode === "live" ? "primary" : "ghost"}
                size="sm"
                className="rounded-none"
                onClick={() => setMode("live")}
              >
                Live Stream
              </Button>
              <Button
                variant={mode === "replay" ? "primary" : "ghost"}
                size="sm"
                className="rounded-none"
                onClick={() => setMode("replay")}
              >
                Time-Travel Replay
              </Button>
            </div>
            {mode === "replay" && (
              <label className="text-xs font-mono-tech font-semibold text-nx-text flex items-center gap-2 bg-nx-surface px-3 py-1.5 rounded-sm border border-nx-border">
                <span>-{offset}h</span>
                <input
                  type="range"
                  min={0}
                  max={167}
                  value={offset}
                  onChange={(e) => setOffset(Number(e.target.value))}
                  className="accent-[var(--color-action)]"
                />
              </label>
            )}
          </div>
        }
      />

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
        <div className="lg:col-span-2">
          <CampusTwin3D
            buildings={snapshot.buildings}
            selectedId={selected?.building_id || null}
            onSelect={(b) => setSelected(b)}
          />
        </div>

        {selected && (
          <Card noPadding>
            <div className="p-5 space-y-4">
              <div className="flex items-start justify-between gap-2">
                <div>
                  <span className="text-2xs font-bold uppercase tracking-wider text-nx-action">
                    {selected.building_type} · {selected.zone_label}
                  </span>
                  <h2 className="font-display text-lg font-bold text-nx-text mt-0.5">
                    {selected.name}
                  </h2>
                  <p className="text-2xs font-mono-tech text-nx-text-muted">
                    Origin: {selected.metrics.data_origin}
                  </p>
                </div>
                <Badge
                  intent={
                    selected.metrics.operational_status === "Critical"
                      ? "critical"
                      : selected.metrics.operational_status === "Watch"
                      ? "warning"
                      : "success"
                  }
                  size="sm"
                  dot
                >
                  {selected.metrics.operational_status}
                </Badge>
              </div>

              <div className="grid grid-cols-2 gap-2.5 text-xs">
                <div className="p-2.5 rounded-sm bg-nx-surface-2 border border-nx-border-sub">
                  <div className="text-nx-text-muted text-2xs">Current Demand</div>
                  <div className="text-base font-bold font-mono-tech text-nx-text">
                    {selected.metrics.current_kw} kW
                  </div>
                </div>
                <div className="p-2.5 rounded-sm bg-nx-surface-2 border border-nx-border-sub">
                  <div className="text-nx-text-muted text-2xs">RC Physics Pred</div>
                  <div className="text-base font-bold font-mono-tech text-nx-text">
                    {selected.metrics.predicted_kw} kW
                  </div>
                </div>
                <div className="p-2.5 rounded-sm bg-nx-surface-2 border border-nx-border-sub">
                  <div className="text-nx-text-muted text-2xs">Solar PV</div>
                  <div className="text-base font-bold font-mono-tech text-[var(--chart-solar)]">
                    {selected.metrics.solar_kw} kW
                  </div>
                </div>
                <div className="p-2.5 rounded-sm bg-nx-surface-2 border border-nx-border-sub">
                  <div className="text-nx-text-muted text-2xs">Efficiency Score</div>
                  <div className="text-base font-bold font-mono-tech text-nx-action">
                    {selected.metrics.efficiency_score}/100
                  </div>
                </div>
                <div className="p-2.5 rounded-sm bg-nx-surface-2 border border-nx-border-sub">
                  <div className="text-nx-text-muted text-2xs">Carbon Rate</div>
                  <div className="text-base font-bold font-mono-tech text-nx-text">
                    {selected.metrics.carbon_kg_hr} kg/h
                  </div>
                </div>
                <div className="p-2.5 rounded-sm bg-nx-surface-2 border border-nx-border-sub">
                  <div className="text-nx-text-muted text-2xs">Active Incidents</div>
                  <div className="text-base font-bold font-mono-tech text-[var(--color-critical)]">
                    {selected.metrics.active_incidents}
                  </div>
                </div>
              </div>

              <div>
                <CardHeader className="mb-2">
                  <CardTitle className="text-xs uppercase tracking-wider text-nx-text-muted">
                    Equipment Dependency Tree
                  </CardTitle>
                  <CardDescription>{selected.equipment_dependencies.length} nodes</CardDescription>
                </CardHeader>
                <div className="space-y-1.5 max-h-44 overflow-y-auto text-xs pr-1">
                  {selected.equipment_dependencies.map((eq) => (
                    <div
                      key={eq.equipment_id}
                      className="flex justify-between items-center p-2 rounded-sm bg-nx-surface-2 border border-nx-border-sub"
                    >
                      <span className="truncate text-nx-text">{eq.name}</span>
                      <span className="font-mono-tech font-bold text-nx-action shrink-0 ml-2">
                        {eq.health_score}%
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          </Card>
        )}
      </div>
    </div>
  );
}
