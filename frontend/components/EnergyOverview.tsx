"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { ArrowDownRight, ArrowRight, ArrowUpRight, Building2, CalendarDays, Check, ChevronDown, Layers3, Sun, Zap } from "lucide-react";
import { buildingName, calendarWindows, dateLabel, Day, number, Overview, useEnergyData } from "@/lib/energy";
import { DataState, EnergyChart } from "./EnergyChart";

type Source = "synthetic" | "bdg2";
export function EnergyOverview() {
  const [source, setSource] = useState<Source>("synthetic");
  const [building, setBuilding] = useState("all");
  const [days, setDays] = useState(7);
  const [solar, setSolar] = useState(false);
  const [expanded, setExpanded] = useState(false);
  useEffect(() => { setSolar(new URLSearchParams(location.search).get("metric") === "solar"); }, []);
  const campus = useEnergyData<Overview>(`/analytics/overview?dataset=${source}&days=${days*2}`);
  const scoped = useEnergyData<{series: Day[]}>(building === "all" ? null : `/analytics/daily?dataset=${source}&building_id=${encodeURIComponent(building)}&days=${days*2}`);
  const rows = building === "all" ? campus.data?.daily_series : scoped.data?.series;
  const all = campus.data?.buildings ?? [];
  const end = campus.data?.daily_series.at(-1)?.day;
  const {current, previous} = end && rows ? calendarWindows(rows,days,end) : {current:[], previous:[]};
  const metric = solar ? "solar_kwh" : "gross_kwh";
  const sum = (items: Day[]) => items.reduce((total,row) => total + row[metric],0);
  const value = sum(current);
  const prior = sum(previous);
  const readingCount = solar ? "solar_readings" : "usage_readings";
  const countReadings = (items: Day[]) => items.reduce((total, row) => total + row[readingCount], 0);
  const expected = days * 24 * (building === "all" ? all.length : 1);
  const observed = countReadings(current);
  const complete = expected > 0 && observed === expected;
  const priorComplete = expected > 0 && countReadings(previous) === expected;
  const delta = complete && priorComplete && prior > 0 ? (value/prior - 1)*100 : null;
  const Trend = delta !== null && delta > 0 ? ArrowUpRight : ArrowDownRight;
  const unit = value >= 10000 ? "MWh" : "kWh";
  const start = end && new Date(Date.parse(end + "T00:00:00Z") - (days - 1) * 86400000).toISOString().slice(0,10);
  const dateRange = end && start ? dateLabel(start) + " – " + dateLabel(end,true) : "";
  const scopeLabel = building === "all" ? "Whole campus" : buildingName(building);
  const sourceText = source === "synthetic" ? "Simulated campus" : "BDG2 meter readings";
  const changeSource = (v: Source) => { setSource(v); setSolar(false); setBuilding("all"); setExpanded(false); };
  const resource = campus.error || !campus.data || building === "all" ? campus : scoped;
  const buildingRows = expanded ? all : all.slice(0,3);
  const byDate = new Map(current.map(row => [row.day,row]));
  const points = end ? Array.from({length:days},(_,i) => {
    const day = new Date(Date.parse(end + "T00:00:00Z") - (days-1-i)*86400000).toISOString().slice(0,10);
    return {label: dateLabel(day), value: byDate.get(day)?.[metric] ?? null};
  }) : [];
  return <>
    <div className="page-heading"><div><h1>Energy overview</h1><p>Explore electricity use across your campus buildings.</p></div>
      <div className="controls"><label className="select-wrap"><Layers3 size={15}/><select aria-label="Data source" value={source} onChange={e => changeSource(e.target.value as Source)}><option value="synthetic">Simulated campus</option><option value="bdg2">BDG2 meter readings</option></select><ChevronDown size={14}/></label>
      <div className="segmented" aria-label="Time window">{[7,30].map(n => <button key={n} aria-pressed={n===days} onClick={() => setDays(n)}>{n} days</button>)}</div></div>
    </div>
    <section className="usage-banner" aria-label="Selected period energy use">
      <div className="campus-art" role="img" aria-label="Aerial view of the Lovely Professional University campus"/>
      <div className="banner-copy"><span className="banner-label">{solar ? <Sun size={16}/> : <Zap size={16}/>} {solar ? "Solar generation" : "Electricity consumption"}</span>
      {current.length ? <><div className="hero-number">{number(unit === "MWh" ? value/1000 : value,unit === "MWh" ? 2 : 1)} <small>{unit}</small></div>
        <div className="hero-change">{!complete ? <span>Partial total · {number(observed)} of {number(expected)} hourly readings</span>
          : !priorComplete ? <span>Previous period has missing readings</span>
          : delta !== null && <><span className="delta">{delta !== 0 && <Trend size={15}/>}{delta === 0 ? "No change" : number(Math.abs(delta),1) + "% " + (delta > 0 ? "higher" : "lower")}</span><span>vs previous {days} days</span></>}</div></> :
        <div className="hero-pending">{resource.error ? "Data unavailable" : rows && campus.data ? "No readings" : "Loading readings…"}</div>}
      <div className="banner-foot"><Building2 size={14}/>{scopeLabel}{dateRange && <><i/><CalendarDays size={14}/>{dateRange}</>}</div>
      </div>
    </section>
    <div className="overview-grid">
      <section className="panel trend-panel"><div className="panel-head"><div><h2>Daily energy</h2><p>{scopeLabel} · {sourceText}</p></div>
        {source === "synthetic" && <div className="small-switch" aria-label="Energy measure">{[false,true].map(v => <button key={String(v)} aria-pressed={v===solar} onClick={() => setSolar(v)}>{v ? "Solar" : "Usage"}</button>)}</div>}</div>
        {current.length ? <><div className="chart-unit">kWh per day</div><EnergyChart points={points} solar={solar} series={solar ? "Generation" : "Consumption"} title={`Daily ${solar ? "generation" : "consumption"} for ${scopeLabel}`}/></>
          : <DataState error={resource.error} retry={resource.retry} empty={rows && campus.data ? "No readings in this period." : undefined}/>}
      </section>
      <section className="panel building-panel"><div className="panel-head"><div><h2>Building explorer</h2><p>Select a building to see its usage.</p></div>{all.length > 0 && <span className="count-pill">{all.length}</span>}</div>
        {all.length ? <div className="building-list">
          <button className="building-row" aria-pressed={building === "all"} onClick={() => setBuilding("all")}><span className="building-icon"><Layers3 size={17}/></span><span>Whole campus</span>{building === "all" ? <Check size={15}/> : <ArrowRight size={15}/>}</button>
          {buildingRows.map(b => <button className="building-row" key={b.building_id} aria-pressed={building === b.building_id} onClick={() => setBuilding(b.building_id)}><span className="building-icon"><Building2 size={16}/></span><span>{buildingName(b.building_id)}</span>{building === b.building_id ? <Check size={15}/> : <ArrowRight size={15}/>}</button>)}
          {all.length > 3 && <button className="text-action expand" aria-expanded={expanded} onClick={() => setExpanded(!expanded)}>{expanded ? "Show fewer buildings" : `Show all ${all.length} buildings`}<ChevronDown size={15} style={{transform: expanded ? "rotate(180deg)" : undefined}}/></button>}
        </div> : <DataState error={campus.error} retry={campus.retry} empty={campus.data ? "No buildings available." : undefined}/>}
      </section>
    </div>
    {source === "synthetic" && building !== "all" && <Link className="next-step" href={`/forecasting?building=${encodeURIComponent(building)}`}>View forecast for {buildingName(building)} <ArrowRight size={16}/></Link>}
  </>;
}
