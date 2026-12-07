"use client";

import { useEffect, useState } from "react";
import { Building2, CalendarDays, ChevronDown, Clock3, Target, Zap } from "lucide-react";
import { Building, buildingName, dateLabel, number, useEnergyData } from "@/lib/energy";
import { ForecastEvidence } from "./ForecastEvidence";
import { DataState, EnergyChart } from "./EnergyChart";

interface Forecast {
  building_id: string; model: string; total_kwh: number; saved_demo?: boolean;
  hourly: {timestamp: string; expected_kwh: number; lower_80_kwh: number; upper_80_kwh: number}[];
}
interface Benchmark {
  forecast_winner: string;
  per_building_forecast: {building_id: string; all_hours_MAE: number}[];
  split_dates: {test: [string,string]};
}
export function EnergyForecast() {
  const buildings = useEnergyData<Building[]>("/buildings");
  const [selected, setSelected] = useState("");
  useEffect(() => { setSelected(new URLSearchParams(location.search).get("building") ?? ""); }, []);
  const directory = buildings.data || [];
  const building = directory.find(b => b.building_id === selected)?.building_id ?? directory[0]?.building_id;
  const forecast = useEnergyData<Forecast>(building ? "/ml/forecast" : null, JSON.stringify({building_id:building, horizon_hours:24}));
  const benchmark = useEnergyData<Benchmark>("/ml/benchmarks");
  const f = forecast.data;
  const peak = f?.hourly.reduce<Forecast["hourly"][number] | undefined>((best,h) => !best || h.expected_kwh > best.expected_kwh ? h : best, undefined);
  const evaluation = f && f.model === benchmark.data?.forecast_winner ? benchmark.data.per_building_forecast.find(row => row.building_id === building) : undefined;
  const test = benchmark.data?.split_dates.test;
  return <>
    <div className="page-heading"><div><h1>Day-ahead forecast</h1><p>Find when a building is expected to use the most electricity.</p></div>
      {directory.length > 0 && <label className="select-wrap"><Building2 size={16}/><select aria-label="Forecast building" value={building} onChange={e => setSelected(e.target.value)}>{directory.map(b => <option key={b.building_id} value={b.building_id}>{buildingName(b.building_id)}</option>)}</select><ChevronDown size={14}/></label>}
    </div>
    {!f?.hourly.length || !peak ? <section className="panel"><DataState error={buildings.error || forecast.error} retry={buildings.error ? buildings.retry : forecast.retry} empty={buildings.data?.length === 0 ? "No buildings available." : f ? "No forecast hours available." : undefined}/></section> : <>
      <div className="forecast-strip">
        <div className="forecast-primary"><span><Zap size={17}/>Expected electricity use</span><strong>{number(f.total_kwh,1)} <small>kWh</small></strong><p>{buildingName(f.building_id)} · 24 hours</p></div>
        <div><span><Clock3 size={17}/>Peak hour</span><strong>{peak.timestamp.slice(11,16)}</strong><p>{number(peak.expected_kwh,1)} kWh expected in that hour</p></div>
        <div><span><CalendarDays size={17}/>Forecast date</span><strong className="date-value">{dateLabel(f.hourly[0].timestamp,true)}</strong><p>{f.saved_demo ? "Saved forecast for the simulated dataset" : "Day after the simulated dataset ends"}</p></div>
      </div>
      <div className="overview-grid forecast-grid"><section className="panel trend-panel"><div className="panel-head"><div><h2>Hourly demand</h2><p>{buildingName(f.building_id)} · kWh per hour</p></div></div>
        <div className="chart-key"><span><i/>Expected use</span><span><i className="band-key"/>80% prediction interval</span></div>
        <EnergyChart title="Day-ahead hourly demand and prediction interval" series="Expected use" forecast points={f.hourly.map(h => ({label:h.timestamp.slice(11,16),value:h.expected_kwh,band:[h.lower_80_kwh,h.upper_80_kwh]}))}/>
      </section><section className="panel score-panel"><span className="score-icon"><Target size={22}/></span><h2>Forecast reliability</h2>
        {evaluation && test ? <><span className="scored-value">{number(evaluation.all_hours_MAE,2)} <small>kWh</small></span><p>Average absolute hourly error for this building on held-out simulated data.</p>
          <div className="score-foot"><strong>{f.model}</strong><span>Test period · {dateLabel(test[0])} – {dateLabel(test[1],true)}</span></div></>
          : <DataState error={benchmark.error} retry={benchmark.retry} empty={benchmark.data ? "No matching test result for this model and building." : undefined}/>}
      </section></div>
    </>}
    {building && <ForecastEvidence building={building}/>}
  </>;
}
