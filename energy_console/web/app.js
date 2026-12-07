const el = id => document.getElementById(id);
const safe = value => String(value ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const friendly = id => safe(String(id ?? '').replaceAll('_',' '));
const n = (value, digits=1) => Number(value).toLocaleString('en-IN',{maximumFractionDigits:digits});
const date = value => new Date(value.slice(0,10)+'T00:00:00').toLocaleDateString('en-GB',{day:'numeric',month:'short',year:'numeric'});
const stamp = value => date(value)+' · '+value.slice(11,16);
const views = {overview:'Overview',incidents:'Incidents',forecast:'Forecasting',data:'Data & telemetry',meter:'Meter onboarding',evidence:'Research & evidence'};
const state = {building:'all', days:14, portfolio:null, status:'All statuses'};
let sequence = 0;
async function api(path, options) {
  const res = await fetch('/api/'+path, options);
  const json = await res.json();
  if (!res.ok) throw Error(typeof json.detail==='string'?json.detail:'Check the supplied values and try again.');
  return json;
}
function mast(title, subtitle, action='') {
  return '<section class="mast"><div><h1>'+title+'</h1><p>'+subtitle+'</p></div>'+action+'</section>';
}
function metric(label,value,detail) {
  return '<div class="tile"><span>'+label+'</span><strong>'+value+'</strong><small>'+detail+'</small></div>';
}
function table(headers,rows) {
  return '<div class="table-wrap"><table><thead><tr>'+headers.map(h=>'<th scope="col">'+h+'</th>').join('')+'</tr></thead><tbody>'+rows.map(r=>'<tr>'+r.map(v=>'<td>'+v+'</td>').join('')+'</tr>').join('')+'</tbody></table></div>';
}
function option(value,label,current) {
  return '<option value="'+safe(value)+'" '+(String(value)===String(current)?'selected':'')+'>'+label+'</option>';
}
function filters(p) {
  return '<div class="filters"><label><span class="sr">Facility</span><select id="facility">'+option('all','All buildings',state.building)+p.buildings.map(b=>option(b,friendly(b),state.building)).join('')+'</select></label><label><span class="sr">Period</span><select id="period">'+[7,14,30,90].map(d=>option(d,'Last '+d+' days',state.days)).join('')+'</select></label></div>';
}
function chart(id, rows, unit='kWh', series=null) {
  const canvas=el(id);
  const lines = series || [['total_power_kwh','#233e54',[]],['expected','#00866b',[6,4]]];
  const draw=()=>{
    const width=canvas.clientWidth, height=canvas.clientHeight;
    if(!width || !height || !rows.length) return;
    const ratio=window.devicePixelRatio||1;
    canvas.width=width*ratio; canvas.height=height*ratio;
    const c=canvas.getContext('2d'); c.scale(ratio,ratio);
    const left=55, top=19, right=13, bottom=27;
    const keys=lines.map(l=>l[0]);
    const all=rows.flatMap(r=>[...keys.map(k=>r[k]),r.high]).filter(Number.isFinite);
    const step=10**Math.floor(Math.log10(Math.max(...all,1)/4));
    const tick=Math.max(step,Math.ceil(Math.max(...all,1)/(step*4))*step);
    const x=i=>left+i*(width-left-right)/Math.max(1,rows.length-1);
    const y=v=>height-bottom-v*(height-top-bottom)/(tick*4);
    c.font='11px Inter, system-ui';c.textAlign='right';c.fillStyle='#526772';c.strokeStyle='#e5eded';
    for(let i=0;i<=4;i++){
      const py=y(tick*i);c.beginPath();c.moveTo(left,py);c.lineTo(width-right,py);c.stroke();
      c.fillText(n(tick*i,0),left-9,py+4);
    }
    c.textAlign='left';c.fillText(unit,0,11);
    if(Number.isFinite(rows[0].high)){
      c.beginPath();rows.forEach((r,i)=>i?c.lineTo(x(i),y(r.high)):c.moveTo(x(i),y(r.high)));
      for(let i=rows.length-1;i>=0;i--)c.lineTo(x(i),y(rows[i].low));
      c.closePath();c.fillStyle='#dff4ea';c.fill();
    }
    for(const [key,color,dash] of lines){
      if(!Number.isFinite(rows[0][key])) continue;
      c.beginPath();c.setLineDash(dash);c.strokeStyle=color;c.lineWidth=2.3;
      rows.forEach((r,i)=>i?c.lineTo(x(i),y(r[key])):c.moveTo(x(i),y(r[key])));c.stroke();
    }
    c.fillStyle='#526772';
    const labels=Math.min(width<460?4:6,rows.length);
    for(let j=0;j<labels;j++){
      const i=Math.round(j*(rows.length-1)/Math.max(1,labels-1));
      const t=rows[i].timestamp;
      const label=rows[0].timestamp.slice(0,10)===rows.at(-1).timestamp.slice(0,10)?t.slice(11,16):t.slice(5,10);
      c.textAlign=j===0?'left':j===labels-1?'right':'center';
      c.fillText(label,x(i),height-7);
    }
  };
  new ResizeObserver(draw).observe(canvas);
  draw();
}
const canvas = (id, label)=>'<canvas class="chart" id="'+id+'" role="img" aria-label="'+label+'"></canvas>';
const legend = '<div class="legend"><span><i style="background:#233e54"></i>Actual</span><span><i></i>Forecast</span></div>';
function overview(p) {
  const active=p.incidents.filter(e=>e.status==='Open');
  const total=p.daily.reduce((a,d)=>a+d.expected,0);
  el('view').innerHTML=mast('Campus overview','Review electricity demand, rooftop solar offset, building intensity, and prioritize unexpected usage.',filters(p))+
    '<div class="stats">'+metric('Electricity use',n(p.usage/1000)+' MWh',date(p.start)+' – '+date(p.end))+
    metric('Rooftop solar PV',n((p.solar_total||0)/1000)+' MWh','Offset '+n(100*(p.solar_total||0)/Math.max(p.usage,1))+'% of gross load')+
    metric('Open incidents',n(p.open,0),'Awaiting a first review')+
    metric('Highest building hour',n(p.peak,0)+' kWh',friendly(p.peak_building))+'</div>'+
    '<div class="cols"><section class="panel"><div class="panel-title"><div><h2>Daily electricity</h2><p>Metered comparison vs. day-ahead baseline ('+n(total/1000)+' MWh)</p></div>'+legend+'</div>'+
    canvas('usage','Daily actual and forecast electricity')+'</section><section class="panel"><div class="panel-title"><h2>Priority queue</h2><a href="#incidents">View all</a></div>'+
    (active.slice(0,3).map(e=>'<button class="queue-item" data-case="'+safe(e.event_id)+'"><span class="diff">'+n(e.difference)+' kWh</span><strong>'+friendly(e.building)+'</strong><small>'+stamp(e.start)+'</small></button>').join('')||'<p>No open incidents in this scope.</p>')+
    (p.demo?'<button class="btn" data-case="'+safe(p.demo)+'">Open overnight case study</button>':'')+'</section></div>'+
    '<section class="panel"><div class="panel-title"><div><h2>Building comparison</h2><p>Electricity intensity, solar PV, and average power factor across '+p.portfolio.length+' facilities</p></div></div>'+
    table(['Facility','Energy (kWh)','Solar (kWh)','Net Grid (kWh)','Intensity (kWh/m²)','Avg PF','Flagged hours'],p.portfolio.map(b=>[friendly(b.building_id),n(b.energy,0),n(b.solar||0,0),n(b.net_grid||b.energy,0),n(b.intensity,3),n(b.avg_pf||0.95,3),n(b.alerts,0)]))+'</section>';
  chart('usage',p.daily);
}
function incidents(p) {
  const choices=['All statuses','Open','Investigating','Expected activity','Resolved'];
  el('view').innerHTML=mast('Incident desk','Review flagged meter readings and record what the facilities team should check.',filters(p))+
    '<section class="panel"><div class="panel-title"><h2>Investigations</h2><label><span class="sr">Review status</span><select id="status">'+choices.map(s=>option(s,s,state.status)).join('')+'</select></label></div><div id="queue"></div></section>';
  el('status').onchange=e=>{state.status=e.target.value;fillQueue(p);};
  fillQueue(p);
}
function fillQueue(p) {
  const matches=p.incidents.filter(e=>state.status==='All statuses'||e.status===state.status);
  el('queue').innerHTML=matches.length?table(['Facility','First flagged','Duration','Difference','Review',''],matches.map(e=>[friendly(e.building),stamp(e.start),n(e.hours,0)+' h',n(e.difference)+' kWh','<span class="pill">'+safe(e.status)+'</span>','<button class="btn" data-case="'+safe(e.event_id)+'">Investigate</button>'])):'<p class="empty">No incidents match these filters.</p>';
}
async function openCase(key) {
  const dialog=el('case');
  if(!dialog.open) dialog.showModal();
  el('caseContent').innerHTML='<button class="btn" data-close>Close</button><p>Loading investigation…</p>';
  try{
    const d=await api('incident?id='+encodeURIComponent(key)), e=d.event;
    el('caseContent').innerHTML='<div class="panel-title"><div><h2>'+friendly(e.building)+'</h2><p>'+stamp(e.start)+' · '+e.hours+' flagged hour(s)</p></div><button class="btn" data-close>Close</button></div>'+
    '<div class="stats">'+metric('Actual',n(e.actual)+' kWh','Flagged hours')+metric('Expected',n(e.expected)+' kWh','Day-ahead forecast')+metric('Difference',n(e.difference)+' kWh','Actual minus forecast')+metric('Occupancy',n(100*e.occupancy)+'%','Simulated average')+'</div>'+canvas('caseChart','Actual and forecast readings near the incident')+
    '<h3>Suggested inspection</h3><p>'+safe(d.action)+'</p><label>Rate (₹/kWh)<input id="tariff" type="number" min="0" max="1000" step=".1" value="8.5"></label><p id="cost"></p>'+
    '<form id="review" class="review"><label>Review status<select id="decision">'+['Open','Investigating','Expected activity','Resolved'].map(s=>option(s,s,d.status)).join('')+'</select></label><label>Inspection note<textarea id="note" maxlength="2000">'+safe(d.note)+'</textarea></label><div class="actions"><button class="btn primary">Save review</button><a class="btn" id="report">Download saved report</a></div><div id="reviewStatus" role="status"></div></form>';
    chart('caseChart',d.readings);
    const price=()=>{const rate=el('tariff').valueAsNumber;const valid=Number.isFinite(rate)&&rate>=0&&rate<=1000;
      el('cost').textContent=valid?'Estimated excess cost ₹'+n(Math.max(0,e.difference)*rate,2):'Enter a rate between 0 and 1,000.';
      if(valid)el('report').href='/api/report?id='+encodeURIComponent(key)+'&tariff='+rate;else el('report').removeAttribute('href');};
    el('tariff').oninput=price;price();
    el('review').onsubmit=async event=>{
      event.preventDefault();const b=event.submitter;b.disabled=true;
      try{await api('incident',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({id:key,status:el('decision').value,note:el('note').value,revision:d.revision})});d.revision++;el('reviewStatus').textContent='Review saved.';await render(false);}
      catch(error){el('reviewStatus').textContent=error.message;}finally{b.disabled=false;}
    };
  }catch(error){el('caseContent').innerHTML='<button class="btn" data-close>Close</button><p class="error">'+safe(error.message)+'</p>';}
}
function forecastView(p) {
  el('view').innerHTML=mast('Day-ahead forecasting','Predict the 24 hours following the end of the simulated meter history.')+
    '<section class="panel stack"><div class="actions"><label>Facility<select id="predictBuilding">'+p.buildings.map(b=>option(b,friendly(b),state.building)).join('')+'</select></label></div><div><button class="btn primary" id="predict">Generate forecast</button></div><div id="result"></div></section>';
  el('predict').onclick=async()=>{
    const b=el('predict');b.disabled=true;el('result').textContent='Running the trained forecast…';
    try{const f=await api('forecast?building='+encodeURIComponent(el('predictBuilding').value));if(el('result'))displayForecast(f);}
    catch(error){if(el('result'))el('result').textContent=error.message;}finally{b.disabled=false;}
  };
}
function displayForecast(f){
  const peak=f.forecast.reduce((a,b)=>a.expected>b.expected?a:b);
  const total=f.forecast.reduce((a,b)=>a+b.expected,0);
  el('result').innerHTML='<div class="stats">'+metric('Forecast day',date(peak.timestamp),safe(f.model||'XGBoost'))+metric('Expected energy',n(total)+' kWh','Total over 24 hours')+metric('Peak hour',peak.timestamp.slice(11,16),n(peak.expected)+' kWh')+'</div>'+
  (f.coverage===undefined?'':'<p>Shaded range targets 80% coverage. In this building’s test data, '+n(100*f.coverage)+'% of actual readings fell inside.</p>')+canvas('forward','Predicted hourly electricity for the next day')+
  '<details><summary>Hourly forecast values</summary>'+table(['Hour','Expected kWh'],f.forecast.map(r=>[r.timestamp.slice(11,16),n(r.expected,2)]))+'</details>';
  chart('forward',f.forecast);
}
async function dataView(current) {
  el('view').innerHTML=mast('Data & telemetry','Explore solar PV offset, ToU utility billing, power quality, facility asset metadata, and quality audits.')+'<section class="panel">Loading telemetry…</section>';
  const t = await api('telemetry?building='+encodeURIComponent(state.building)+'&days='+Math.max(30, state.days));
  if (current !== sequence) return;
  const fBar='<div class="filters"><label><span class="sr">Facility</span><select id="facility">'+option('all','All buildings',state.building)+t.buildings.map(b=>option(b,friendly(b),state.building)).join('')+'</select></label><label><span class="sr">Period</span><select id="period">'+[30,90,365,730].map(d=>option(d,'Last '+d+' days',Math.max(30,state.days))).join('')+'</select></label></div>';
  el('view').innerHTML=mast('Data & telemetry','Explore solar PV offset, ToU utility billing, power quality, facility asset metadata, and quality audits.',fBar)+
    '<div class="stats">'+metric('Telemetry rows',n(t.row_count,0),t.column_count+' columns per record')+
    metric('Rooftop solar PV',n(t.total_solar_kwh/1000)+' MWh','Reduces gross utility draw')+
    metric('Average power factor',n(t.avg_pf,3),'Target >= 0.850')+
    metric('CMD breach hours',n(t.cmd_breaches,0),'Apparent kVA > limit')+'</div>'+
    '<section class="panel"><div class="panel-title"><div><h2>Gross Load vs. Solar PV vs. Net Grid Import</h2><p>Daily portfolio telemetry</p></div><div class="legend"><span><i style="background:#233e54"></i>Gross</span><span><i style="background:#d97706"></i>Solar PV</span><span><i style="background:#00866b"></i>Net Grid</span></div></div>'+canvas('solarChart','Daily gross, solar, and net grid load')+'</section>'+
    '<section class="panel"><h2>Monthly Time-of-Use Utility Billing &amp; Demand Penalties</h2>'+table(['Month','Gross (MWh)','Solar (MWh)','Net Grid (MWh)','Net Energy (₹)','CMD Penalty (₹)','Solar Savings (₹)','Total Bill (₹)'],t.monthly_billing.map(r=>[safe(r.year_month),n(r.gross_kwh/1000),n(r.solar_kwh/1000),n(r.net_grid_kwh/1000),n(r.net_cost_inr,0),n(r.demand_penalty_inr,0),n(r.solar_savings_inr,0),n(r.total_bill_inr,0)]))+'</section>'+
    '<section class="panel"><h2>Facility Asset &amp; Electrical Registry</h2>'+table(['Facility','Type','Zone','Area (m²)','Connected (kW)','Chiller (TR)','Solar (kWp)','CMD Limit (kVA)','ECBC EUI'],t.metadata.map(m=>[safe(m.building_name),safe(m.building_type),safe(m.zone_label),n(m.area_sqm,0),n(m.connected_load_kw,0),n(m.chiller_tons,0),n(m.rooftop_solar_kwp,0),n(m.cmd_limit_kva,0),n(m.ecbc_target_eui,0)]))+'</section>'+
    '<section class="panel"><h2>Dataset Quality &amp; Completeness Audit</h2>'+table(['Building','Records','Completeness %','Missing','Avg PF','Low PF Hrs','CMD Breaches','Solar Offset %'],t.quality.map(q=>[safe(q.Building),n(q.Records,0),n(q['Completeness (%)'],2),n(q['Missing Values'],0),n(q['Avg Power Factor'],3),n(q['Low PF Hours (<0.85)'],0),n(q['CMD Breach Hours'],0),n(q['Avg Solar Offset (%)'],1)]))+'</section>'+
    '<section class="panel"><h2>Academic Calendar &amp; Operational Events</h2>'+table(['Start','End','Event','Category','Expected Impact'],t.events.map(ev=>[safe(ev.start_date),safe(ev.end_date),safe(ev.event_name),safe(ev.category),safe(ev.expected_load_impact)]))+'</section>';
  chart('solarChart', t.daily, 'kWh', [['total_power_kwh','#233e54',[]],['solar_generation_kwh','#d97706',[]],['net_grid_kwh','#00866b',[6,4]]]);
  if(el('facility'))el('facility').onchange=e=>{state.building=e.target.value;render(false);};
  if(el('period'))el('period').onchange=e=>{state.days=Number(e.target.value);render(false);};
}
function meterView(){
  el('view').innerHTML=mast('Bring your own meter','Train and test a forecasting model on an hourly electricity CSV.')+
  '<section class="panel stack"><h2>Upload hourly readings</h2><p>Use columns <code>timestamp</code> and <code>kwh</code>. Provide at least 35 complete days with no duplicate or missing hours. Use UTC timestamps or include an offset. Your readings are processed in memory.</p><form id="meterForm" class="stack"><label>Hourly meter CSV<input type="file" id="csv" accept=".csv,text/csv" required></label><div><button class="btn primary">Train and forecast</button></div></form><div id="result"></div></section>';
  el('meterForm').onsubmit=async e=>{
    e.preventDefault();const b=e.submitter;b.disabled=true;
    el('result').textContent='Training XGBoost and comparing it with yesterday’s readings…';
    try{const f=await api('meter',{method:'POST',body:el('csv').files[0],headers:{'Content-Type':'text/csv'}});
      if(!el('meterForm'))return;displayForecast(f);
      el('result').insertAdjacentHTML('afterbegin','<h3>Measured holdout results</h3><p>'+f.test_hours+' hours · '+date(f.test_start)+' to '+date(f.test_end)+' · lower is better</p>'+scoreTable(f.scores));}
    catch(error){if(el('meterForm'))el('result').textContent=error.message;}finally{b.disabled=false;}
  };
}
function scoreTable(scores){
  return table(['Method','MAE (kWh)','RMSE (kWh)'],Object.entries(scores).map(([m,r])=>[safe(m),n(r.MAE,3),n(r.RMSE,3)]));
}
async function evidenceView(current){
  el('view').innerHTML=mast('Research & evidence','Approaches for deciding when to inspect, forecast or compare across synthetic and real BDG2 buildings.')+
    '<section class="panel" id="research"></section><section class="panel" id="bench">Loading experimental results…</section><section class="panel"><div class="panel-title"><h2>Detector trade-offs</h2><label>Sensitivity<select id="sensitivity"><option>Standard</option><option>Sensitive</option><option>Conservative</option></select></label></div><div id="detectors"></div></section>';
  const methods=await (await fetch('/methods.json')).json();
  if(current!==sequence)return;
  el('research').innerHTML=methods.map(m=>'<article class="method"><h3>'+safe(m.title)+'</h3><p>'+safe(m.text)+' <a href="'+safe(m.url)+'" target="_blank" rel="noopener">'+safe(m.source)+'</a></p></article>').join('');
  const load=async()=>{
    const data=await api('evidence?sensitivity='+encodeURIComponent(el('sensitivity').value));
    if(current!==sequence)return;
    const {experiment:s, measured:r, bdg2_campus:b2}=data;
    const b2Html = b2 ? '<h2>Real BDG2 Multi-Building Campus ('+safe(b2.site_id)+', 8 Buildings)</h2><p>'+n(b2.num_records_total,0)+' hourly records (2016–2017) · '+n(b2.num_test_records,0)+' test hours in 2017 · Best: '+safe(b2.best_model)+'</p>'+table(['Model','Test R²','RMSE (kWh)','MAE (kWh)','MAPE %'],b2.model_comparison.map(row=>[safe(row.Model),n(row['Test R2'],4),n(row['Test RMSE (kWh)'],2),n(row['Test MAE (kWh)'],2),n(row['Test MAPE (%)'],2)])) : '';
    el('bench').innerHTML='<h2>Simulated campus forecast (8 Buildings)</h2><p>Models selected on earlier validation dates. Test period '+s.dates.Test.join(' to ')+' · '+n(s.counts.Test,0)+' building-hours.</p>'+scoreTable(s.test)+
      b2Html+'<h2>Single measured education meter (BDG2 Panther)</h2><p>'+safe(r.building)+' · '+n(r.test_hours,0)+' test hours in '+r.test_year+'.</p>'+scoreTable(r.scores)+
      '<details><summary>Feature removal experiment</summary>'+scoreTable(s.ablation)+'</details>';
    el('detectors').innerHTML='<p>Hourly scores against injected faults in the simulated test set.</p>'+table(['Detector','Precision','Recall','False alarms','Missed'],Object.entries(data.detectors).map(([m,r])=>[safe(m),n(100*r.Precision)+'%',n(100*r.Recall)+'%',r['False alarms'],r.Missed]));
  };
  el('sensitivity').onchange=()=>load().catch(error=>{if(el('detectors'))el('detectors').textContent=error.message;});
  await load();
}
async function render(moveFocus=true){
  const current=++sequence;
  const page=Object.hasOwn(views,location.hash.slice(1))?location.hash.slice(1):'overview';
  el('crumb').textContent=views[page];
  document.querySelectorAll('nav a').forEach(a=>a.hash==='#'+page?a.setAttribute('aria-current','page'):a.removeAttribute('aria-current'));
  try{
    if(page==='meter'){meterView();return;}
    if(page==='data'){await dataView(current);return;}
    if(page==='evidence'){await evidenceView(current);return;}
    const p=await api('overview?days='+state.days+'&building='+encodeURIComponent(state.building));
    if(current!==sequence)return;
    state.portfolio=p;
    ({overview,incidents,forecast:forecastView})[page](p);
    if(el('facility'))el('facility').onchange=e=>{state.building=e.target.value;render(false);};
    if(el('period'))el('period').onchange=e=>{state.days=Number(e.target.value);render(false);};
    if(moveFocus)el('view').focus({preventScroll:true});
  }catch(error){if(current===sequence)el('view').innerHTML='<p class="error">'+safe(error.message)+'</p>';}
}
document.addEventListener('click', e=>{const btn=e.target.closest('[data-case],[data-close]');if(!btn)return;if(btn.hasAttribute('data-close'))el('case').close();else openCase(btn.dataset.case);});
window.addEventListener('hashchange',()=>render());
render(false);
