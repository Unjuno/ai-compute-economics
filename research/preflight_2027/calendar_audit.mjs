// CP54a calendar support sensitivity; no external dependencies or production issuance.
import {readFileSync} from 'node:fs';
import {fileURLToPath} from 'node:url';
import {dirname,resolve} from 'node:path';
function audit(csv,design,schedule) {
  const fail=(ok,msg)=>{if(!ok)throw Error(msg)};
  const day=86400000,week=7*day;
  const iso=t=>new Date(t).toISOString().replace(".000Z","Z");
  const jst=t=>new Date(t+9*3600000).toISOString().replace(".000Z","+09:00");
  const rows=csv.trim().split(/\r?\n/);
  fail(rows.shift()==="week_index,week_label_utc,phase,capture_strictly_after_utc,capture_deadline_utc","calendar header");
  fail(schedule.timezone==="Asia/Tokyo"&&schedule.rrule==="FREQ=WEEKLY;BYDAY=TU;COUNT=52"&&schedule.run_count===52&&schedule.timing_mode==="flexible_schedule"&&schedule.enabled===true&&schedule.last_run===null&&schedule.planned_sources===4,"setup schedule contract");
  fail(rows.length===52&&design.production_enabled===false&&design.status==="PREPARATION_ONLY_AWAITING_FOUR_WEEK_PILOT"&&design.operational_minimum_paired_targets===40,"CP54 preparation contract");
  const nominal=Date.parse(schedule.dtstart);
  fail(Number.isFinite(nominal)&&schedule.dtstart==="2026-12-15T08:00:00+09:00"&&schedule.next_run===schedule.dtstart,"first run");
  const dates=rows.map((line,k)=>{
    const [id,label,phase,cutoff,deadline,...extra]=line.split(",");
    const t=Date.parse(label+"T00:00:00Z"), start=nominal+k*week, close=t+day, end=close-1000+2*day;
    fail(!extra.length&&id===String(k+1)&&Number.isFinite(t)&&iso(t).slice(0,10)===label&&new Date(t).getUTCDay()===0&&t===Date.UTC(2026,11,13)+k*week,"weekly order");
    fail(phase===(k<4?"pilot":"post_pilot")&&cutoff===iso(close-1000)&&deadline===iso(end),"window definition");
    fail(start>=close&&start+3600000<=end,"nominal and one-hour late-start sensitivity");
    return {week_index:k+1,label,phase,close:iso(close),deadline:iso(end),nominal_run_jst:jst(start),deadline_jst:jst(end),nominal_slack_seconds:(end-start)/1000,one_hour_late_slack_seconds:(end-start-3600000)/1000};
  });
  const pilotDeadline=Date.parse(dates[3].deadline);
  const window=(j)=> {
    const d=dates[j-1], t=Date.parse(d.label+"T00:00:00Z")-6*day, origin=dates[j-3];
    fail(Date.parse(origin.deadline)<t,"candidate target begins after capture deadline");
    return {target_index:j,target_label:d.label,target_start_utc:iso(t),target_end_exclusive_utc:d.close,latest_origin_input_week:origin.label,origin_capture_deadline_utc:origin.deadline,price_week_indices:[j-3,j-2,j-1,j],btc_week_indices:[j-3,j-2]};
  };
  const bound=(windows)=>{
    const n=windows.length;
    const out=[];
    for(const misses of [0,1,2]){
      const wa=[10,20].slice(0,misses),wb=[30,40].slice(0,misses),wc=[44,48].slice(0,misses);
      for(const type of ["price_only","one_price_plus_btc","both_price_sources_plus_btc"]){
        const groups=type==="price_only"?{price_a:wa}:type==="one_price_plus_btc"?{price_a:wa,btc:wc}:{price_a:wa,price_b:wb,btc:wc};
        const missesBound=misses*(type==="price_only"?4:type==="one_price_plus_btc"?6:10);
        const excluded=windows.filter(w=>Object.entries(groups).some(([source,indices])=>indices.some(i=>(source==="btc"?w.btc_week_indices:w.price_week_indices).includes(i)))).map(w=>w.target_label);
        fail(excluded.length===missesBound,"sharp bound witness");
        out.push({scenario:type,misses_per_required_source:misses,targets:n,minimum_paired_calendar_support:n-excluded.length,maximum_paired_calendar_support:n,operational_minimum:40,minimum_meets_40:n-excluded.length>=40,sharp_witness_missing_week_indices:groups,witness_excluded_target_labels:excluded});
      }
    }
    return out;
  };
  const manual=Array.from({length:47},(_,i)=>window(i+6)), routine=manual.slice(1);
  fail(pilotDeadline<Date.parse(manual[0].target_start_utc)&&manual[0].target_label==="2027-01-17"&&routine[0].target_label==="2027-01-24"&&manual.at(-1).target_label==="2027-12-05","candidate target range");
  return {schema_version:1,status:"CALENDAR_AND_MISSINGNESS_SENSITIVITY_ONLY",production_enabled:false,actual_observations_added:0,actual_forecasts_added:0,source_success_is_not_price_comparability:true,pilot_deadline_jst:dates[3].deadline_jst,annual_last_capture_deadline_jst:dates.at(-1).deadline_jst,nominal_runs:dates.length,planned_source_week_slots:dates.length*schedule.planned_sources,planned_pilot_source_week_slots:4*schedule.planned_sources,minimum_nominal_slack_seconds:Math.min(...dates.map(d=>d.nominal_slack_seconds)),minimum_one_hour_late_start_slack_seconds:Math.min(...dates.map(d=>d.one_hour_late_slack_seconds)),scenario_definition:"Illustrative own-price lag return needs j-3,j-2, target return needs j-1,j; BTC lag changes need j-3,j-2. One price source per outcome (LiteLLM or GPU), GPU shared by H100/A100. Two price sources plus BTC is stricter all-outcome common support. AWS is not assumed mandatory for these price outcomes. No target or recipe is locked by this audit.",manual_review_after_pilot:{condition:"Pilot closes, design and evidence approved before Jan11 UTC; separate issuance after pilot review permitted.",target_count:manual.length,first_target_label:manual[0].target_label,last_target_label:manual.at(-1).target_label,loss_budget_at_40:manual.length-40,bounds:bound(manual)},routine_only:{condition:"First issuance at next ordinary Tuesday after pilot deadline, Jan12 JST; all other design and support gates satisfied.",target_count:routine.length,first_target_label:routine[0].target_label,last_target_label:routine.at(-1).target_label,loss_budget_at_40:routine.length-40,bounds:bound(routine)},warnings:["Neither scenario authorizes forecasts; actual pilot, final return definition, training, point-in-time normalization, external pre-target publication evidence, and production implementation are outstanding.","LiteLLM/AWS are capture-time catalogs; their week labels are not market closing prices. GPU week aggregates also require comparable strata, not merely successful HTTP.","The j-1 denominator for a calendar week return may be unknown at issuance; it is a future outcome component, never a feature. Whether this estimand is suitable remains a post-pilot decision.","The bounds assume only calendar availability and exactly 0/1/2 missing slots per relevant source; no schema, comparable-price, dependence, statistical power, runtime, or execution success guarantee.","Maximum support is attainable with misses in early irrelevant indices; witnesses for minima are constructed, not observed."],capture_plan:dates,candidate_windows:manual};
}
function selfTest(csv,design,schedule) {
  const check=(x,msg)=>{if(!x)throw Error("TEST: "+msg)};
  let count=0;
  const test=(x,msg)=>{check(x,msg);count++};
  const r=audit(csv,design,schedule),m=r.manual_review_after_pilot,o=r.routine_only;
  test(r.pilot_deadline_jst==="2027-01-06T08:59:59+09:00","pilot deadline");
  test(r.annual_last_capture_deadline_jst==="2027-12-08T08:59:59+09:00","annual deadline");
  test(r.planned_source_week_slots===208&&r.planned_pilot_source_week_slots===16,"slots");
  test(r.minimum_nominal_slack_seconds===89999&&r.minimum_one_hour_late_start_slack_seconds===86399,"slack");
  test(m.target_count===47&&o.target_count===46&&m.loss_budget_at_40===7&&o.loss_budget_at_40===6,"target counts");
  test(m.bounds.filter(x=>x.misses_per_required_source===2).map(x=>x.minimum_paired_calendar_support).join(",")==="39,35,27","manual minima");
  test(o.bounds.filter(x=>x.misses_per_required_source===2).map(x=>x.minimum_paired_calendar_support).join(",")==="38,34,26","routine minima");
  // Independent exhaustive enumeration: direct set intersections instead of bound formula.
  for(const [windows,minExpected] of [[r.candidate_windows,39],[r.candidate_windows.slice(1),38]]){
    let min=windows.length,max=0,pairs=0;
    for(let a=1;a<=52;a++)for(let b=a+1;b<=52;b++){
      const misses=new Set([a,b]);
      let n=0;
      for(const w of windows){
        const j=w.target_index;
        if(![j,j-1,j-2,j-3].some(k=>misses.has(k)))n++;
      }
      min=Math.min(min,n);max=Math.max(max,n);pairs++;
    }
    test(pairs===1326&&min===minExpected&&max===windows.length,"exhaustive two-miss single-price check");
  }
  for(const [c,d,s] of [[csv.replace("2026-12-15T23:59:59Z","2026-12-15T23:59:58Z"),design,schedule],[csv.replace("2,2026-12-20","2,2026-12-13"),design,schedule],[csv,{...design,production_enabled:true},schedule],[csv,design,{...schedule,run_count:51}],[csv,design,{...schedule,dtstart:"2026-12-16T08:00:00+09:00"}],[csv,design,{...schedule,last_run:"2026-12-15T08:00:00+09:00"}]]){
    let rejected=false;try{audit(c,d,s)}catch{rejected=true}test(rejected,"malformed or changed contract rejected");
  }
  return count;
}
const here=dirname(fileURLToPath(import.meta.url));
const root=resolve(here,'../..');
const csv=readFileSync(resolve(root,'data/collection_46/planned_weeks.csv'),'utf8');
const design=JSON.parse(readFileSync(resolve(root,'data/collection_54/design.json'),'utf8'));
const schedule=JSON.parse(readFileSync(resolve(here,'schedule_snapshot.json'),'utf8'));
const result=audit(csv,design,schedule);
const checks=selfTest(csv,design,schedule);
const rendered=JSON.stringify(result,null,2)+'\n';
if(process.argv.includes('--check')){if(readFileSync(resolve(here,'result.json'),'utf8')!==rendered)throw Error('result.json differs');console.log('PASS: '+checks+' checks; regenerated result matches');}else{process.stdout.write(rendered);}
