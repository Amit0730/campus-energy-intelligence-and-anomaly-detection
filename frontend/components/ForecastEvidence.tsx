"use client";

import evidence from "@/lib/demand-data/week.json";
import {buildingName,dateLabel,number} from "@/lib/energy";
import {EnergyChart} from "./EnergyChart";

const byBuilding:Record<string,number[][]>=evidence.buildings;

export function ForecastEvidence({building}:{building:string}) {
  const rows=byBuilding[building];
  if(!rows?.length) return <section className="panel"><h2>Held-out forecast comparison</h2><p>No matched test week for this building.</p></section>;
  const start=Date.parse(evidence.start);
  const points=rows.map(([value,model,baseline],i)=>{
    const timestamp=new Date(start+i*3600000).toISOString();
    return {label:dateLabel(timestamp)+" "+timestamp.slice(11,16),value,model,baseline};
  });
  const mae=(key:"model"|"baseline")=>points.reduce((sum,p)=>sum+Math.abs(p.value-p[key]),0)/points.length;
  const modelError=mae("model"), baselineError=mae("baseline");
  const gain=baselineError>0?(1-modelError/baselineError)*100:null;
  return <section className="panel forecast-evidence">
    <div className="panel-head"><div><h2>Held-out forecast comparison</h2><p>{buildingName(building)} · {dateLabel(evidence.start)}–{dateLabel(new Date(start+(rows.length-1)*3600000).toISOString(),true)} · {rows.length} hourly averages (UTC)</p></div></div>
    <h3>How machine learning is used</h3>
    <p>LightGBM learns from historical hourly building demand. At midnight it uses the calendar, earlier weather and occupancy, and demand from previous days and weeks to predict each hour of the next day.</p>
    <p>The comparison below asks whether those inputs improve on repeating last week. Both methods are scored against the same unseen readings. MAE is the average distance between a prediction and the recorded demand.</p>
    <div className="demo-metrics"><div>Model MAE<strong>{number(modelError,2)} kW</strong></div><div>Same hour last week MAE<strong>{number(baselineError,2)} kW</strong></div></div>
    <p>{gain===null?"Baseline error is zero.":Math.abs(gain)<.05?"Both errors are equal to one decimal place.":`The model's absolute error was ${number(Math.abs(gain),1)}% ${gain>=0?"lower":"higher"} on this week.`}</p>
    <div className="chart-key comparison-key"><span><i/>Actual</span><span><i/>Day-ahead model</span><span><i/>Same hour last week</span></div>
    <EnergyChart points={points} title="Held-out hourly average demand, actual versus two forecasts" series="Actual" comparison/>
    <p>{evidence.model} · Saved benchmark from the final seven days of the chronological test set. The baseline uses the reading from exactly 168 hours earlier. Lower MAE is better.</p>
  </section>;
}
