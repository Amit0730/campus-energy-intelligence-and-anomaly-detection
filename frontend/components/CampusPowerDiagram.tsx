"use client";

import { useSyncExternalStore } from "react";
import { demandStatus, MeterSample } from "@/lib/liveDemand";
import { Building, buildingName, number } from "@/lib/energy";

const mobileQuery = "(max-width: 640px)";
function observeWidth(notify: () => void) {
  const query = window.matchMedia(mobileQuery);
  query.addEventListener("change", notify);
  return () => query.removeEventListener("change", notify);
}
const compactView = () => window.matchMedia(mobileQuery).matches;
const desktopView = () => false;

function BlockModel({ id }: { id: string }) {
  if (id === "Sports_Complex") return <g>
    <ellipse cy="-10" rx="39" ry="17" fill="#6c8d79"/>
    <ellipse cy="-15" rx="39" ry="17" fill="#d4dece"/>
    <ellipse cy="-15" rx="31" ry="12" fill="#c08967"/>
    <ellipse cy="-15" rx="24" ry="8" fill="#67a477"/>
    <path d="M-19 -17 L12 -21 L19 -14 L-12 -10 Z M-4 -19 l7 7" fill="none" stroke="#e6f0dc"/>
  </g>;
  const floors = id.includes("Hostel") ? 4 : id.includes("Dining") || id.includes("Auditorium") ? 1 : 2;
  const h = 11 + floors * 7;
  return <g>
    <path d={`M-36 -11 l37 14 33 -16 v-${h} l-33 16 -37 -14 Z`} fill="#80a59a"/>
    <path d={`M-36 -11 l37 14 v-${h} l-37 -14 Z`} fill="#bad3be"/>
    <path d={`M-36 ${-11-h} l33 -16 37 14 -33 16 Z`} fill="#e9e9d3" stroke="#809886" strokeWidth=".8"/>
    {Array.from({length:floors}, (_, floor) => <g key={floor} fill="#406e66">
      {[0,1,2,3,4].map(i=><path key={i} d={`M${-32+i*6.5} ${-15+i*2.46-floor*7} l4 1.5 v-4 l-4 -1.5 Z`}/>)}
      {[0,1,2,3].map(i=><path key={i} d={`M${5+i*7} ${-4-i*3.4-floor*7} l4 -2 v-4 l-4 2 Z`}/>)}
    </g>)}
    {id.includes("Data") && <path d={`M-18 ${-12-h} l14 -7 20 8 -14 7 Z`} fill="#557885"/>}
  </g>;
}

export function CampusPowerDiagram({buildings, readings, running}: {
  buildings: Building[];
  readings: ReadonlyMap<string, Pick<MeterSample,"active_power_kw"|"band">>;
  running: boolean;
}) {
  const compact = useSyncExternalStore(observeWidth, compactView, desktopView);
  const columns = compact ? 2 : 4;
  const cell = 186;
  const width = columns * cell;
  const center = width / 2;
  const height = 67 + Math.ceil(buildings.length / columns) * 134;
  return <section className="panel power-panel">
    <div className="panel-head"><div><h2>Campus power supply</h2>
      <p>Simulated distribution. Thicker lines show higher demand. Select a building to see its meter.</p></div></div>
    <svg className="campus-supply" viewBox={`0 0 ${width} ${height}`} role="group" aria-label="Simulated campus power distribution">
      <defs><pattern id="campus-dots" x="0" y="0" width="15" height="15" patternUnits="userSpaceOnUse"><circle cx="2" cy="2" r=".85" fill="#cfdbcc"/></pattern></defs>
      <rect width={width} height={height} fill="url(#campus-dots)"/>
      <path d={`M${center} 42 V${height-19}`} stroke="#8aa895" strokeWidth="4" fill="none"/>
      <rect x={center-67} y="12" width="134" height="32" rx="9" fill="#194c3b"/>
      <text x={center} y="33" textAnchor="middle" fill="white" fontSize="14" fontWeight="600">Campus supply</text>
      {buildings.map((b,i) => {
        const x=(i%columns+.5)*cell;
        const y=123+Math.floor(i/columns)*134;
        const kw=readings.get(b.building_id)?.active_power_kw;
        const valid=typeof kw==="number" && Number.isFinite(kw);
        const powered=valid && kw>0;
        const thickness=powered ? Math.min(8,1.5+kw/24) : 1.5;
        // Parallel lanes keep each feeder visible from the central bus to its block.
        const lane=y+55+(i%columns===0 || i%columns===columns-1 ? 4 : -4);
        const d=`M${center} ${lane} H${x+49} V${y-5} H${x+24}`;
        return <g key={b.building_id}>
          <path d={d} fill="none" stroke={powered?"#8eb69d":"#bdc7bc"} strokeWidth={thickness} strokeLinejoin="round"/>
          {powered && <path className="supply-pulse" style={{animationPlayState:running?"running":"paused"}} d={d} fill="none" stroke="#197356" strokeWidth="2" strokeDasharray="4 16" strokeLinecap="round"/>}
          <a href={`#meter-${b.building_id}`} aria-label={`View ${buildingName(b.building_id)} meter`}>
            <g transform={`translate(${x} ${y})`}>
              <rect className="block-hit" data-state={demandStatus(readings.get(b.building_id))} x="-85" y="-62" width="170" height="112" rx="12" fill="transparent"/>
              <path d="M-47 -10 l42 -21 49 19 -42 22 Z" fill="#c6d9bf"/>
              <BlockModel id={b.building_id}/>
              <text y="25" textAnchor="middle" fill="#213c30" fontSize="14" fontWeight="600">{buildingName(b.building_id)}</text>
              <text y="43" textAnchor="middle" fill="#22664d" fontSize="14">{valid ? number(kw,1)+" kW" : "Awaiting meter"}</text>
            </g>
          </a>
        </g>;
      })}
    </svg>
  </section>;
}
