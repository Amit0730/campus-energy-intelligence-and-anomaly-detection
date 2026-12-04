"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { Activity, Bell, BookOpen, ChartNoAxesCombined, LayoutDashboard, Zap } from "lucide-react";
import { useEffect, useRef } from "react";

const destinations = [
  { href: "/", label: "Overview", icon: LayoutDashboard },
  { href: "/forecasting", label: "Forecast", icon: ChartNoAxesCombined },
  { href: "/incidents", label: "Alerts", icon: Bell },
  { href: "/live-demo", label: "Live demo", icon: Activity },
];

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const notes = useRef<HTMLDetailsElement>(null);
  useEffect(() => {
    const close = (e: PointerEvent) => {
      if (notes.current && !notes.current.contains(e.target as Node)) notes.current.open = false;
    };
    const escape = (e: KeyboardEvent) => {
      if (e.key === "Escape" && notes.current?.open) {
        notes.current.open = false;
        notes.current.querySelector("summary")?.focus();
      }
    };
    document.addEventListener("pointerdown", close);
    document.addEventListener("keydown", escape);
    if ("serviceWorker" in navigator) navigator.serviceWorker.register("/sw.js").catch(() => {});
    return () => {
      document.removeEventListener("pointerdown", close);
      document.removeEventListener("keydown", escape);
    };
  }, []);
  return <div className="energy-app">
    <a className="skip-link" href="#workspace">Skip to content</a>
    <header className="appbar"><div className="bar-inner">
      <Link className="energy-brand" href="/" aria-label="Campus Nexus home"><span className="brand-mark"><Zap size={21} strokeWidth={2.7}/></span>Campus Nexus</Link>
      <nav className="energy-nav" aria-label="Main navigation">{destinations.map(({href,label,icon:Icon}) =>
        <Link key={href} href={href} aria-current={pathname === href ? "page" : undefined}><Icon size={16}/>{label}</Link>
      )}</nav>
      <details className="data-notes" ref={notes}><summary aria-label="Data guide"><BookOpen size={16}/><span>Data guide</span></summary>
        <div><h2>About the data</h2><p>The campus demo uses simulated hourly electricity readings from 2024-25. Forecasts and alerts use this dataset.</p><p>The overview also includes historical electricity meter readings from the Building Data Genome 2 project (2016-17). Totals use the available readings.</p>
          <p><a className="underline" href="https://commons.wikimedia.org/wiki/File:Lovely_Professional_University,_Jalandhar-Delhi_G.T._Road_(NH-1),_Phagwara,_Punjab_(INDIA).jpg">LPU campus photo</a> by Shalintripathi. Cropped for the banner under <a className="underline" href="https://creativecommons.org/licenses/by-sa/3.0/">CC BY-SA 3.0</a>.</p>
        </div>
      </details>
    </div></header>
    <main id="workspace" className="workspace" key={pathname}>{children}</main>
  </div>;
}
