"use client";

import { useEffect, useState } from "react";
import { Activity, Building2, Pause, Play } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { Building, buildingName, number, useEnergyData } from "@/lib/energy";
import { demandBand, demandStatus, demoSample, demoEvidence, demoStorageKey, readDemoStep, hasDemoProfile, lastDemoStep, libraryId, MeterSample } from "@/lib/liveDemand";
import Link from "next/link";

import { AdmissionRooms } from "@/components/AdmissionRooms";
import dynamic from "next/dynamic";
import { DataState } from "@/components/EnergyChart";

const LiveCampus3D = dynamic(() => import("@/components/LiveCampus3D"), { ssr: false, loading: () => <p role="status">Loading 3D campus…</p> });

type Feed = { stream_mode: string; readings: MeterSample[] };

function meterValue(value: number | null | undefined) {
  return typeof value === "number" && Number.isFinite(value) ? number(value, 1) : "—";
}

export default function LiveDemo() {
  const buildings = useEnergyData<Building[]>("/buildings");
  const [feed, setFeed] = useState<Feed>();
  const [paused, setPaused] = useState(false);
  const [offline, setOffline] = useState(false);

  const [step,setStep]=useState<number|null>(null);
  const [run,setRun]=useState(0);
  useEffect(()=>{
    const saved=new URLSearchParams(location.search).get("resumeStep");
    if(saved!==null) {
      setStep(readDemoStep(saved));
      const url=new URL(location.href);
      url.searchParams.delete("resumeStep");
      window.history.replaceState(window.history.state,"",url);
    }
  },[]);
  const demo=step!==null;
  const evidence=step===null?undefined:demoEvidence(step);
  useEffect(()=>{
    if(step===null) return;
    try {sessionStorage.setItem(demoStorageKey,String(step));} catch {}
    if(paused || step===lastDemoStep) return;
    const timer=setTimeout(()=>setStep(step+1),3000);
    return ()=>clearTimeout(timer);
  },[step,paused,run]);
  function startDemo() {
    setRun(value=>value+1);
    setStep(0);
    setPaused(false);
  }
  useEffect(() => {
    if (paused || demo) return;
    const controller = new AbortController();
    let timer: ReturnType<typeof setTimeout>;
    async function poll() {
      try {
        const next = await apiFetch<Feed>("/telemetry/live?limit=96", {
          signal: controller.signal, cache: "no-store",
        });
        if (controller.signal.aborted) return;
        setFeed(next);
        setOffline(false);
      } catch {
        if (!controller.signal.aborted) setOffline(true);
      } finally {
        if (!controller.signal.aborted) timer = setTimeout(poll, 3000);
      }
    }
    void poll();
    return () => { controller.abort(); clearTimeout(timer); };
  }, [paused,demo]);

  // The API returns newest arrivals first. Replay timestamps can move backwards.
  const latest = new Map<string, MeterSample>();
  for (const row of feed?.readings ?? []) {
    if (row.data_source === feed?.stream_mode && !latest.has(row.building_id)) {
      latest.set(row.building_id, {...row,band:demandBand(row.building_id,row.timestamp,row.data_source)});
    }
  }
  if(step!==null) {
    latest.clear();
    for(const b of buildings.data??[]) {
      if(hasDemoProfile(b.building_id)) latest.set(b.building_id,demoSample(b.building_id,step));
    }
  }
  return <>
    <div className="page-heading"><div><h1>Live block meters</h1>
      <p>Explore supply voltage, current and power demand for each simulated campus block.</p></div>
      <button className="meter-toggle" onClick={() => setPaused(!paused)}>
        {paused ? <Play size={16}/> : <Pause size={16}/>} {paused ? "Resume updates" : "Pause updates"}
      </button>
    </div>
    <div className="demo-controls">
      <button className="meter-toggle" disabled={!buildings.data?.some(b=>b.building_id===libraryId)} onClick={startDemo}>{demo?"Replay after-hours spike":"Run after-hours spike"}</button>
      {demo && <button className="text-action" onClick={()=>{setStep(null);setPaused(false);}}>Return to meter feed</button>}
      {evidence && <Link className="text-action" href={`/incidents?demoStep=${step}#after-hours-alert`}>Open simulated alert</Link>}
    </div>
    <div className="meter-feed" role="status"><Activity size={17}/>
      <strong>{demo ? "Simulated after-hours scenario" : feed?.stream_mode === "replay_historical" ? "Historical replay" : "Virtual meters"}</strong>
      <span>{step!==null ? `Central Library · ${demoSample(libraryId,step).timestamp.slice(11,16)} UTC · 10-minute intervals · ${paused?"paused":step===lastDemoStep?"complete":"3 seconds per step"}` : paused ? "Updates paused" : offline ? "Feed unavailable · retrying" : !feed ? "Connecting…" : "Checking every 3 seconds"}</span>
    </div>
    {Boolean(buildings.data?.length) && <LiveCampus3D key={demo?"scenario-"+run:"meters"} initialBuilding={demo?libraryId:undefined} buildings={buildings.data!} readings={latest} running={!paused && (demo || !offline)}/>}

    <AdmissionRooms/>
    {buildings.data?.length ? <div className="meter-grid">{buildings.data.map(b => {
      const row = latest.get(b.building_id);
      return <section className="panel meter-card" id={`meter-${b.building_id}`} key={b.building_id}>
        <h2><Building2 size={18}/>{buildingName(b.building_id)}</h2>
        <dl><div className="meter-voltage"><dt>Supply voltage</dt><dd>{meterValue(row?.voltage_v)} <small>V</small></dd></div>
          <div><dt>Current</dt><dd>{meterValue(row?.current_a)} <small>A</small></dd></div>
          <div><dt>Power demand</dt><dd>{meterValue(row?.active_power_kw)} <small>kW</small></dd></div>
        </dl>
        {row?.band && <div className="meter-comparison" data-state={demandStatus(row)}>{demandStatus(row)} · Expected {number(row.band.expected,1)} kW <small>({number(row.band.lower,1)}–{number(row.band.upper,1)} kW)</small></div>}
        <p>{row ? "Sample time · " + row.timestamp.slice(0,16).replace("T"," ") + " UTC" : "Waiting for a meter reading"}</p>
      </section>;
    })}</div> : <DataState error={buildings.error} retry={buildings.retry} empty={buildings.data ? "No campus blocks registered." : undefined}/>}
  </>;
}
