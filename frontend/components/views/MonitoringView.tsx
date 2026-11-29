"use client";

import React, { useEffect, useState } from "react";
import { Line, LineChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Radio, RefreshCw } from "lucide-react";
import { apiFetch, getWebSocketUrl } from "@/lib/api";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/Card";
import { Select } from "@/components/ui/Input";
import { SkeletonCard } from "@/components/ui/Skeleton";
import { PageHeader } from "@/components/shared/EmptyState";
import {
  CHART_AXIS_PROPS,
  CHART_COLORS,
  CHART_GRID_PROPS,
  ChartLegend,
  NxChartTooltip,
} from "@/components/charts/ChartTheme";

export function MonitoringView() {
  const [live, setLive] = useState<any>(null);
  const [devices, setDevices] = useState<any>(null);
  const [building, setBuilding] = useState("all");
  const [msg, setMsg] = useState("");
  const [ticking, setTicking] = useState(false);

  async function load() {
    const [l, d] = await Promise.all([
      apiFetch(`/telemetry/live?building_id=${building}&limit=48`),
      apiFetch("/telemetry/devices"),
    ]);
    setLive(l);
    setDevices(d);
  }

  useEffect(() => {
    load().catch(() => undefined);
    const wsUrl = getWebSocketUrl("telemetry");
    if (!wsUrl) return;
    let ws: WebSocket | null = null;
    try {
      ws = new WebSocket(wsUrl);
      ws.onmessage = () => {
        load().catch(() => undefined);
      };
    } catch {
      // ignore
    }
    return () => ws?.close();
  }, [building]);

  async function triggerTick() {
    setMsg("");
    setTicking(true);
    try {
      const res = await apiFetch("/telemetry/tick", { method: "POST" });
      setMsg(`Emitted ${res.emitted} meter readings (${res.mode}).`);
      await load();
    } catch (e: any) {
      setMsg(e.message);
    } finally {
      setTicking(false);
    }
  }

  async function switchMode(mode: "simulated_iot" | "replay_historical") {
    try {
      await apiFetch("/telemetry/control", {
        method: "POST",
        body: JSON.stringify({ mode, simulation_speed: 1.0 }),
      });
      await load();
    } catch (e: any) {
      setMsg(e.message);
    }
  }

  if (!live) {
    return (
      <div className="space-y-6" aria-busy="true">
        <SkeletonCard rows={5} />
        <SkeletonCard rows={6} />
      </div>
    );
  }

  const chartData = [...(live.readings || [])].reverse();

  return (
    <div className="space-y-6">
      <PageHeader
        title={
          <>
            <Radio className="w-5 h-5 text-nx-action nx-pulse-green" />
            <span>Live Energy Monitoring & Virtual IoT Stream</span>
          </>
        }
        badge={
          <Badge intent={live.stats?.mqtt_connected ? "success" : "warning"} dot>
            MQTT: {live.stats?.mqtt_connected ? "Connected" : "Local Bus"}
          </Badge>
        }
        subtitle={`MQTT Connected: ${String(live.stats?.mqtt_connected)} · Persisted: ${live.stats?.packets_persisted} · Duplicates Dropped: ${live.stats?.duplicates_dropped} · Latency: ${live.stats?.last_latency_ms} ms`}
        actions={
          <div className="flex flex-wrap items-center gap-2 w-full sm:w-auto">
            <div className="w-full sm:w-44">
              <Select aria-label="Filter building" value={building} onChange={(e) => setBuilding(e.target.value)}>
                <option value="all">All Buildings</option>
                {(devices?.devices || []).map((d: any) => (
                  <option key={d.building_id} value={d.building_id}>
                    {d.building_name}
                  </option>
                ))}
              </Select>
            </div>
            <Button
              variant={live.stream_mode === "simulated_iot" ? "primary" : "outline"}
              size="sm"
              onClick={() => switchMode("simulated_iot")}
            >
              Simulated IoT
            </Button>
            <Button
              variant={live.stream_mode === "replay_historical" ? "primary" : "outline"}
              size="sm"
              onClick={() => switchMode("replay_historical")}
            >
              Historical Replay
            </Button>
            <Button
              variant="secondary"
              size="sm"
              loading={ticking}
              leftIcon={<RefreshCw className="w-3.5 h-3.5" />}
              onClick={triggerTick}
            >
              Emit Tick
            </Button>
          </div>
        }
      />

      {msg && (
        <div className="p-3 rounded-sm bg-nx-sel-bg border border-nx-action/30 text-nx-sel-text text-xs font-semibold">
          {msg}
        </div>
      )}

      <Card noPadding>
        <div className="p-5 space-y-4">
          <CardHeader className="mb-0">
            <div>
              <CardTitle>Live Power, Solar PV & Battery SoC Stream</CardTitle>
              <CardDescription>Real-time WebSocket / MQTT packet buffer across virtual smart meters</CardDescription>
            </div>
            <ChartLegend
              items={[
                { label: "Load (kWh)", color: CHART_COLORS.actual },
                { label: "Solar (kWh)", color: CHART_COLORS.solar },
              ]}
            />
          </CardHeader>
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={chartData}>
                <CartesianGrid {...CHART_GRID_PROPS} />
                <XAxis dataKey="building_id" {...CHART_AXIS_PROPS} />
                <YAxis {...CHART_AXIS_PROPS} />
                <Tooltip content={<NxChartTooltip unit="kWh" />} />
                <Line
                  type="monotone"
                  dataKey="total_power_kwh"
                  name="Load (kWh)"
                  stroke={CHART_COLORS.actual}
                  dot={false}
                  strokeWidth={2}
                />
                <Line
                  type="monotone"
                  dataKey="solar_generation_kwh"
                  name="Solar (kWh)"
                  stroke={CHART_COLORS.solar}
                  dot={false}
                  strokeWidth={2}
                />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>
      </Card>

      <Card noPadding>
        <div className="p-5 space-y-3">
          <CardHeader className="mb-0">
            <div>
              <CardTitle>Registered Virtual Smart Meters & Field Protocol Adapters</CardTitle>
              <CardDescription>Hardware/protocol abstraction supporting MQTT, Modbus, BACnet, and OPC-UA adapters</CardDescription>
            </div>
          </CardHeader>
          <div className="nx-table-wrap">
            <table className="nx-table">
              <thead>
                <tr>
                  <th>Meter ID</th>
                  <th>Building</th>
                  <th>MQTT Topic</th>
                  <th>Protocol</th>
                  <th>Status</th>
                </tr>
              </thead>
              <tbody>
                {(devices?.devices || []).map((d: any) => (
                  <tr key={d.meter_id}>
                    <td className="font-mono-tech">{d.meter_id}</td>
                    <td className="font-semibold text-nx-text">{d.building_name}</td>
                    <td className="font-mono-tech text-nx-action">{d.topic}</td>
                    <td>{d.protocol}</td>
                    <td>
                      <Badge intent={d.status === "online" || d.status === "active" ? "success" : "info"} size="sm" dot>
                        {d.status}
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
