// Checkpoint 02: independent additive audit; Node >=18, standard library.
// Run on pinned checkpoint branch: node analysis/checkpoint02.mjs [local-tpi.csv]
// Optional TPI CSV headers: week_ending,tpi_usd_per_million. Respect CC BY-NC 4.0 and attribution; never commit licensed raw data without permission.
// Dates are calendar labels, not synchronized intraday observations.
import {readFileSync} from "node:fs";
import {fileURLToPath} from "node:url";
import {resolve,dirname} from "node:path";
function parseCsv(s){let rows=[],r=[],v="",q=false;for(let i=0;i<s.length;i++){const c=s[i];if(q){if(c==='"'&&s[i+1]==='"'){v+='"';i++}else if(c==='"')q=false;else v+=c}else if(c==='"')q=true;else if(c===','){r.push(v);v=""}else if(c==='\n'){r.push(v);rows.push(r);r=[];v=""}else if(c!=='\r')v+=c}if(q)throw Error("unclosed quote");if(r.length||v){r.push(v);rows.push(r)}const h=rows.shift();if(new Set(h).size!==h.length)throw Error("duplicate headers");return rows.filter(a=>a.some(Boolean)).map(a=>{if(a.length!==h.length)throw Error("CSV width");return Object.fromEntries(h.map((k,i)=>[k,a[i]]))})}
function analyze(events,tok,gpu,tpi=[]){
  const month=d=>d.slice(0,7),shift=(m,k)=>{const [y,n]=m.split("-").map(Number);return new Date(Date.UTC(y,n-1+k,1)).toISOString().slice(0,7)},add=(d,k)=>new Date(Date.parse(d+"T00:00:00Z")+86400000*k).toISOString().slice(0,10),weekday=d=>new Date(d+"T00:00:00Z").getUTCDay(),monday=d=>add(d,-((weekday(d)+6)%7)),anchor=m=>monday(add(shift(m,1)+"-01",-7)),positive=x=>x!==""&&Number.isFinite(Number(x))&&Number(x)>0,pct=(a,b)=>+(100*(Number(b)/Number(a)-1)).toFixed(6);
  if(new Set(events.map(e=>e.event_id)).size!==events.length)throw Error("duplicate event_id");
  for(const e of events)if(!/^\d{4}-\d{2}-\d{2}$/.test(e.announcement_date)||!e.source_url.startsWith("https://")||e.weight_access!=="open_weights")throw Error("invalid event");
  const byMonth=new Map(),byWeek=new Map();for(const e of events){for(const [m,k] of [[byMonth,month(e.announcement_date)],[byWeek,monday(e.announcement_date)]]){if(!m.has(k))m.set(k,[]);m.get(k).push(e)}}
  const gmap=new Map();for(const x of gpu.filter(x=>x.vintage==="historical"||x.vintage==="final")){if(!positive(x.index_base100))throw Error("invalid GPU value");if(!gmap.has(x.source))gmap.set(x.source,new Map());const g=gmap.get(x.source);if(g.has(x.week_start))throw Error("duplicate GPU week");g.set(x.week_start,Number(x.index_base100))}
  const tmap=new Map();for(const x of tok.filter(x=>x.eligible_for_chain==="True"&&x.latest_source_month_incomplete!=="True")){if(!positive(x.provider_balanced_index)||!x.segment)throw Error("invalid token");const a=Number(x.input_share);if(!tmap.has(a))tmap.set(a,new Map());if(tmap.get(a).has(x.month))throw Error("duplicate token month");tmap.get(a).set(x.month,x)}
  const continuous=(g,a,b)=>{for(let d=a;d<=b;d=add(d,7))if(!g.has(d))return false;return true};
  const monthly=[];for(const [source,g] of gmap)for(const [share,t] of tmap)for(const [m,ev] of [...byMonth].sort(([a],[b])=>a.localeCompare(b))){const a=shift(m,-1),b=shift(m,1),ga=anchor(a),gb=anchor(b),ta=t.get(a),tm=t.get(m),tb=t.get(b);const gp=continuous(g,ga,gb)?pct(g.get(ga),g.get(gb)):null,tp=ta&&tm&&tb&&ta.segment===tm.segment&&ta.segment===tb.segment?pct(ta.provider_balanced_index,tb.provider_balanced_index):null;monthly.push({source,share,month:m,event_count:ev.length,event_ids:ev.map(e=>e.event_id).sort(),gpu_start:ga,gpu_end:gb,token_start:a,token_end:b,gpu_pct:gp,token_pct:tp,paired:gp!==null&&tp!==null})}
  const summarize=rows=>{const p=rows.filter(x=>x.paired),d={both_up:0,both_down:0,opposite:0,at_least_one_flat:0};for(const x of p){if(x.gpu_pct===0||x.token_pct===0)d.at_least_one_flat++;else if(x.gpu_pct>0&&x.token_pct>0)d.both_up++;else if(x.gpu_pct<0&&x.token_pct<0)d.both_down++;else d.opposite++}return {windows:rows.length,paired:p.length,events_in_paired:p.reduce((s,x)=>s+x.event_count,0),...d}};
  const monthly_summary=[...gmap.keys()].flatMap(source=>[...tmap.keys()].map(share=>({source,share,...summarize(monthly.filter(x=>x.source===source&&x.share===share))})));
  const ext=new Map();for(const x of tpi){if(weekday(x.week_ending)!==5||!positive(x.tpi_usd_per_million))throw Error("invalid TPI");const w=monday(x.week_ending);if(ext.has(w))throw Error("duplicate TPI week");ext.set(w,Number(x.tpi_usd_per_million))}
  const weekly=[];if(ext.size)for(const [source,g] of gmap)for(const h of [0,1,2,4])for(const [w,ev] of [...byWeek].sort(([a],[b])=>a.localeCompare(b))){const a=add(w,-7),b=add(w,7*h),gp=continuous(g,a,b)?pct(g.get(a),g.get(b)):null,tp=continuous(ext,a,b)?pct(ext.get(a),ext.get(b)):null;weekly.push({source,horizon_weeks:h,event_week:w,event_count:ev.length,event_ids:ev.map(e=>e.event_id).sort(),gpu_start:a,gpu_end:b,tpi_start_friday:add(a,4),tpi_end_friday:add(b,4),gpu_pct:gp,token_pct:tp,paired:gp!==null&&tp!==null})}
  const weekly_summary=ext.size?[...gmap.keys()].flatMap(source=>[0,1,2,4].map(horizon_weeks=>({source,horizon_weeks,...summarize(weekly.filter(x=>x.source===source&&x.horizon_weeks===horizon_weeks))}))):[];
  return {event_count:events.length,event_months:byMonth.size,event_weeks:byWeek.size,organizations:new Set(events.map(e=>e.organization)).size,monthly_summary,monthly,external_tpi_weekly_summary:weekly_summary,external_tpi_weekly:weekly};
}
const root=resolve(dirname(fileURLToPath(import.meta.url)),"..");
const read=p=>parseCsv(readFileSync(resolve(root,p),"utf8"));
const base=read("data/events/model_releases.csv"),extra=read("data/events/model_releases_expansion_02.csv");
const tpi=process.argv[2]?parseCsv(readFileSync(process.argv[2],"utf8")):[];
const tok=read("analysis/full_results/token_monthly_links.csv"),gpu=read("analysis/full_results/gpu_h100_series.csv");
const prior=analyze(base,tok,gpu);const p=prior.monthly_summary.find(x=>x.source==="reconstructed"&&x.share===0.75);
if(base.length===23 && (p.paired!==8||p.events_in_paired!==13))throw Error("Checkpoint 01 mismatch");
console.log(JSON.stringify(analyze(base.concat(extra),tok,gpu,tpi),null,2));
