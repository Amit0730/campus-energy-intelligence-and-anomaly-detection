/**
 * CAMPUS NEXUS — EmptyState & ErrorState & PageHeader
 */
import React from "react";
import { AlertCircle, Inbox, RefreshCw } from "lucide-react";
import { Button } from "@/components/ui/Button";

interface EmptyStateProps {
  title?: string;
  description: string;
  action?: React.ReactNode;
  className?: string;
}

export function EmptyState({
  title = "No records available",
  description,
  action,
  className = "",
}: EmptyStateProps) {
  return (
    <div
      className={[
        "bg-nx-surface-2 border border-dashed border-nx-border rounded-md p-8 text-center flex flex-col items-center justify-center gap-2",
        className,
      ].join(" ")}
    >
      <span className="w-10 h-10 rounded-full bg-nx-surface-3 text-nx-text-muted flex items-center justify-center">
        <Inbox className="w-5 h-5" />
      </span>
      <div className="text-sm font-semibold text-nx-text">{title}</div>
      <p className="text-xs text-nx-text-muted max-w-md">{description}</p>
      {action && <div className="mt-2">{action}</div>}
    </div>
  );
}

interface ErrorStateProps {
  title?: string;
  message: string;
  onRetry?: () => void;
  className?: string;
}

export function ErrorState({
  title = "Unable to complete request",
  message,
  onRetry,
  className = "",
}: ErrorStateProps) {
  return (
    <div
      role="alert"
      className={[
        "bg-[var(--color-critical-bg)] border border-[var(--color-critical-border)] text-[var(--color-critical-text)] rounded-md p-4 flex items-start justify-between gap-3",
        className,
      ].join(" ")}
    >
      <div className="flex items-start gap-2.5">
        <AlertCircle className="w-4 h-4 mt-0.5 shrink-0" />
        <div>
          <div className="text-xs font-bold">{title}</div>
          <div className="text-xs opacity-90 mt-0.5">{message}</div>
        </div>
      </div>
      {onRetry && (
        <Button variant="outline" size="sm" leftIcon={<RefreshCw className="w-3.5 h-3.5" />} onClick={onRetry}>
          Retry
        </Button>
      )}
    </div>
  );
}

interface PageHeaderProps {
  title: React.ReactNode;
  subtitle?: React.ReactNode;
  badge?: React.ReactNode;
  actions?: React.ReactNode;
}

export function PageHeader({ title, subtitle, badge, actions }: PageHeaderProps) {
  return (
    <div className="flex flex-wrap items-start justify-between gap-4 pb-1">
      <div className="space-y-1 min-w-0">
        <div className="flex flex-wrap items-center gap-2.5">
          <h1 className="font-display text-2xl font-bold tracking-tight text-nx-text flex items-center gap-2">
            {title}
          </h1>
          {badge}
        </div>
        {subtitle && <p className="text-xs text-nx-text-2 leading-relaxed">{subtitle}</p>}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2 max-w-full">{actions}</div>}
    </div>
  );
}
