"use client";

import { useId } from "react";
import { Area, CartesianGrid, ComposedChart, Line, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { AlertCircle, LoaderCircle } from "lucide-react";
import { number } from "@/lib/energy";

export function DataState({error, retry, empty}: {error?: string; retry?: () => void; empty?: string}) {
  return <div className="data-state" role={error ? "alert" : "status"}>
    {error ? <><AlertCircle size={20}/><p>Couldn’t load this data.</p><small>{error}</small><button className="text-action" onClick={retry}>Try again</button></>
      : empty ? <p>{empty}</p> : <><LoaderCircle className="spinner" size={20}/><p>Loading data…</p></>}
  </div>;
}
export interface ChartPoint { label: string; value: number | null; band?: [number, number]; model?:number; baseline?:number; }
export function EnergyChart({points, title, series, forecast = false, solar = false, comparison=false}: {points: ChartPoint[]; title: string; series: string; forecast?: boolean; solar?: boolean; comparison?:boolean}) {
  const id = useId().replaceAll(":","");
  const color = solar ? "#a86d09" : "#167458";
  return <div className="energy-chart" role="group" aria-label={title}>
    <ResponsiveContainer width="100%" height="100%"><ComposedChart accessibilityLayer data={points} margin={{ top: 12, right: 18, left: 0, bottom: 3 }}>
      <defs><linearGradient id={id} x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stopColor={color} stopOpacity={0.21}/><stop offset="100%" stopColor={color} stopOpacity={0.015}/></linearGradient></defs>
      <CartesianGrid stroke="#dce5df" strokeDasharray="3 5" vertical={false}/>
      <XAxis dataKey="label" minTickGap={34} interval="preserveStartEnd" axisLine={false} tickLine={false} tickMargin={11} tick={{fontSize:11, fill:"#626e67"}}/>
      <YAxis width={52} tickCount={5} axisLine={false} tickLine={false} tick={{fontSize:11,fill:"#626e67"}} tickFormatter={v => number(v >= 1000 ? v/1000 : v,1) + (v >= 1000 ? "k" : "")}/>
      <Tooltip content={({active, payload, label}) => {
        const p = payload?.[0]?.payload as ChartPoint | undefined;
        if (!active || !p || p.value === null) return null;
        return <div className="chart-tip"><strong>{label}</strong><span>{series} · {number(p.value,2)} {comparison?"kW":"kWh"}</span>{comparison && <><span>Model · {number(p.model!,2)} kW</span><span>Last week · {number(p.baseline!,2)} kW</span></>}{p.band && <span>80% interval · {number(p.band[0],1)}–{number(p.band[1],1)} kWh</span>}</div>;
      }}/>
      {comparison ? <><Line dataKey="baseline" stroke="#925b21" strokeDasharray="4 3" strokeWidth={1.4} dot={false} isAnimationActive={false}/>
        <Line dataKey="model" stroke="#4563a3" strokeWidth={1.7} dot={false} isAnimationActive={false}/>
        <Line dataKey="value" stroke={color} strokeWidth={2} dot={false} isAnimationActive={false}/></> : forecast ? <><Area dataKey="band" type="linear" fill="#bcdfcf" fillOpacity={0.68} stroke="none" isAnimationActive={false}/><Line type="linear" dataKey="value" stroke={color} strokeWidth={2.8} dot={false} isAnimationActive={false}/></> :
        <Area dataKey="value" type="linear" strokeWidth={2.8} stroke={color} fill={`url(#${id})`} activeDot={{r:4}} isAnimationActive={false}/>}
    </ComposedChart></ResponsiveContainer>
  </div>;
}
