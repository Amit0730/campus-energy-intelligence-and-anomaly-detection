import {NextRequest, NextResponse} from "next/server";
import snapshot from "@/lib/demand-data/public-demo.json";
import {demandBand} from "@/lib/liveDemand";

type Context = {params: Promise<{resource: string[]}>};
const demo = process.env.VERCEL === "1" && !process.env.NEXUS_API_URL && !process.env.NEXT_PUBLIC_API_URL;
const reply = (data: unknown) => data === undefined
  ? NextResponse.json({detail:"Demo data unavailable for this request."},{status:404})
  : NextResponse.json(data,{headers:{"Cache-Control":"no-store"}});
function lookup<T>(items: Record<string,T>, key: string) {
  return Object.hasOwn(items,key) ? items[key] : undefined;
}

export async function GET(request: NextRequest, context: Context) {
  if (!demo) return reply(undefined);
  const route = (await context.params).resource.join("/");
  const params = request.nextUrl.searchParams;
  const source = params.get("dataset") ?? "synthetic";
  const rawDays = Number(params.get("days") ?? "60");
  const days = Number.isInteger(rawDays) && rawDays > 0 ? Math.min(rawDays,60) : 60;
  switch (route) {
    case "analytics/overview": {
      const overview = lookup(snapshot.overview,source);
      return reply(overview && {...overview,daily_series:overview.daily_series.slice(-days)});
    }
    case "analytics/daily": {
      const site = lookup(snapshot.daily,source);
      const result = site && lookup(site,params.get("building_id") ?? "all");
      return reply(result && {...result,series:result.series.slice(-days)});
    }
    case "buildings": return reply(snapshot.buildings);
    case "incidents": return reply(snapshot.incidents);
    case "ml/benchmarks": return reply(snapshot.benchmarks);
    case "telemetry/live": {
      // Each poll advances the virtual clock independently of server instance lifetime.
      const tick = Math.floor(Date.now()/3000);
      const timestamp = new Date(Date.UTC(2026,0,6) + tick%168*3600000).toISOString();
      const readings = snapshot.buildings.flatMap((b,i)=>{
        const band = demandBand(b.building_id,timestamp,"simulated_iot");
        if (!band) return [];
        const power = Math.max(0,band.expected + (band.upper-band.expected)*.45*Math.sin(tick*.73+i));
        const voltage_v = 415+2*Math.sin(tick*.31+i);
        return [{building_id:b.building_id,timestamp,data_source:"simulated_iot",
          active_power_kw:power,voltage_v,current_a:power*1000/(Math.sqrt(3)*voltage_v*.95)}];
      });
      return reply({stream_mode:"simulated_iot",readings});
    }
    default: return reply(undefined);
  }
}

export async function POST(request: NextRequest, context: Context) {
  if (!demo || (await context.params).resource.join("/") !== "ml/forecast") return reply(undefined);
  const body = await request.json().catch(()=>null);
  const forecast = typeof body?.building_id === "string" ? lookup(snapshot.forecast,body.building_id) : undefined;
  return reply(forecast && {...forecast,saved_demo:true});
}
