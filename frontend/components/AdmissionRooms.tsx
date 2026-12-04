"use client";

import {useState} from "react";
import Link from "next/link";
import {number} from "@/lib/energy";

const equipment=[{name:"Lights",kw:.24},{name:"Fans",kw:.32},{name:"AC",kw:1.8}];
const initial=[24,0,18,0,30,0].map((students,i)=>({students,on:[i!==5,i!==5,i===0||i===1||i===4]}));
function demand(room:typeof initial[number]) {
  return equipment.reduce((kw,item,i)=>kw+(room.on[i]?item.kw:0),0);
}

export function AdmissionRooms(){
  const [rooms,setRooms]=useState(initial);
  const [selected,select]=useState(1);
  const [minutes,duration]=useState(30);
  const [beforeSwitch,setBeforeSwitch]=useState<number|null>(null);
  const room=rooms[selected];
  const waste=rooms.reduce((kw,r)=>kw+(r.students===0?demand(r):0),0);
  function update(change:Partial<typeof room>){
    setBeforeSwitch(null);
    setRooms(rows=>rows.map((r,i)=>i===selected?{...r,...change}:r));
  }
  return <section id="admissions-classrooms" className="panel admission-rooms">
    <div className="panel-head"><div><h2>Admissions Block classrooms</h2><p>Simulated floor plan · Select a classroom to inspect its occupancy and equipment.</p></div></div>
    <div className="room-layout"><div className="room-plan">{rooms.map((r,i)=><button type="button" key={i} aria-pressed={selected===i} data-waste={r.students===0 && demand(r)>0} onClick={()=>select(i)}>
      <strong>Classroom {101+i}</strong><span>{r.students} students</span><b>{number(demand(r),2)} kW</b>
      <small>{r.students?"Occupied":demand(r)>0?"Empty · equipment on":"Empty · equipment off"}</small></button>)}</div>
    <fieldset><legend>Classroom {101+selected}</legend><label>Students present <input aria-label="Students present" type="number" min={0} max={60} value={room.students} onChange={e=>update({students:Math.min(60,Math.max(0,Math.floor(Number(e.target.value)||0)))})}/></label>
    {equipment.map((item,i)=><label key={item.name}><input type="checkbox" checked={room.on[i]} onChange={e=>update({on:room.on.map((v,j)=>i===j?e.target.checked:v)})}/> {item.name} · {number(item.kw,2)} kW</label>)}</fieldset></div>
    <div className="demo-controls"><label>Scenario duration <select value={minutes} onChange={e=>duration(Number(e.target.value))}>{[15,30,60].map(n=><option key={n} value={n}>{n} min</option>)}</select></label>
    <button className="meter-toggle" disabled={!waste} onClick={()=>{setBeforeSwitch(waste);setRooms(rows=>rows.map(r=>r.students===0?{...r,on:[false,false,false]}:r));}}>Switch off empty rooms</button>
    <button className="text-action" onClick={()=>{setRooms(initial);select(1);duration(30);setBeforeSwitch(null);}}>Reset demo</button></div>
    <p aria-live="polite"><strong>{number(waste,2)} kW</strong> running in empty rooms · <strong>{number(waste*minutes/60,3)} kWh</strong> potentially avoidable over {minutes} minutes.</p>
    {beforeSwitch!==null && <p><strong>Before and after switch-off</strong> · Empty-room demand fell from {number(beforeSwitch,2)} to {number(waste,2)} kW. At these settings, the projected saving over {minutes} minutes is {number((beforeSwitch-waste)*minutes/60,3)} kWh.</p>}
    <p>This scenario assumes the rooms stay empty and the selected equipment runs continuously with no scheduled need. Occupancy and equipment settings drive this estimate. The day-ahead ML model predicts building demand separately.</p>
    <Link className="text-action" href="/forecasting">See how the forecast model performs</Link>
  </section>;
}
