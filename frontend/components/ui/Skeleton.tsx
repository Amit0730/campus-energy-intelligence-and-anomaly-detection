/**
 * CAMPUS NEXUS — Skeleton loaders
 */
import React from "react";

interface SkeletonProps extends React.HTMLAttributes<HTMLDivElement> {
  height?: string | number;
  width?: string | number;
  rounded?: "sm" | "md" | "lg" | "pill";
}

const ROUNDED = {
  sm:   "rounded-xs",
  md:   "rounded-sm",
  lg:   "rounded-md",
  pill: "rounded-pill",
};

export function Skeleton({ height, width, rounded = "md", className = "", style, ...props }: SkeletonProps) {
  return (
    <div
      className={["nx-skeleton", ROUNDED[rounded], className].join(" ")}
      style={{ height, width, ...style }}
      aria-hidden="true"
      {...props}
    />
  );
}

export function SkeletonCard({ rows = 3 }: { rows?: number }) {
  return (
    <div className="nx-surface p-4 space-y-3">
      <Skeleton height={16} width="60%" />
      {Array.from({ length: rows }).map((_, i) => (
        <Skeleton key={i} height={12} width={i === rows - 1 ? "40%" : "100%"} />
      ))}
    </div>
  );
}

export function SkeletonKPI() {
  return (
    <div className="bg-nx-surface border border-nx-border rounded-md p-4 space-y-3">
      <Skeleton height={12} width="50%" />
      <Skeleton height={32} width="70%" />
      <Skeleton height={10} width="40%" />
    </div>
  );
}
