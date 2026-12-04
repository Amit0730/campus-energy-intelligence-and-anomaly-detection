"use client";

import { useEffect, useState } from "react";
import { apiFetch } from "./api";

export function useEnergyData<T>(path: string | null, body?: string) {
  const [attempt, setAttempt] = useState(0);
  const key = JSON.stringify([path, body, attempt]);
  const [result, setResult] = useState<{key: string; data?: T; error?: string}>();
  useEffect(() => {
    if (!path) return;
    const controller = new AbortController();
    apiFetch<T>(path, {signal: controller.signal, ...(body ? { method: "POST", body } : {})})
      .then(data => { if (!controller.signal.aborted) setResult({key, data}); })
      .catch((error: Error) => { if (!controller.signal.aborted) setResult({key, error: error.message}); });
    return () => controller.abort();
  }, [key, path, body]);
  return {data: result?.key === key ? result.data : undefined, error: result?.key === key ? result.error : undefined, retry: () => setAttempt(i => i + 1)};
}

export type Building = { building_id: string; building_type: string };
export type Day = { day: string; gross_kwh: number; solar_kwh: number; usage_readings: number; solar_readings: number };
export type Overview = {daily_series: Day[]; buildings: Building[]};
export const number = (value: number, digits = 0) => value.toLocaleString("en-GB", {maximumFractionDigits: digits});
export const buildingName = (id: string) => id.replaceAll("_", " ");
export const dateLabel = (iso: string, year = false) => new Date(iso.slice(0,10) + "T12:00:00Z").toLocaleDateString("en-GB", {day:"numeric", month:"short", ...(year ? {year:"numeric"} : {}), timeZone:"UTC"});

export function calendarWindows(rows: Day[], days: number, end: string) {
  const endTime = Date.parse(end.slice(0,10) + "T00:00:00Z");
  const fromEnd = (row: Day) => (endTime - Date.parse(row.day + "T00:00:00Z")) / 86400000;
  const current = rows.filter(row => fromEnd(row) >= 0 && fromEnd(row) < days);
  const previous = rows.filter(row => fromEnd(row) >= days && fromEnd(row) < days * 2);
  return { current, previous };
}
