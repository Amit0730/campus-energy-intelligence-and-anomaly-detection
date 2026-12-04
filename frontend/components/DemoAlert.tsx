"use client";
import { useEffect, useState } from "react";
import { demoEvidence, readDemoStep } from "@/lib/liveDemand";
import { number } from "@/lib/energy";

export function DemoAlert() {
  const [step,setStep]=useState<number|null>(null);
  useEffect(()=>{setStep(readDemoStep(new URLSearchParams(location.search).get("demoStep")));},[]);
  const evidence=step===null?undefined:demoEvidence(step);
  useEffect(()=>{
    if(step!==null && location.hash==="#after-hours-alert") document.getElementById("after-hours-alert")?.scrollIntoView({block:"center"});
  },[step]);
  if(!evidence) return null;
  return <section id="after-hours-alert" className="panel demo-alert">
    <div className="detail-line"><span className="alert-tag">Simulated scenario</span><span>{evidence.recovered?"Recovered":"Above range"}</span></div>
    <h2>Central Library · After-hours spike</h2>
    <p>{evidence.start.slice(0,10)} · {evidence.start.slice(11,16)}–{evidence.end.slice(11,16)} UTC · {evidence.minutes} simulated minutes above range{evidence.recovered?"":" so far"}</p>
    <div className="demo-metrics"><div>Peak demand<strong>{number(evidence.peak,1)} kW</strong></div>
    <div>Upper expected limit<strong>{number(evidence.upper,1)} kW</strong></div>
    <div>Extra energy<strong>{number(evidence.extra,2)} kWh</strong></div></div>
    <p>Extra energy sums demand above the {number(evidence.expected,1)} kW forecast over each flagged ten-minute interval.</p>
    <a className="text-action" href={`/live-demo?resumeStep=${step}`}>{evidence.recovered?"Review scenario":"Continue scenario"}</a>
  </section>;
}
