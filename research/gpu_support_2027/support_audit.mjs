// CP54b: standalone receipt-level observed-support diagnostic. No network; no forecast issuance.
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {dirname,resolve} from 'node:path';
import {fileURLToPath} from 'node:url';
function audit(r,d){
  const require=(b,m)=>{if(!b)throw Error(m)};
  const canon=x=>JSON.stringify(x,Object.keys(x).sort());
  const key=x=>JSON.stringify(x);
  const hex=x=>typeof x==="string"&&/^[a-f0-9]{64}$/.test(x);
  const day=86400000;
  const iso=x=>new Date(x).toISOString().slice(0,10);
  const date=x=>{require(typeof x==="string"&&/^\d{4}-\d\d-\d\d$/.test(x),"date format");const n=Date.parse(x+"T00:00:00Z");require(Number.isFinite(n)&&iso(n)===x,"date value");return n};
  const ns=x=>{require(typeof x==="string","timestamp type");const m=x.match(/^(\d{4}-\d\d-\d\d)T(\d\d:\d\d:\d\d)(?:\.(\d{1,9}))?Z$/);require(m,"UTC timestamp");date(m[1]);const v=Date.parse(m[1]+"T"+m[2]+"Z");require(Number.isFinite(v)&&new Date(v).toISOString().slice(0,19)===m[1]+"T"+m[2],"timestamp value");return BigInt(v)*1000000n+BigInt((m[3]??"").padEnd(9,"0")||"0")};
  const positive=x=>typeof x==="string"&&/^(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?$/.test(x)&&Number.isFinite(Number(x))&&Number(x)>0;
  const rounded=x=>Number(x.toFixed(10));
  const close=(a,b)=>Math.abs(a-b)<=1e-12*Math.max(1,Math.abs(a),Math.abs(b));
  const groups=d.models.flatMap(model=>d.states.map(state=>({model,state})));
  const failure=(state,reason)=>({kind:r.kind,week_label_utc:r.week_label_utc,operational_state:state,production_enabled:false,groups:groups.map(g=>({model:g.model,rented:g.state,status:"WITHHELD",reasons:[reason],candidate_price:null,reported_strata:[],source_instance_jobs:[],full_count_label_signature:[],full_market_coverage_certified:false,constant_composition_certified:false,paid_price_certified:false}))});
  require(r.schema_version===1&&r.source===d.source&&hex(r.source_config_sha256)&&hex(r.collector_sha256)&&hex(r.shared_collector_sha256),"receipt identity");
  require(r.kind==="weekly"||r.kind==="ad_hoc","receipt kind");
  require(r.kind==="weekly"?d.planned_weeks.includes(r.week_label_utc):r.week_label_utc===null,"receipt week identity");
  if(r.status==="failed"||r.status==="missing")return failure("NO_SUCCESSFUL_CAPTURE",r.status);
  require(r.status==="captured"&&r.error_code===null&&r.metadata&&r.available_to_analysis_utc===r.finished_utc,"captured receipt");
  const start=ns(r.started_utc),finish=ns(r.finished_utc);
  require(finish>=start,"receipt clock order");
  const m=r.metadata;
  require(typeof m.observation_begin_utc==="string"&&typeof m.observation_end_utc_exclusive==="string","period timestamps");
  const first=m.observation_begin_utc.slice(0,10),begin=date(first),end=begin+7*day,last=iso(end-day);
  require(m.observation_begin_utc===first+"T00:00:00Z"&&m.observation_end_utc_exclusive===iso(end)+"T00:00:00Z"&&start>=BigInt(end)*1000000n,"closed seven-day period");
  if(r.kind==="weekly"){
    require(last===r.week_label_utc&&new Date(end-day).getUTCDay()===0,"calendar week period");
    const deadline=BigInt(end+2*day-1000)*1000000n;
    require(r.timeliness===(finish<=deadline?"on_time":"late"),"weekly timeliness");
  }else require(r.timeliness==="ad_hoc","ad-hoc timeliness");
  require(Array.isArray(r.requests)&&r.requests.length===2&&r.requests.every((q,i)=>q.metric_kind===["count","p50"][i]&&q.status==="captured"&&q.http_status===200&&hex(q.body_sha256)&&Number.isInteger(q.bytes)&&q.bytes>0&&q.response_url===q.url),"request capture evidence");
  let previous=start;
  for(const q of r.requests){const b=ns(q.started_utc),e=ns(q.finished_utc);require(b>=previous&&e>=b&&e<=finish,"request clock order");previous=e}
  if(r.source_config_sha256!==d.source_config_sha256)return failure("CONFIG_REVIEW_REQUIRED","different source config");
  require(Array.isArray(m.daily)&&m.daily.length===28&&Array.isArray(m.periods)&&m.periods.length===4&&["complete_for_reported_strata","partial"].includes(m.coverage),"daily and period rows");
  const possible=d.datacenter.flatMap(dc=>d.bundle.map(bundle=>key([dc,bundle]))).sort();
  const labels={};
  for(const kind of ["count","p50"]){
    const metric=m.metrics?.[kind];require(metric&&Array.isArray(metric.source_series_labels)&&metric.series===metric.source_series_labels.length&&Number.isInteger(metric.points)&&metric.points>=0&&Array.isArray(metric.invalid_points),"metric metadata");
    labels[kind]=metric.source_series_labels;
    const seen=new Set();
    for(const l of labels[kind]){
      require(l&&Object.values(l).every(v=>typeof v==="string")&&l.__name__===d.metrics[kind]&&d.models.includes(l.gpu_name)&&d.states.includes(l.rented)&&l.verified==="yes"&&possible.includes(key([l.datacenter,l.gpu_count_range])),"source stratum identity");
      const k=key([l.gpu_name,l.rented,l.datacenter,l.gpu_count_range]);require(!seen.has(k),"duplicate source stratum");seen.add(k);
    }
  }
  const dailyKeys=new Set(),periodKeys=new Set(),days=Array.from({length:7},(_,i)=>iso(begin+i*day));
  for(const row of m.daily){const k=key([row.gpu_name,row.rented,row.day_utc]);require(d.models.includes(row.gpu_name)&&d.states.includes(row.rented)&&days.includes(row.day_utc)&&!dailyKeys.has(k),"daily identity");dailyKeys.add(k)}
  for(const row of m.periods){const k=key([row.gpu_name,row.rented]);require(d.models.includes(row.gpu_name)&&d.states.includes(row.rented)&&!periodKeys.has(k)&&row.first_day_utc===first&&row.last_day_utc===last,"period identity");periodKeys.add(k)}
  const output=groups.map(({model,state})=>{
    const rows=m.daily.filter(x=>x.gpu_name===model&&x.rented===state).sort((a,b)=>a.day_utc.localeCompare(b.day_utc));
    const period=m.periods.find(x=>x.gpu_name===model&&x.rented===state);
    const reasons=new Set(),flag=(b,m)=>{if(!b)reasons.add(m)};
    const signatures=[],strata=[],jobs=[],prices=[],counts=[];
    for(const row of rows){
      require(Array.isArray(row.missing_count_strata)&&Array.isArray(row.invalid_count_strata)&&Array.isArray(row.positive_count_strata_without_valid_price)&&Array.isArray(row.orphan_price_strata)&&Array.isArray(row.source_instance_jobs),"daily list fields");
      const missing=row.missing_count_strata.map(key).sort();
      require(new Set(missing).size===missing.length&&missing.every(k=>possible.includes(k))&&row.observed_count_strata===possible.length-missing.length,"reported stratum count");
      require(Number.isInteger(row.zero_count_strata)&&row.zero_count_strata>=0&&row.zero_count_strata<=row.observed_count_strata,"zero count field");
      const present=possible.filter(k=>!missing.includes(k));strata.push(present.length);signatures.push(key(present));
      flag(row.source_identity_complete===true&&row.source_instance_jobs.length===1&&row.source_instance_jobs[0].length===2&&row.source_instance_jobs[0].every(x=>typeof x==="string"&&x.length>0),"SOURCE_IDENTITY_INCOMPLETE");
      jobs.push(key(row.source_instance_jobs));
      flag(row.zero_count_strata===0,"ZERO_COUNT_SUPPORT_NOT_FIXED");
      flag(row.invalid_count_strata.length===0,"INVALID_COUNT");
      flag(row.positive_count_strata_without_valid_price.length===0,"POSITIVE_COUNT_WITHOUT_PRICE");
      flag(row.orphan_price_strata.length===0,"ORPHAN_PRICE");
      flag(positive(row.observed_count_sum),"INVALID_OR_NONPOSITIVE_COUNT");
      flag(positive(row.offer_proxy_usd_per_gpu_hour),"INVALID_OR_NONPOSITIVE_PROXY");
      if(positive(row.observed_count_sum))counts.push(Number(row.observed_count_sum));
      if(positive(row.offer_proxy_usd_per_gpu_hour))prices.push(Number(row.offer_proxy_usd_per_gpu_hour));
    }
    flag(rows.length===7&&prices.length===7&&counts.length===7,"INCOMPLETE_DAYS");
    flag(new Set(signatures).size===1,"STRATUM_SET_CHANGES_WITHIN_PERIOD");
    flag(new Set(jobs).size===1,"SOURCE_REGIME_CHANGES_WITHIN_PERIOD");
    const selected=kind=>labels[kind].filter(x=>x.gpu_name===model&&x.rented===state);
    const full=l=>{const c={...l};delete c.__name__;return canon(c)};
    const signature=kind=>selected(kind).map(full).sort();
    const a=signature("count"),b=signature("p50");
    flag(key(a)===key(b),"COUNT_PRICE_FULL_LABEL_MISMATCH");
    const set=selected("count").map(l=>key([l.datacenter,l.gpu_count_range])).sort();
    flag(signatures.every(s=>s===key(set)),"REPORTED_DAILY_AND_SERIES_SUPPORT_MISMATCH");
    const allJobs=selected("count").map(l=>key([[l.instance??"",l.job??""]]));
    flag(allJobs.every(x=>x===jobs[0]),"SERIES_AND_DAY_SOURCE_MISMATCH");
    flag(period.complete_observed_support===true&&period.stable_source_identity===true&&period.valid_price_days===7&&period.observed_count_days===7&&key(period.source_instance_jobs)===jobs[0],"PERIOD_INCOMPLETE");
    const observed=strata.reduce((x,y)=>x+y,0);
    require(period.missing_possible_stratum_day_count===42-observed,"missing stratum-day total");
    const avg=x=>x.reduce((a,b)=>a+b,0)/x.length;
    const price=prices.length===7?avg(prices):null,count=counts.length===7?avg(counts):null;
    flag(price!==null&&positive(period.mean_daily_offer_proxy_usd_per_gpu_hour)&&close(price,Number(period.mean_daily_offer_proxy_usd_per_gpu_hour)),"PERIOD_PROXY_RECOMPUTATION_MISMATCH");
    flag(count!==null&&positive(period.mean_observed_count)&&close(count,Number(period.mean_observed_count)),"PERIOD_COUNT_RECOMPUTATION_MISMATCH");
    return {model,rented:state,status:reasons.size?"WITHHELD":"OBSERVED_PROXY_LEVEL_CANDIDATE",reasons:[...reasons].sort(),days:rows.length,observed_stratum_days:observed,possible_stratum_days:42,missing_stratum_days:42-observed,reported_strata:JSON.parse(signatures[0]??"[]").map(JSON.parse),source_instance_jobs:rows[0]?.source_instance_jobs??[],full_count_label_signature:a,candidate_price:reasons.size?null:rounded(price),candidate_mean_count:reasons.size?null:rounded(count),full_market_coverage_certified:false,constant_composition_certified:false,paid_price_certified:false};
  });
  require(m.all_possible_count_strata_present===output.every(x=>x.missing_stratum_days===0),"all-strata flag mismatch");
  return {kind:r.kind,week_label_utc:r.week_label_utc,period:{first_day_utc:first,last_day_utc:last,end_exclusive_utc:m.observation_end_utc_exclusive},available_to_analysis_utc:r.available_to_analysis_utc,operational_state:r.kind==="ad_hoc"?"AD_HOC_ONLY":r.timeliness==="late"?"LATE_CAPTURE":m.coverage==="complete_for_reported_strata"?"ON_TIME_REPORTED_STRATA_COMPLETE":"ON_TIME_PARTIAL",reported_capture_coverage:m.coverage,source_config_sha256:r.source_config_sha256,collector_sha256:r.collector_sha256,shared_collector_sha256:r.shared_collector_sha256,production_enabled:false,groups:output};
}
function compare(a,b,d){
  const left=audit(a,d),right=audit(b,d);
  const same=(x,y)=>JSON.stringify(x)===JSON.stringify(y);
  const date=x=>Date.parse(x+"T00:00:00Z"),round=x=>Number(x.toFixed(8));
  const common=[];
  if(left.kind!=="weekly"||right.kind!=="weekly")common.push("NOT_TWO_SCHEDULED_WEEKS");
  if(!left.operational_state.startsWith("ON_TIME_")||!right.operational_state.startsWith("ON_TIME_"))common.push("NOT_TWO_ON_TIME_CAPTURES");
  if(!left.week_label_utc||!right.week_label_utc||date(right.week_label_utc)-date(left.week_label_utc)!==7*86400000)common.push("NOT_ADJACENT_WEEKS");
  if(left.source_config_sha256!==right.source_config_sha256||left.collector_sha256!==right.collector_sha256||left.shared_collector_sha256!==right.shared_collector_sha256)common.push("SOURCE_OR_COLLECTOR_VERSION_CHANGED");
  const groups=left.groups.map((x,i)=>{
    const y=right.groups[i],reasons=[...common];
    if(x.status!=="OBSERVED_PROXY_LEVEL_CANDIDATE"||y.status!=="OBSERVED_PROXY_LEVEL_CANDIDATE")reasons.push("LEVEL_SUPPORT_WITHHELD");
    if(!same(x.reported_strata,y.reported_strata))reasons.push("REPORTED_STRATA_CHANGED");
    if(!same(x.full_count_label_signature,y.full_count_label_signature)||!same(x.source_instance_jobs,y.source_instance_jobs))reasons.push("SOURCE_LABELS_CHANGED");
    // Use original receipt decimal text converted to binary64, not the rounded display levels.
    const mean=r=>{const rows=r.metadata.daily.filter(z=>z.gpu_name===x.model&&z.rented===x.rented);return rows.reduce((s,z)=>s+Number(z.offer_proxy_usd_per_gpu_hour),0)/rows.length};
    let change=null,log=null;
    if(!reasons.length){const q=mean(b)/mean(a);const ordinary=100*(q-1),logarithmic=100*Math.log(q);if(!Number.isFinite(ordinary)||!Number.isFinite(logarithmic)||q<=0)reasons.push("NONFINITE_PRICE_CHANGE");else{change=round(ordinary);log=round(logarithmic)}}
    return {model:x.model,rented:x.rented,status:reasons.length?"WITHHELD":"DESCRIPTIVE_PROXY_PAIR_CANDIDATE",reasons:[...new Set(reasons)].sort(),from_price:x.candidate_price,to_price:y.candidate_price,ordinary_change_percent:change,log_change_percentage_points:log,constant_composition_certified:false,production_eligible:false};
  });
  return {status:"DESCRIPTIVE_SUPPORT_DIAGNOSTIC_ONLY",from_week:left.week_label_utc,to_week:right.week_label_utc,from_operational_state:left.operational_state,to_operational_state:right.operational_state,groups,production_enabled:false,limits:"Private-cache validation and earliest selected receipt per week are caller prerequisites; local timestamps and source labels do not attest market price, source method invariance or publication time."};
}
function selfTest(r,d){
  const test=(b,msg)=>{if(!b)throw Error("TEST "+msg)};
  let n=0;const ok=(b,m)=>{test(b,m);n++};
  const clone=x=>JSON.parse(JSON.stringify(x));
  const base=audit(r,d);
  ok(base.groups.every(g=>g.status==="OBSERVED_PROXY_LEVEL_CANDIDATE"),"actual four candidate levels");
  ok(base.groups.map(x=>x.observed_stratum_days).join(",")==="42,42,35,35","actual stratum coverage");
  ok(base.operational_state==="AD_HOC_ONLY"&&base.production_enabled===false,"actual not scheduled");
  ok(compare(r,r,d).groups.every(x=>x.status==="WITHHELD"),"ad-hoc cannot form weekly pair");
  // Explicit in-memory synthetic fixture; never saved as a receipt or observation.
  function syntheticWeek(week,scale=1){
    const x=clone(r),delta=Date.parse(week+"T00:00:00Z")-Date.parse("2026-12-07T00:00:00Z");
    const shift=s=>new Date(Date.parse(s)+delta).toISOString();
    const ds=s=>shift(s+"T00:00:00Z").slice(0,10);
    for(const f of ["started_utc","finished_utc","available_to_analysis_utc"])x[f]=shift(x[f]);
    for(const q of x.requests)for(const f of ["started_utc","finished_utc"])q[f]=shift(q[f]);
    x.kind="weekly";x.week_label_utc=week;x.timeliness="on_time";
    const m=x.metadata;
    for(const f of ["observation_begin_utc","observation_end_utc_exclusive"])m[f]=shift(m[f]).replace(".000Z","Z");
    for(const q of m.daily){q.day_utc=ds(q.day_utc);q.offer_proxy_usd_per_gpu_hour=String(Number(q.offer_proxy_usd_per_gpu_hour)*scale)}
    for(const q of m.periods){q.first_day_utc=ds(q.first_day_utc);q.last_day_utc=ds(q.last_day_utc);q.mean_daily_offer_proxy_usd_per_gpu_hour=String(Number(q.mean_daily_offer_proxy_usd_per_gpu_hour)*scale)}
    return x;
  }
  const a=syntheticWeek("2026-12-13"),b=syntheticWeek("2026-12-20",1.1);
  const result=compare(a,b,d);
  ok(result.groups.every(x=>x.status==="DESCRIPTIVE_PROXY_PAIR_CANDIDATE"&&x.ordinary_change_percent===10&&x.log_change_percentage_points===9.53101798&&!x.production_eligible),"known synthetic price change");
  const reversed=compare(b,a,d);ok(reversed.groups.every(x=>x.reasons.includes("NOT_ADJACENT_WEEKS")),"reversed order");
  ok(compare(a,syntheticWeek("2026-12-27"),d).groups.every(x=>x.reasons.includes("NOT_ADJACENT_WEEKS")),"gap");
  const zero=clone(b);zero.metadata.daily[0].zero_count_strata=1;
  ok(compare(a,zero,d).groups.find(x=>x.model==="A100 SXM4"&&x.rented==="yes").reasons.includes("LEVEL_SUPPORT_WITHHELD"),"zero stratum");
  const miss=clone(b);miss.metadata.daily[0].positive_count_strata_without_valid_price=[["yes","1-3","vastai-exporter:8622","vastai"]];
  ok(audit(miss,d).groups[0].reasons.includes("POSITIVE_COUNT_WITHOUT_PRICE"),"positive count without price");
  const labels=clone(b);for(const l of labels.metadata.metrics.p50.source_series_labels.filter(l=>l.gpu_name==="A100 SXM4"&&l.rented==="yes"))l.extra="different";
  ok(audit(labels,d).groups[0].reasons.includes("COUNT_PRICE_FULL_LABEL_MISMATCH"),"full labels");
  const changed=clone(b);changed.collector_sha256="a".repeat(64);
  ok(compare(a,changed,d).groups.every(x=>x.reasons.includes("SOURCE_OR_COLLECTOR_VERSION_CHANGED")),"collector revision");
  const changedConfig=clone(b);changedConfig.source_config_sha256="b".repeat(64);
  ok(audit(changedConfig,d).operational_state==="CONFIG_REVIEW_REQUIRED","config revision");
  const altered=clone(b);altered.metadata.periods[0].mean_daily_offer_proxy_usd_per_gpu_hour="999";
  ok(audit(altered,d).groups[0].reasons.includes("PERIOD_PROXY_RECOMPUTATION_MISMATCH"),"aggregate consistency");
  const source=clone(b);source.metadata.daily[0].source_instance_jobs=[["new","job"]];
  ok(audit(source,d).groups[0].reasons.includes("SOURCE_REGIME_CHANGES_WITHIN_PERIOD"),"source regime");
  const shifted=clone(b);for(const l of shifted.metadata.metrics.count.source_series_labels.filter(l=>l.gpu_name==="A100 SXM4"&&l.rented==="yes"))l.extra="new";for(const l of shifted.metadata.metrics.p50.source_series_labels.filter(l=>l.gpu_name==="A100 SXM4"&&l.rented==="yes"))l.extra="new";
  ok(compare(a,shifted,d).groups[0].reasons.includes("SOURCE_LABELS_CHANGED"),"cross-week label change");
  const late=clone(b);late.finished_utc=late.available_to_analysis_utc="2026-12-23T00:00:00Z";late.timeliness="late";
  ok(compare(a,late,d).groups.every(x=>x.reasons.includes("NOT_TWO_ON_TIME_CAPTURES")),"late capture");
  const partial=clone(b);partial.metadata.coverage="partial";partial.metadata.daily[0].positive_count_strata_without_valid_price=[["yes","1-3","vastai-exporter:8622","vastai"]];
  const pr=compare(a,partial,d);
  ok(pr.to_operational_state==="ON_TIME_PARTIAL"&&pr.groups.filter(x=>x.status==="DESCRIPTIVE_PROXY_PAIR_CANDIDATE").length===3,"partial distinct group support");
  const failed=clone(b);failed.status="failed";failed.metadata=null;
  ok(compare(a,failed,d).groups.every(x=>x.status==="WITHHELD"),"failed capture");
  ok(compare(failed,b,d).groups.map(x=>[x.model,x.rented]).join(";")==="A100 SXM4,yes;A100 SXM4,no;H100 SXM,yes;H100 SXM,no","failed left receipt retains outcome identity");
  for(const edit of [x=>x.metadata.daily.pop(),x=>x.metadata.daily[1]=clone(x.metadata.daily[0]),x=>x.metadata.metrics.count.source_series_labels.push(clone(x.metadata.metrics.count.source_series_labels[0])),x=>x.metadata.observation_end_utc_exclusive="2026-12-22T00:00:00Z",x=>x.finished_utc="2026-12-01T00:00:00Z",x=>x.metadata.daily[0].missing_count_strata=[["unknown","1-3"]],x=>x.metadata.metrics.count.source_series_labels[0].extra={bad:"not a label string"}]){
    const x=clone(b);edit(x);let rejected=false;try{audit(x,d)}catch{rejected=true}ok(rejected,"malformed receipt");
  }
  return n;
}
const here=dirname(fileURLToPath(import.meta.url));
const root=resolve(here,'../..');
const design=JSON.parse(readFileSync(resolve(here,'design.json'),'utf8'));
const bytes=readFileSync(resolve(root,'data/collection_49/baseline_receipt.json'));
const sha=x=>createHash('sha256').update(x).digest('hex');
if(sha(bytes)!==design.baseline_receipt_sha256)throw Error('baseline SHA256 mismatch');
const config=readFileSync(resolve(root,'data/collection_49/gpu_source.json'));
if(sha(config)!==design.source_config_sha256)throw Error('config SHA256 mismatch');
const planned=readFileSync(resolve(root,'data/collection_46/planned_weeks.csv'),'utf8').trim().split(/\r?\n/).slice(1).map(x=>x.split(',')[1]);
if(JSON.stringify(planned)!==JSON.stringify(design.planned_weeks)||design.production_enabled!==false)throw Error('plan or production gate mismatch');
const baseline=JSON.parse(bytes),output=audit(baseline,design),n=selfTest(baseline,design);
const result={schema_version:1,status:'BASELINE_SUPPORT_AUDIT_ONLY',baseline_receipt_sha256:design.baseline_receipt_sha256,baseline:output,observed_stratum_days:output.groups.reduce((s,g)=>s+g.observed_stratum_days,0),possible_stratum_days:output.groups.reduce((s,g)=>s+g.possible_stratum_days,0),new_market_observations:0,scheduled_week_pairs:0,production_predictions:0,test_count:n};
const json=x=>JSON.stringify(x,null,2)+'\n';
if(process.argv[2]==='--check'){
 if(readFileSync(resolve(here,'result.json'),'utf8')!==json(result))throw Error('result.json differs');
 console.log('PASS: '+n+' boundary checks and exact result regeneration');
}else if(process.argv[2]==='--pair'&&process.argv.length===5){
 const a=readFileSync(process.argv[3]),b=readFileSync(process.argv[4]);
 process.stdout.write(json({receipt_sha256:[sha(a),sha(b)],...compare(JSON.parse(a),JSON.parse(b),design)}));
}else if(process.argv.length===2){process.stdout.write(json(result));}
else throw Error('usage: --check or --pair RECEIPT_A RECEIPT_B');
