/**
 * CAMPUS NEXUS — AIRecommendationCard (Card Variant E)
 * Displays NEXUS AI operational recommendations, confidence, rationale, and approval controls.
 */
import React from "react";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Bot, CheckCircle2, ShieldCheck, XCircle } from "lucide-react";

interface AIRecommendationCardProps {
  runId: string;
  mode: string;
  buildingId: string;
  status: string;
  confidence: number;
  summary: string;
  approvalStatus?: string;
  onApprove?: () => void;
  onReject?: () => void;
  className?: string;
}

export function AIRecommendationCard({
  runId,
  mode,
  buildingId,
  status,
  confidence,
  summary,
  approvalStatus,
  onApprove,
  onReject,
  className = "",
}: AIRecommendationCardProps) {
  const statusIntent =
    status === "completed" || approvalStatus === "approved"
      ? "success"
      : status === "rejected" || approvalStatus === "rejected"
      ? "critical"
      : "info";

  return (
    <div
      className={[
        "bg-nx-surface border border-nx-action/30 rounded-md p-4 space-y-3 shadow-xs",
        "border-l-2 border-l-nx-action",
        className,
      ].join(" ")}
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2 min-w-0">
          <span className="w-7 h-7 rounded-xs bg-nx-sel-bg text-nx-sel-text flex items-center justify-center shrink-0">
            <ShieldCheck className="w-4 h-4" />
          </span>
          <div className="min-w-0">
            <div className="flex items-center gap-2 flex-wrap">
              <span className="font-mono-tech text-xs font-semibold text-nx-text">
                Run {runId}
              </span>
              <Badge intent={statusIntent} size="sm" dot>
                {status} · Confidence {(confidence * 100).toFixed(0)}%
              </Badge>
            </div>
            <div className="text-2xs text-nx-text-muted flex items-center gap-1.5 mt-0.5">
              <Bot className="w-3 h-3" />
              <span>{mode} mode</span>
              <span>·</span>
              <span>{buildingId.replaceAll("_", " ")}</span>
            </div>
          </div>
        </div>

        {approvalStatus === "pending" && onApprove && onReject && (
          <div className="flex items-center gap-2">
            <Button
              variant="primary"
              size="sm"
              leftIcon={<CheckCircle2 className="w-3.5 h-3.5" />}
              onClick={onApprove}
            >
              Approve Recommendation
            </Button>
            <Button
              variant="destructive"
              size="sm"
              leftIcon={<XCircle className="w-3.5 h-3.5" />}
              onClick={onReject}
            >
              Reject
            </Button>
          </div>
        )}
      </div>

      <p className="text-sm leading-relaxed text-nx-text bg-nx-surface-2 p-3 rounded-sm border border-nx-border-sub">
        {summary}
      </p>
    </div>
  );
}
