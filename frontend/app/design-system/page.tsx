"use client";

import React from "react";
import { Cpu, Database, Server, Sun, Zap } from "lucide-react";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/Card";
import { Input, Select } from "@/components/ui/Input";
import { SkeletonCard, SkeletonKPI } from "@/components/ui/Skeleton";
import { AIRecommendationCard } from "@/components/shared/AIRecommendationCard";
import { BuildingCard } from "@/components/shared/BuildingCard";
import { PageHeader } from "@/components/shared/EmptyState";
import { IncidentCard } from "@/components/shared/IncidentCard";
import { MetricCard } from "@/components/shared/MetricCard";
import { StatusCard } from "@/components/shared/StatusCard";

const PALETTE = [
  { name: "Green 50", hex: "#F0FDF4", token: "--green-50" },
  { name: "Green 100", hex: "#DCFCE7", token: "--green-100" },
  { name: "Green 300", hex: "#86EFAC", token: "--green-300" },
  { name: "Green 500", hex: "#22C55E", token: "--green-500" },
  { name: "Green 700 (Primary)", hex: "#15803D", token: "--green-700" },
  { name: "Green 900", hex: "#14532D", token: "--green-900" },
  { name: "Canvas Bg", hex: "#F3F7F4 / #0C1410", token: "--color-bg" },
  { name: "Primary Surface", hex: "#FFFFFF / #131F18", token: "--color-surface" },
];

export default function DesignSystemPreviewPage() {
  return (
    <div className="space-y-8">
      <PageHeader
        title="Eco Intelligence Design System"
        badge={<Badge intent="success" dot>Light + Eco Command Dark</Badge>}
        subtitle="Unified visual tokens, typography hierarchy, 6 enterprise card variants, interactive button states, and semantic telemetry components."
      />

      {/* Colors */}
      <Card noPadding>
        <div className="p-5 space-y-4">
          <CardHeader className="mb-0">
            <div>
              <CardTitle>1. Centralized Color Tokens</CardTitle>
              <CardDescription>65% neutral surfaces · 25% brand green identity · 10% semantic telemetry accents</CardDescription>
            </div>
          </CardHeader>
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
            {PALETTE.map((c) => (
              <div key={c.name} className="p-2.5 rounded-sm border border-nx-border bg-nx-surface-2 space-y-2">
                <div
                  className="h-10 w-full rounded-xs border border-nx-border"
                  style={{ backgroundColor: `var(${c.token})` }}
                />
                <div className="text-xs font-semibold text-nx-text">{c.name}</div>
                <div className="text-2xs font-mono-tech text-nx-text-muted">{c.hex}</div>
              </div>
            ))}
          </div>
        </div>
      </Card>

      {/* Typography */}
      <Card noPadding>
        <div className="p-5 space-y-3">
          <CardTitle>2. Typography Hierarchy (Space Grotesk · Inter · JetBrains Mono)</CardTitle>
          <div className="space-y-2 pt-2">
            <div className="font-display text-3xl font-bold text-nx-text">
              Display Heading — Space Grotesk 700
            </div>
            <div className="text-base text-nx-text">
              Body UI Text — Inter Regular & Semibold with tabular lining figures (12,345.67 kWh)
            </div>
            <div className="font-mono-tech text-xs text-nx-text-2">
              Technical Readout — JetBrains Mono: BLDG:Academic_Block_1 · MAE=4.12 · CQR=±18.4 kWh
            </div>
          </div>
        </div>
      </Card>

      {/* Buttons & Badges */}
      <Card noPadding>
        <div className="p-5 space-y-4">
          <CardTitle>3. Buttons & Semantic Badges</CardTitle>
          <div className="flex flex-wrap items-center gap-3">
            <Button variant="primary">Primary Action</Button>
            <Button variant="secondary">Secondary</Button>
            <Button variant="outline">Outline</Button>
            <Button variant="ghost">Ghost</Button>
            <Button variant="destructive">Destructive</Button>
            <Button variant="primary" loading>Loading</Button>
          </div>
          <div className="flex flex-wrap items-center gap-2 pt-2">
            <Badge intent="success" dot>Normal</Badge>
            <Badge intent="info" dot>Forecast / Model</Badge>
            <Badge intent="warning" dot>Warning</Badge>
            <Badge intent="critical" dot>Critical</Badge>
            <Badge intent="maintenance" dot>Maintenance</Badge>
            <Badge intent="offline" dot>Offline</Badge>
          </div>
        </div>
      </Card>

      {/* 6 Card Variants */}
      <div className="space-y-4">
        <div className="nx-section-title">4. Six Standard Card Variants</div>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          <MetricCard
            label="KPI Metric Card"
            value="428.6"
            unit="MWh"
            trend="down"
            trendValue="4.2%"
            icon={<Zap className="w-4 h-4" />}
            description="vs prior 30d window"
          />
          <BuildingCard
            id="Academic_Block_1"
            name="Academic Block 1"
            type="Instructional"
            currentKw={184.5}
            baselineKw={210}
            anomalyCount={0}
            status="normal"
            occupancy={82}
          />
          <IncidentCard
            id="INC-2026-014"
            title="After-Hours Chiller Baseload Creep"
            building="Research Data Center"
            severity="high"
            status="investigating"
            timestamp="2026-11-26 02:15 IST"
          />
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <AIRecommendationCard
            runId="RUN-409"
            mode="optimization"
            buildingId="Central_Library"
            status="pending_approval"
            confidence={0.91}
            summary="Shift 45 kW HVAC pre-cooling 90 minutes earlier ahead of evening ToU peak window; predicted peak demand clipping preserves 100% thermal comfort."
            approvalStatus="pending"
            onApprove={() => undefined}
            onReject={() => undefined}
          />
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <StatusCard
              title="FastAPI Backend"
              state="healthy"
              detail=" DuckDB + SQLite operational"
              meta=":8000 · 14 routers"
              icon={<Server className="w-4 h-4" />}
            />
            <StatusCard
              title="Local Inference"
              state="healthy"
              detail="Champion LightGBM + CQR"
              meta="CPU quantized fallback active"
              icon={<Cpu className="w-4 h-4" />}
            />
            <StatusCard
              title="MQTT Telemetry Bus"
              state="healthy"
              detail="8 virtual smart meters"
              meta="0.4 ms median lag"
              icon={<Database className="w-4 h-4" />}
            />
            <StatusCard
              title="Solar Array Feed"
              state="degraded"
              detail="Cloud transient attenuation"
              meta="64.2 kW output"
              icon={<Sun className="w-4 h-4 text-[var(--chart-solar)]" />}
            />
          </div>
        </div>
      </div>

      {/* Form Controls & Skeletons */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        <Card noPadding>
          <div className="p-5 space-y-3">
            <CardTitle>5. Form Controls</CardTitle>
            <Input label="Meter Identifier" placeholder="MTR-ACAD-01" hint="ISO-compliant building meter ID" />
            <Select label="Dataset Source">
              <option>Synthetic 8-Building Campus</option>
              <option>Real BDG2 Fox Campus</option>
            </Select>
          </div>
        </Card>
        <div className="space-y-3">
          <SkeletonKPI />
          <SkeletonCard rows={2} />
        </div>
      </div>
    </div>
  );
}
