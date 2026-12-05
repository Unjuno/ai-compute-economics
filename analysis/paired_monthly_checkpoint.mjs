// Checkpoint 01 — paired calendar-month price-index reactions, 2026-12-05 JST.
// Input baseline commit: 739236808d8790489aba062da30889b3abda4e5e.
// Python pipeline remains unchanged; this independent audit uses Node.js >=18, built-ins only.
// Usage from repository root: node analysis/paired_monthly_checkpoint.mjs
// Output: JSON rows and summary on stdout; no input files are changed.
// Returns use preceding/following calendar months, not daily causal effects.
// GPU endpoint is the last Monday whose entire week is inside the month.
// No interpolation, no provisional GPU weeks, no incomplete token months, no chain-segment crossing.
// Token series is the internal provider-balanced 75% input scenario, not an external TPI.
// Multiple releases in a month share one observation. Adjacent windows can overlap.
// Frozen input blob SHAs: analysis/full_results/token_monthly_links.csv=9a689a7a7d3b488252ad84d9664bf90f6ecb7f31; analysis/full_results/gpu_h100_series.csv=084cc806abd2480fe9d230f8940ad1a6e67b7e55; data/events/model_releases.csv=40425e2e60a28566cfa71e4cbfcabbbff7e49b6f
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { resolve, dirname } from "node:path";

function parseCsv(s){
  let rows=[],row=[],v="",q=false;
  for(let i=0;i<s.length;i++){let c=s[i];if(q){if(c==='"'&&s[i+1]==='"'){v+='"';i++}else if(c==='"')q=false;else v+=c}else if(c==='"')q=true;else if(c===','){row.push(v);v=""}else if(c==='\n'){row.push(v);rows.push(row);row=[];v=""}else if(c!=='\r')v+=c}
  if(q)throw Error("Unclosed CSV quote");
  if(row.length||v){row.push(v);rows.push(row)}
  const header=rows.shift();if(!header||new Set(header).size!==header.length)throw Error("Invalid CSV header");
  return rows.filter(x=>x.some(Boolean)).map(x=>{if(x.length!==header.length)throw Error("CSV width mismatch");return Object.fromEntries(header.map((k,i)=>[k,x[i]]))});
}

function pairedMonthly(tok,gpu,events){
  const mo=d=>d.slice(0,7);
  const shift=(m,k)=>{const [y,n]=m.split("-").map(Number);return new Date(Date.UTC(y,n-1+k,1)).toISOString().slice(0,7)};
  const add=(d,k)=>new Date(Date.parse(d+"T00:00:00Z")+k*86400000).toISOString().slice(0,10);
  const anchor=m=>{const last=add(shift(m,1)+"-01",-1);let d=add(last,-6);while(new Date(d+"T00:00:00Z").getUTCDay()!==1)d=add(d,-1);return d};
  const positive=v=>v!==""&&Number.isFinite(Number(v))&&Number(v)>0;
  const pct=(a,b)=>+(100*(Number(b)/Number(a)-1)).toFixed(6);
  const token=new Map();
  for(const x of tok.filter(x=>Number(x.input_share)===0.75&&x.eligible_for_chain==="True"&&x.latest_source_month_incomplete!=="True")){
    if(!positive(x.provider_balanced_index)||!x.segment||token.has(x.month))throw Error("Invalid or duplicate token index");token.set(x.month,x);
  }
  if(new Set(events.map(e=>e.event_id)).size!==events.length)throw Error("Duplicate event ID");
  const series=new Map();
  for(const x of gpu.filter(x=>x.vintage!=="provisional")){
    if(!positive(x.index_base100)||!["historical","final"].includes(x.vintage))throw Error("Invalid GPU index");
    if(!series.has(x.source))series.set(x.source,new Map());const g=series.get(x.source);if(g.has(x.week_start))throw Error("Duplicate GPU week");g.set(x.week_start,x);
  }
  const months=[...new Set(events.map(x=>mo(x.announcement_date)))].sort(),rows=[];
  for(const [source,g] of [...series].sort(([a],[b])=>a.localeCompare(b))){
    for(const m of months){
      const a=shift(m,-1),b=shift(m,1),ev=events.filter(e=>mo(e.announcement_date)===m);
      const ga=anchor(a),gb=anchor(b),ta=token.get(a),tm=token.get(m),tb=token.get(b);
      let complete=true;for(let d=ga;d<=gb;d=add(d,7))if(!g.has(d)){complete=false;break}
      const tv=!!(ta&&tm&&tb&&ta.segment===tm.segment&&ta.segment===tb.segment);
      const gp=complete?pct(g.get(ga).index_base100,g.get(gb).index_base100):null;
      const tp=tv?pct(ta.provider_balanced_index,tb.provider_balanced_index):null;
      rows.push({source,event_month:m,event_count:ev.length,event_ids:ev.map(e=>e.event_id).join(";"),models:ev.map(e=>e.model).join("; "),gpu_start:ga,gpu_end:gb,token_start:a,token_end:b,gpu_pct:gp,token_pct:tp,gpu_status:complete?"available":"missing_final_week",token_status:tv?"available":"missing_eligible_month_or_segment",paired:gp!==null&&tp!==null});
    }
  }
  return rows;
}

function summarize(rows){return [...new Set(rows.map(r=>r.source))].map(source=>{const all=rows.filter(r=>r.source===source),p=all.filter(r=>r.paired);const dirs={both_up:0,both_down:0,opposite:0,at_least_one_flat:0};for(const r of p){if(r.gpu_pct===0||r.token_pct===0)dirs.at_least_one_flat++;else if(r.gpu_pct>0&&r.token_pct>0)dirs.both_up++;else if(r.gpu_pct<0&&r.token_pct<0)dirs.both_down++;else dirs.opposite++}return {source,event_months:all.length,paired_months:p.length,events_in_paired_months:p.reduce((s,r)=>s+r.event_count,0),...dirs}})}

const root=resolve(dirname(fileURLToPath(import.meta.url)),"..");
const paths=["analysis/full_results/token_monthly_links.csv","analysis/full_results/gpu_h100_series.csv","data/events/model_releases.csv"];
const data=paths.map(p=>parseCsv(readFileSync(resolve(root,p),"utf8")));
const rows=pairedMonthly(...data);
console.log(JSON.stringify({summary:summarize(rows),rows},null,2));
