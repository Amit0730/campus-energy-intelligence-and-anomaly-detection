"use client";

import { useState } from "react";
import { DemoAlert } from "./DemoAlert";
import Link from "next/link";
import { ArrowRight, Bell, ChevronDown, ChevronRight, Search } from "lucide-react";
import { buildingName, dateLabel, number, useEnergyData } from "@/lib/energy";
import { DataState } from "./EnergyChart";

interface Incident {
  incident_id: string; building_id: string; title: string; state: string; severity: string; detected_at: string; source_dataset: string;
  supporting_evidence: { actual_kwh?: number; forecast_kwh?: number }; recommended_action: string;
}
const closed = new Set(["Closed","Resolved","Verified"]);
function displayTitle(incident: Incident) {
  return incident.title.replace(/\s*\([^()]*\)\s*$/, "");
}
export function EnergyAlerts() {
  const api = useEnergyData<{incidents: Incident[]}>("/incidents?limit=300&source_dataset=synthetic_historical");
  const [status, setStatus] = useState("Open");
  const [query, setQuery] = useState("");
  const [opened, setOpened] = useState<string | null>(null);
  const [limit, setLimit] = useState(5);
  const all = (api.data?.incidents ?? []).filter(i => i.source_dataset === "synthetic_historical");
  const results = all.filter(i => (status === "All" || (status === "Closed") === closed.has(i.state)) && [buildingName(i.building_id),i.title,i.severity].join(" ").toLowerCase().includes(query.trim().toLowerCase()));
  const active = results.find(i => i.incident_id === opened) ?? results[0];
  const evidence = active?.supporting_evidence;
  return <><div className="page-heading"><div><h1>Energy alerts</h1><p>Review unusual readings and see what to check next.</p></div><span className="source-note"><i/>Simulated campus history</span></div>
    <DemoAlert/>
    <div className="alerts-grid"><section className="panel">
      <div className="panel-head"><div><h2>Alert inbox</h2><p>Historical alerts selected by estimated cost, newest first.</p></div><label className="select-wrap compact"><select aria-label="Alert status" value={status} onChange={e => {setStatus(e.target.value);setLimit(5);setOpened(null);}}>{["Open","Closed","All"].map(s => <option key={s}>{s}</option>)}</select><ChevronDown size={14}/></label></div>
      <label className="search-alerts"><Search size={16}/><input aria-label="Find alerts" placeholder="Find a building or alert" value={query} onChange={e => {setQuery(e.target.value);setLimit(5);setOpened(null);}}/></label>
      {!api.data ? <DataState error={api.error} retry={api.retry}/> : results.length ? <div className="alert-list">{results.slice(0,limit).map(i =>
        <button key={i.incident_id} className="alert-row" aria-pressed={active?.incident_id===i.incident_id} onClick={() => setOpened(i.incident_id)}>
          <span className="severity-dot" data-severity={i.severity}/><span><strong>{buildingName(i.building_id)}</strong><small>{dateLabel(i.detected_at,true)} · {i.detected_at.slice(11,16)} · {i.severity}</small></span><ChevronRight size={17}/>
        </button>)}{results.length > limit && <button className="text-action expand" onClick={() => setLimit(limit+5)}>Show more alerts <ChevronDown size={15}/></button>}</div>
        : <DataState empty="No alerts match these filters."/>}
    </section>
    <section className="panel alert-detail" aria-live="polite">{active ? <>
      <div className="detail-line"><span className="alert-tag"><Bell size={14}/>{active.severity} priority</span><span>{active.state}</span></div>
      <h2>{displayTitle(active)}</h2><p>{buildingName(active.building_id)} · {dateLabel(active.detected_at,true)} at {active.detected_at.slice(11,16)}</p>
      <div className="evidence">{typeof evidence?.actual_kwh === "number" && <div><span>Recorded energy</span><strong>{number(evidence.actual_kwh,1)} <small>kWh</small></strong></div>}{typeof evidence?.forecast_kwh === "number" && <div><span>Expected energy</span><strong>{number(evidence.forecast_kwh,1)} <small>kWh</small></strong></div>}</div>
      {active.recommended_action && <div className="action-note"><h3>Recommended check</h3><p>{active.recommended_action}</p></div>}
      <Link className="text-action" href={`/forecasting?building=${encodeURIComponent(active.building_id)}`}>View building forecast <ArrowRight size={15}/></Link>
    </> : <DataState empty="Select an available alert to inspect its readings."/>}</section></div>
  </>;
}
