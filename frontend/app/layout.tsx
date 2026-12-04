import type { Metadata, Viewport } from "next";
import "@fontsource/inter/400.css";
import "@fontsource/inter/500.css";
import "@fontsource/inter/600.css";
import "@fontsource/inter/700.css";
import "@fontsource/space-grotesk/500.css";
import "@fontsource/space-grotesk/600.css";
import "@fontsource/space-grotesk/700.css";
import "@fontsource/jetbrains-mono/400.css";
import "@fontsource/jetbrains-mono/500.css";
import "@fontsource/jetbrains-mono/700.css";
import "./globals.css";
import "./energy.css";
import { AppShell } from "@/components/AppShell";

export const metadata: Metadata = {
  title: "Campus Nexus | Campus energy",
  description: "Explore building electricity use, day-ahead forecasts and energy alerts.",
  manifest: "/manifest.json",
};

export const viewport: Viewport = {
  themeColor: "#143e30",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" suppressHydrationWarning>
      <body className="antialiased min-h-screen bg-nx-bg text-nx-text">
        <AppShell>{children}</AppShell>
      </body>
    </html>
  );
}
