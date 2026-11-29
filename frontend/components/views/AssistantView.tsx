"use client";

import React, { useEffect, useState } from "react";
import { Bot, Send, Square } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/Card";
import { Select } from "@/components/ui/Input";
import { AIRecommendationCard } from "@/components/shared/AIRecommendationCard";
import { ErrorState, PageHeader } from "@/components/shared/EmptyState";

const SUGGESTED_QUERIES = [
  "Investigate Academic_Block_1 off-hours demand and equipment health",
  "Forecast Research_Data_Center 24h load and explain uncertainty drivers",
  "Compare Central_Library peak tariff exposure and shift opportunities",
  "Audit campus data quality, seasonal drift, and sensor anomalies",
];

const MODES = [
  "observer",
  "investigation",
  "prediction",
  "simulation",
  "optimization",
  "autonomous",
  "learning",
];

export function AssistantView() {
  const [mode, setMode] = useState("investigation");
  const [buildingId, setBuildingId] = useState("Academic_Block_1");
  const [query, setQuery] = useState(SUGGESTED_QUERIES[0]);
  const [running, setRunning] = useState(false);
  const [result, setResult] = useState<any>(null);
  const [history, setHistory] = useState<any[]>([]);
  const [statusInfo, setStatusInfo] = useState<any>(null);
  const [error, setError] = useState("");

  async function refreshMeta() {
    try {
      const [st, runs] = await Promise.all([apiFetch("/agent/status"), apiFetch("/agent/runs?limit=8")]);
      setStatusInfo(st);
      setHistory(runs.runs || []);
    } catch {
      // ignore initial auth-free load errors
    }
  }

  useEffect(() => {
    refreshMeta();
  }, []);

  async function handleRun(e: React.FormEvent) {
    e.preventDefault();
    setRunning(true);
    setError("");
    try {
      const res = await apiFetch("/agent/run", {
        method: "POST",
        body: JSON.stringify({ mode, building_id: buildingId, query }),
      });
      setResult(res);
      await refreshMeta();
    } catch (err: any) {
      setError(err.message || "Sign in as Operator, Engineer, or Researcher to run NEXUS AI.");
    } finally {
      setRunning(false);
    }
  }

  async function handleApproval(runId: string, decision: "approved" | "rejected") {
    try {
      await apiFetch(`/agent/runs/${runId}/approve`, {
        method: "POST",
        body: JSON.stringify({ decision, notes: `Human ${decision} in Assistant console` }),
      });
      if (result?.run_id === runId) {
        setResult({
          ...result,
          approval_status: decision,
          status: decision === "approved" ? "completed" : "rejected",
        });
      }
      await refreshMeta();
    } catch (err: any) {
      setError(err.message);
    }
  }

  async function handleCancel(runId: string) {
    try {
      await apiFetch(`/agent/runs/${runId}/cancel`, { method: "POST" });
      await refreshMeta();
    } catch (err: any) {
      setError(err.message);
    }
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title={
          <>
            <Bot className="w-5 h-5 text-nx-action" />
            <span>NEXUS AI Autonomous Intelligence Assistant</span>
          </>
        }
        badge={
          <Badge intent={statusInfo?.llm?.available ? "success" : "info"} dot>
            {statusInfo?.llm?.available
              ? `Local LLM: ${statusInfo.llm.model}`
              : "Verified Deterministic Backend Fallback"}
          </Badge>
        }
        subtitle={`16-step bounded orchestrator · 9 specialized agents · FAISS RAG · Local LLM (${
          statusInfo?.llm?.available
            ? statusInfo.llm.model
            : "Offline — Verified Deterministic Backend Fallback"
        })`}
      />

      {/* Control Form */}
      <Card noPadding>
        <form onSubmit={handleRun} className="p-5 space-y-4">
          <div className="grid grid-cols-1 md:grid-cols-3 gap-3 items-end">
            <Select
              label="Operating Mode (7 Modes)"
              value={mode}
              onChange={(e) => setMode(e.target.value)}
            >
              {MODES.map((m) => (
                <option key={m} value={m}>
                  {m.charAt(0).toUpperCase() + m.slice(1)} Mode
                </option>
              ))}
            </Select>

            <Select
              label="Target Building"
              value={buildingId}
              onChange={(e) => setBuildingId(e.target.value)}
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

            <div className="flex items-center gap-2 min-w-0">
              <Button
                type="submit"
                variant="primary"
                size="md"
                loading={running}
                className="flex-1 min-w-0"
                leftIcon={<Send className="w-4 h-4" />}
              >
                {running ? "Executing 16-Step Cycle..." : "Execute NEXUS AI"}
              </Button>
              {result?.run_id && (
                <Button
                  type="button"
                  variant="outline"
                  size="md"
                  onClick={() => handleCancel(result.run_id)}
                  title="Cancel run"
                  className="border-[var(--color-critical-border)] text-[var(--color-critical)] hover:bg-[var(--color-critical-bg)] px-2.5"
                >
                  <Square className="w-4 h-4" />
                </Button>
              )}
            </div>
          </div>

          <div>
            <label
              htmlFor="nexus-ai-query"
              className="block text-xs font-semibold text-nx-text-2 mb-1"
            >
              Analytical Command / Investigation Query
            </label>
            <textarea
              id="nexus-ai-query"
              rows={2}
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              className="w-full px-3 py-2 rounded-sm border border-nx-border bg-nx-surface text-sm text-nx-text placeholder:text-nx-text-muted focus:outline-none focus:ring-2 focus:ring-nx-action focus:border-nx-action"
            />
          </div>

          <div className="flex flex-wrap gap-2">
            {SUGGESTED_QUERIES.map((sq) => (
              <button
                key={sq}
                type="button"
                onClick={() => setQuery(sq)}
                className="text-xs px-3 py-1 rounded-pill bg-nx-sel-bg text-nx-sel-text border border-nx-action/25 hover:border-nx-action transition-colors text-left"
              >
                {sq}
              </button>
            ))}
          </div>

          {error && <ErrorState message={error} />}
        </form>
      </Card>

      {/* Active Result & Tool Evidence */}
      {result && (
        <div className="space-y-4">
          <AIRecommendationCard
            runId={result.run_id}
            mode={mode}
            buildingId={buildingId}
            status={result.status}
            confidence={result.confidence}
            summary={result.summary}
            approvalStatus={result.approval_status}
            onApprove={() => handleApproval(result.run_id, "approved")}
            onReject={() => handleApproval(result.run_id, "rejected")}
          />

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <Card noPadding>
              <div className="p-4 space-y-2.5">
                <CardHeader className="mb-0">
                  <CardTitle>16-Step Execution Trace</CardTitle>
                  <CardDescription>Deterministic bounded reasoning pipeline</CardDescription>
                </CardHeader>
                <div className="max-h-64 overflow-y-auto space-y-1.5 text-xs pr-1">
                  {result.steps?.map((st: any) => (
                    <div
                      key={st.step}
                      className="p-2.5 rounded-sm bg-nx-surface-2 border border-nx-border-sub"
                    >
                      <span className="font-mono-tech font-bold text-nx-action">
                        #{st.step} {st.name}
                      </span>{" "}
                      <span className="text-nx-text-muted">[{st.agent}]</span>:{" "}
                      <span className="text-nx-text">{st.summary}</span>
                    </div>
                  ))}
                </div>
              </div>
            </Card>

            <Card noPadding>
              <div className="p-4 space-y-2.5">
                <CardHeader className="mb-0">
                  <CardTitle>FAISS RAG Evidence & Agent Findings</CardTitle>
                  <CardDescription>Local vector knowledge base retrieval</CardDescription>
                </CardHeader>
                <div className="max-h-64 overflow-y-auto space-y-1.5 text-xs pr-1">
                  {result.evidence?.map((ev: any) => (
                    <div
                      key={ev.doc_id}
                      className="p-2.5 rounded-sm bg-nx-surface-2 border border-nx-border-sub"
                    >
                      <div className="font-semibold text-nx-text">
                        {ev.title}{" "}
                        <span className="font-mono-tech text-2xs text-nx-text-muted">
                          ({ev.doc_id})
                        </span>
                      </div>
                      <div className="text-nx-text-2 mt-0.5">{ev.snippet}</div>
                    </div>
                  ))}
                </div>
              </div>
            </Card>
          </div>
        </div>
      )}

      {/* History */}
      <Card noPadding>
        <div className="p-5 space-y-3">
          <CardHeader className="mb-0">
            <CardTitle>Recent NEXUS AI Activity History</CardTitle>
          </CardHeader>
          <div className="space-y-2 text-xs">
            {history.map((h) => (
              <div
                key={h.run_id}
                className="flex flex-wrap items-center justify-between gap-2 p-3 rounded-sm bg-nx-surface-2 border border-nx-border-sub"
              >
                <div className="min-w-0">
                  <div className="flex items-center gap-2 font-semibold text-nx-text">
                    <span className="font-mono-tech">{h.run_id}</span>
                    <span className="text-nx-text-muted">·</span>
                    <span className="capitalize">{h.mode}</span>
                    <span className="text-nx-text-muted">·</span>
                    <span>{h.building_id}</span>
                  </div>
                  <div className="text-nx-text-muted truncate max-w-2xl mt-0.5">{h.summary}</div>
                </div>
                <Badge intent={h.status === "completed" ? "success" : "info"} size="sm">
                  {h.status}
                </Badge>
              </div>
            ))}
          </div>
        </div>
      </Card>
    </div>
  );
}
