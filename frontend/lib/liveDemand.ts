import referenceData from "./demand-data/references.json";

export type DemandBand = {expected:number; lower:number; upper:number};
export type MeterSample = {
  building_id:string; data_source:string; timestamp:string;
  voltage_v:number|null; current_a:number|null; active_power_kw:number|null;
  band?:DemandBand;
};
type Profile = {center:number[];radius:number[]};
const profiles:Record<string,Record<string,Profile>>=referenceData.profiles;

export function demandBand(building:string,timestamp:string,source:string):DemandBand|undefined {
  const utc=/Z$|[+-]\d\d:\d\d$/.test(timestamp)?timestamp:timestamp+"Z";
  const date=new Date(utc);
  const profile=profiles[source]?.[building];
  if(!profile || !Number.isFinite(date.getTime())) return;
  if(source==="replay_historical" && date.getTime()<Date.parse(referenceData.replayStart+"Z")) return;
  const weekend=date.getUTCDay()===0 || date.getUTCDay()===6;
  const slot=(weekend?24:0)+date.getUTCHours();
  const expected=profile.center[48*date.getUTCMonth()+slot], radius=profile.radius[slot];
  return {expected,lower:Math.max(0,expected-radius),upper:expected+radius};
}

export function demandStatus(sample?:Pick<MeterSample,"band"|"active_power_kw">) {
  const value=sample?.active_power_kw, band=sample?.band;
  if(!band || typeof value!=="number" || !Number.isFinite(value)) return undefined;
  return value>band.upper?"Above expected":value<band.lower?"Below expected":"Within range";
}

export const libraryId="Central_Library";
export const demoStorageKey="campus-nexus.after-hours.v1";
const origin=Date.UTC(2026,0,6,1);
const intervalMinutes=10;
// Ten-minute interval means: normal, rising, peak, falling, recovered.
const spikeShape=[0,.55,1,.75,0,0];
export const lastDemoStep=spikeShape.length-1;

export function demoSample(building:string,step:number):MeterSample {
  const timestamp=new Date(origin+step*intervalMinutes*60000).toISOString();
  const band=demandBand(building,timestamp,"simulated_iot");
  if(!band) throw Error("Missing simulated demand profile for "+building);
  const amplitude=Math.max(18,3*(band.upper-band.expected));
  const kw=band.expected+(building===libraryId?spikeShape[step]*amplitude:0);
  const voltage=415, pf=.95;
  return {building_id:building,data_source:"after_hours_demo",timestamp,active_power_kw:kw,
    voltage_v:voltage,current_a:1000*kw/(Math.sqrt(3)*voltage*pf),band};
}

export function demoEvidence(step:number) {
  const samples=Array.from({length:step+1},(_,i)=>demoSample(libraryId,i));
  const high=samples.filter(s=>demandStatus(s)==="Above expected");
  const last=high.at(-1);
  if(!last) return undefined;
  return {start:high[0].timestamp,end:new Date(Date.parse(last.timestamp)+intervalMinutes*60000).toISOString(),
    minutes:high.length*intervalMinutes,peak:Math.max(...high.map(s=>s.active_power_kw!)),
    expected:last.band!.expected,upper:last.band!.upper,
    extra:high.reduce((sum,s)=>sum+(s.active_power_kw!-s.band!.expected)*intervalMinutes/60,0),
    recovered:demandStatus(samples[samples.length-1])!=="Above expected"};
}

export function hasDemoProfile(building:string) {
  return Object.hasOwn(profiles.simulated_iot,building);
}

export function readDemoStep(param:string|null=null):number|null {
  try {
    const value=param??sessionStorage.getItem(demoStorageKey);
    if(value===null || !/^\d+$/.test(value)) return null;
    const step=Number(value);
    return step<=lastDemoStep?step:null;
  } catch {return null;}
}
