"use client";

import {useState} from "react";

const fixtures = [
  {key:"lights", label:"Lights", max:8, watts:30},
  {key:"fans", label:"Fans", max:4, watts:80},
  {key:"acs", label:"AC units", max:2, watts:1800},
] as const;
const defaults = [24,0,18,0,30,0].map((students,i)=>({
  students, lights:i===5?0:8, fans:i===5?0:4, acs:[0,1,4].includes(i)?1:0
}));
type Room = typeof defaults[number];
const palette = ["#507e9a","#b2785b","#657955","#96748e","#466b79"];
function load(room:Room){
  return fixtures.reduce((total,f)=>total+room[f.key]*f.watts,0)/1000;
}

function ClassroomCamera({room,id}:{room:Room,id:number}){
  return <svg viewBox="0 0 800 445" role="img" aria-label={`Simulated camera, classroom ${id}, ${room.students} students, ${room.lights} lights, ${room.fans} fans and ${room.acs} AC units running`} style={{width:"100%",display:"block",borderRadius:12,background:"#d9d7c9"}}>
    <polygon points="0,0 800,0 635,75 165,75" fill="#d2cfbf"/>
    <polygon points="0,0 165,75 165,162 0,295" fill="#aec2bf"/>
    <polygon points="800,0 635,75 635,162 800,295" fill="#c8bba4"/>
    <rect x="165" y="75" width="470" height="88" fill="#e7dfcd"/>
    <rect x="293" y="88" width="214" height="60" rx="2" fill="#634f40"/>
    <rect x="297" y="92" width="206" height="52" fill="#254c45"/>
    <polygon points="0,295 165,162 635,162 800,295 800,445 0,445" fill="#c6b9a0"/>
    {[0,1,2].map(i=><polygon key={i} points={`${12+i*48},${45+i*12} ${51+i*48},${56+i*12} ${51+i*48},${184-i*18} ${12+i*48},${208-i*18}`} fill="#a9d0d7" stroke="#f2ead9" strokeWidth="4"/>)}
    {Array.from({length:room.lights},(_,i)=><rect key={i} x={120+(i%4)*161} y={8+Math.floor(i/4)*39} width="49" height="5" rx="2" fill="#fff6b5" stroke="#98947c"/>)}
    {Array.from({length:room.fans},(_,i)=><g key={i} transform={`translate(${180+i*145} 36)`} fill="#59655a"><ellipse rx="21" ry="3" transform="rotate(-15)"/><ellipse rx="4" ry="10" transform="rotate(-30)"/><circle r="4"/></g>)}
    {Array.from({length:room.acs},(_,i)=><g key={i} transform={`translate(${194+i*348} 92)`}><rect width="58" height="17" rx="4" fill="#faf9ed" stroke="#78867c"/><path d="M6 12h45" stroke="#687b71"/><circle cx="52" cy="6" r="2" fill="#36ab81"/></g>)}
    {Array.from({length:60},(_,i)=>{
      const row=Math.floor(i/10),col=i%10;
      const spacing=43+row*6;
      return <g key={i} transform={`translate(${400+(col-4.5)*spacing+(col<5?-6:6)} ${171+row*31+row*row*2.4}) scale(${.65+row*.095})`}>
        <path d="M-18 8v10m36-10v10" stroke="#5d625b" strokeWidth="3"/>
        <rect x="-21" y="-1" width="42" height="10" rx="2" fill="#966748"/>
        <rect x="-12" y="12" width="24" height="10" rx="3" fill="#667970"/>
        {i<room.students && <g data-student={i+1}><path d="M-11 18v-5q0-12 11-12t11 12v5" fill={palette[(i+id)%5]}/><circle cy="-3" r="6.5" fill={i%3===0?"#996c50":"#c09272"}/><path d="M-6 -3q-2-10 6-10t6 10q-5 3-12 0" fill="#403732"/></g>}
      </g>;
    })}
    <rect width="800" height="445" fill="#263238" opacity={(8-room.lights)*.025}/>
  </svg>;
}

export function AcademicRooms({children}:{children:React.ReactNode}){
  const [rooms,setRooms]=useState(defaults);
  const [index,select]=useState(0);
  const room=rooms[index], id=101+index;
  function change(key:keyof Room,raw:string,max:number){
    const value=Math.max(0,Math.min(max,Math.trunc(Number(raw)||0)));
    setRooms(old=>old.map((r,i)=>i===index?{...r,[key]:value}:r));
  }
  return <section className="panel admission-rooms" id="academic-cameras">
    <div className="panel-head"><div><h2>Academic Block 1 classrooms</h2><p>Choose a room to view its simulated camera and adjust occupancy or running equipment.</p></div></div>
    <div className="room-plan">{rooms.map((r,i)=><button key={i} aria-pressed={index===i} data-waste={!r.students && load(r)>0} onClick={()=>select(i)}><strong>Classroom {101+i}</strong><span>{r.students} students · {load(r).toFixed(2)} kW</span></button>)}</div>
    <div className="room-layout" style={{marginTop:16}}>
      <figure style={{margin:0,minWidth:0}}><ClassroomCamera room={room} id={id}/><figcaption>Simulated camera · Room {id} · Rear view</figcaption></figure>
      <fieldset><legend>Classroom {id}</legend><label>Students present (0–60) <input type="number" min="0" max="60" value={room.students} onChange={e=>change("students",e.target.value,60)}/></label>
      {fixtures.map(f=><label key={f.key}>{f.label} running (0–{f.max}) <input type="number" min="0" max={f.max} value={room[f.key]} onChange={e=>change(f.key,e.target.value,f.max)}/></label>)}
      <strong>{load(room).toFixed(2)} kW equipment demand</strong>
      {!room.students && load(room)>0 && <small>Equipment is running in an empty room.</small>}{children}</fieldset>
    </div>
  </section>;
}
