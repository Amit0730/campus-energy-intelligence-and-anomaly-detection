/**
 * CAMPUS NEXUS — Card component
 * Variants: default | secondary | elevated | flat
 * All colors resolved from CSS design tokens.
 */
import React from "react";

type CardVariant = "default" | "secondary" | "elevated" | "flat";

interface CardProps extends React.HTMLAttributes<HTMLDivElement> {
  variant?: CardVariant;
  noPadding?: boolean;
}

const VARIANTS: Record<CardVariant, string> = {
  default:
    "bg-nx-surface border border-nx-border rounded-md shadow-xs",
  secondary:
    "bg-nx-surface-2 border border-nx-border-sub rounded-md",
  elevated:
    "bg-nx-elevated border border-nx-border-sub rounded-md shadow-md",
  flat:
    "bg-nx-surface-3 rounded-md",
};

export function Card({ variant = "default", noPadding, className = "", children, ...props }: CardProps) {
  return (
    <div
      className={[VARIANTS[variant], noPadding ? "" : "p-4", className].filter(Boolean).join(" ")}
      {...props}
    >
      {children}
    </div>
  );
}

export function CardHeader({ className = "", children, ...props }: React.HTMLAttributes<HTMLDivElement>) {
  return (
    <div className={["flex items-center justify-between gap-3 mb-3", className].join(" ")} {...props}>
      {children}
    </div>
  );
}

export function CardTitle({ className = "", children, ...props }: React.HTMLAttributes<HTMLHeadingElement>) {
  return (
    <h3 className={["text-sm font-semibold text-nx-text leading-tight", className].join(" ")} {...props}>
      {children}
    </h3>
  );
}

export function CardDescription({ className = "", children, ...props }: React.HTMLAttributes<HTMLParagraphElement>) {
  return (
    <p className={["text-xs text-nx-text-muted leading-snug", className].join(" ")} {...props}>
      {children}
    </p>
  );
}

export function CardContent({ className = "", children, ...props }: React.HTMLAttributes<HTMLDivElement>) {
  return (
    <div className={className} {...props}>
      {children}
    </div>
  );
}

export function CardFooter({ className = "", children, ...props }: React.HTMLAttributes<HTMLDivElement>) {
  return (
    <div className={["flex items-center gap-2 mt-3 pt-3 border-t border-nx-border-sub", className].join(" ")} {...props}>
      {children}
    </div>
  );
}
