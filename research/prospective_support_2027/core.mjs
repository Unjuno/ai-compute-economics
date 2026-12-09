// CP54g pure support diagnostics. No acquisition or forecast issuance.
function historical(levelsCSV,changesCSV){
 const require=(b,m)=>{if(!b)throw Error(m)},week=7*86400000, date=x=>{require(/^\d{4}-\d\d-\d\d$/.test(x),"date format");const t=Date.parse(x+"T00:00:00Z");require(Number.isFinite(t)&&new Date(t).toISOString().slice(0,10)===x,"date value");return t};
 const parse=s=>{const a=s.trimEnd().split(/\r?\n/),head=a.shift().split(",");require(new Set(head).size===head.length,"duplicate header");return a.map(l=>{require(!l.includes('"'),"quoted input");const v=l.split(",");require(v.length===head.length,"CSV arity");return Object.fromEntries(head.map((k,i)=>[k,v[i]]))})};
 const L=parse(levelsCSV),C=parse(changesCSV),kinds=["token","h100","a100"],fields={token:"token_sensitivity",h100:"h100_offer",a100:"a100_offer",hash:"hashrate_eh_s",btc:"btc_usd"},num=x=>x!==""&&x!=null&&Number.isFinite(Number(x)),r=(t,k)=>C[t-1]?.[fields[k]+"_log_pp"],valid=(t,k)=>num(r(t,k));
 require(L.length===131&&C.length===130,"historical dimensions");
 for(let i=0;i<L.length;i++){
  require(date(L[i].week_ending)===date("2024-06-02")+i*week,"calendar");
  if(i===0)continue;
  require(C[i-1].week_ending===L[i].week_ending,"change calendar");
  for(const k of Object.keys(fields)){if(valid(i,k)){
   const a=L[i-1][fields[k]],b=L[i][fields[k]];require(num(a)&&num(b)&&Number(a)>0&&Number(b)>0,"nonpositive level");require(Math.abs(Number(r(i,k))-100*Math.log(Number(b)/Number(a)))<1e-6,"return check");
   if(["h100","a100"].includes(k))require(L[i-1][k+"_regime"]&&L[i-1][k+"_regime"]===L[i][k+"_regime"]&&L[i][k+"_regime"]===C[i-1][k+"_regime"],"regime crossing");
  }}
 }
 const rows=[],q=(arr,v)=>{const x=arr.slice().sort((a,b)=>a-b),i=(x.length-1)*v,j=Math.floor(i);return x[j]+(i-j)*(x[Math.min(j+1,x.length-1)]-x[j])};
 const round=x=>Number(x.toFixed(6));
 for(let i=0;i<=L.length-52;i++){
  for(const first of [6,7]){
   const counts={token:0,h100:0,a100:0,common:0,btc_input_missing:0,common_loss_raw_links:0,common_loss_cross_regime_only:0},missing={token:[],h100:[],a100:[],common:[]};
   for(let j=first;j<=52;j++){
    const end=i+j-1,lag=end-2,bt=valid(lag,"hash")&&valid(lag,"btc");
    if(!bt)counts.btc_input_missing++;
    const raw=kinds.map(k=>valid(lag,k)&&valid(end,k)&&bt);
    const ok=raw.map((v,a)=>v&&(kinds[a]==="token"||[lag-1,lag,end-1,end].every(t=>!!L[t][kinds[a]+"_regime"]&&L[t][kinds[a]+"_regime"]===L[lag][kinds[a]+"_regime"])));
    if(!raw.every(Boolean))counts.common_loss_raw_links++;
    else if(!ok.every(Boolean))counts.common_loss_cross_regime_only++;
    for(let a=0;a<kinds.length;a++){if(ok[a])counts[kinds[a]]++;else missing[kinds[a]].push(L[end].week_ending)}
    if(ok.every(Boolean))counts.common++;else missing.common.push(L[end].week_ending);
   }
   require(counts.common+counts.common_loss_raw_links+counts.common_loss_cross_regime_only===53-first,"loss partition");
   rows.push({window_start:L[i].week_ending,window_end:L[i+51].week_ending,calendar:first===6?"manual_candidate":"routine_candidate",candidate_targets:53-first,...counts,common_meets_40:counts.common>=40,excluded_common_targets:missing.common.join(";")});
  }
 }
 const stats=[6,7].map(first=>{const calendar=first===6?"manual_candidate":"routine_candidate",x=rows.filter(r=>r.calendar===calendar);
  return {calendar,windows:x.length,candidate_targets:53-first,metrics:Object.fromEntries([...kinds,"common"].map(k=>{const v=x.map(r=>r[k]);return [k,{min:Math.min(...v),median:q(v,.5),max:Math.max(...v),mean:round(v.reduce((s,x)=>s+x,0)/v.length),windows_meeting_40:v.filter(x=>x>=40).length}]})),common_loss_raw_links:{min:Math.min(...x.map(v=>v.common_loss_raw_links)),max:Math.max(...x.map(v=>v.common_loss_raw_links))},common_loss_cross_regime_only:{min:Math.min(...x.map(v=>v.common_loss_cross_regime_only)),max:Math.max(...x.map(v=>v.common_loss_cross_regime_only))},minimum_support_examples:x.filter(r=>r.common===Math.min(...x.map(v=>v.common))).map(r=>({window_start:r.window_start,window_end:r.window_end,common:r.common}))};
 });
 return {summary:{status:"RETROSPECTIVE_OPTIMISTIC_CALENDAR_REPLAY_ONLY",level_weeks:L.length,change_rows:C.length,rolling_52_week_windows:80,rolling_rows:rows.length,stats,independence_or_success_probability_established:false,point_in_time_available:false,production_forecasts:0},rows};
}
function btcLevel(receipt,body){
 const req=(b,m)=>{if(!b)throw Error(m)},num=v=>typeof v==="string"&&/^\d+(?:\.\d+)?(?:[eE][+-]?\d+)?$/.test(v)&&Number.isFinite(Number(v))&&Number(v)>0;
 const date=x=>{req(/^\d{4}-\d\d-\d\d$/.test(x),"BTC date");const t=Date.parse(x+"T00:00:00Z");req(Number.isFinite(t)&&new Date(t).toISOString().slice(0,10)===x,"BTC date value");return t};
 const day=86400000,m=receipt.metadata;
 req(receipt.source==="coinmetrics_btc"&&receipt.status==="captured"&&m.coverage==="complete"&&m.daily_rows===7&&m.missing_dates.length===0&&m.missing_metrics.length===0,"BTC receipt support");
 const first=m.observation_begin_utc.slice(0,10),t0=date(first),end=t0+7*day,iso=t=>new Date(t).toISOString().slice(0,10);
 req(m.observation_begin_utc===first+"T00:00:00Z"&&m.observation_end_utc_exclusive===iso(end)+"T00:00:00Z","BTC period");
 req(Array.isArray(body.data)&&body.data.length===7&&!body.next_page_token&&!body.next_page_url,"BTC response shape");
 const rows=body.data.slice().sort((a,b)=>a.time<b.time?-1:a.time>b.time?1:0);
 for(let i=0;i<7;i++){const x=rows[i];req(x.asset==="btc"&&x.time===iso(t0+i*day)+"T00:00:00.000000000Z"&&num(x.HashRate)&&num(x.PriceUSD),"BTC row");}
 req(JSON.stringify(rows.map(x=>x.time))===JSON.stringify(m.source_observation_labels),"BTC receipt label mismatch");
 const mean=a=>a.reduce((s,x)=>s+x,0)/a.length;
 return {first_day_utc:first,last_day_utc:iso(end-day),observation_end_exclusive_utc:m.observation_end_utc_exclusive,hashrate_eh_s:mean(rows.map(x=>Number(x.HashRate)))/1e6,btc_usd:mean(rows.map(x=>Number(x.PriceUSD))),daily_rows:7};
}
function baseline(coreRaw,btcRaw,gpuRaw,gpuAudit,tokenSummary,tokenManifest,forecastDesign,plan,hash){
 const req=(x,m)=>{if(!x)throw Error(m)},core=JSON.parse(coreRaw),btc=JSON.parse(btcRaw),gpu=JSON.parse(gpuRaw);
 const canon=x=>Array.isArray(x)?x.map(canon):x!==null&&typeof x==="object"?Object.fromEntries(Object.keys(x).sort().map(k=>[k,canon(x[k])])):x;
 req(core.receipts.length===3&&new Set(core.receipts.map(x=>x.receipt.source)).size===3&&forecastDesign.production_enabled===false,"core baseline or forecast design");
 for(const x of core.receipts){if(hash)req(hash(JSON.stringify(canon(x.receipt),null,2)+"\n")===x.receipt_sha256,"core receipt hash");}
 const entries=[...core.receipts,{receipt:gpu,receipt_sha256:gpuAudit.baseline_receipt_sha256}];
 if(hash)req(hash(gpuRaw)===gpuAudit.baseline_receipt_sha256,"GPU receipt hash");
 const br=entries.find(x=>x.receipt.source==="coinmetrics_btc").receipt,tr=entries.find(x=>x.receipt.source==="litellm_catalog").receipt,ar=entries.find(x=>x.receipt.source==="aws_bedrock_us_east_1").receipt;
 req(entries.every(x=>x.receipt.kind==="ad_hoc"&&x.receipt.week_label_utc===null&&x.receipt.status==="captured"&&x.receipt.timeliness==="ad_hoc"&&x.receipt.available_to_analysis_utc===x.receipt.finished_utc),"no scheduled baseline");
 req(entries.every(x=>x.receipt.requests.every(q=>q.status==="captured"&&q.http_status===200&&/^[a-f0-9]{64}$/.test(q.body_sha256))),"request metadata");
 if(hash)req(hash(btcRaw)===br.requests[0].body_sha256,"BTC raw hash");
 const b=btcLevel(br,btc),ts=tokenSummary.snapshots.at(-1),mf=tokenManifest.inputs.at(-1),tg=tokenSummary.pairs.at(-1);
 req(ts.commit===tr.metadata.source_version&&ts.raw_sha256===tr.requests[1].body_sha256&&mf.source_sha256===ts.raw_sha256&&ts.raw_bytes===tr.requests[1].bytes&&ts.stats.all_keys===tr.metadata.catalog_keys&&ts.stats.price_key_rows===tr.metadata.token_price_key_rows,"token source link");
 req(gpuAudit.baseline.kind==="ad_hoc"&&gpuAudit.baseline.available_to_analysis_utc===gpu.finished_utc&&gpuAudit.baseline.groups.length===4&&gpuAudit.baseline.groups.every(x=>x.status==="OBSERVED_PROXY_LEVEL_CANDIDATE"),"GPU source link");
 const latest=entries.map(x=>x.receipt.finished_utc).sort().at(-1);
 req(Date.parse(latest)<Date.parse(plan.capture_plan[0].close),"baseline not prior");
 const round=x=>Number(x.toFixed(8));
 return {scope:"ACTUAL_AD_HOC_BASELINE_EVIDENCE_NOT_SCHEDULED_OR_PREDICTIVE",as_of_baseline_utc:latest,source_receipts:entries.map(x=>({source:x.receipt.source,receipt_sha256:x.receipt_sha256,available_utc:x.receipt.available_to_analysis_utc,coverage:x.receipt.metadata.coverage,kind:x.receipt.kind,requests:x.receipt.requests.length})).sort((a,b)=>a.source<b.source?-1:1),aws:{rate_rows:ar.metadata.rate_rows,region:ar.metadata.region,version:ar.metadata.source_version,verified_fixed_revision:false},btc:{...b,hashrate_eh_s:round(b.hashrate_eh_s),btc_usd:round(b.btc_usd)},token:{catalog_keys:ts.stats.all_keys,positive_base_keys:ts.stats.basic,screened_keys:ts.stats.screened,strict_endpoint_candidates:ts.stats.strict_endpoint_candidate,prior_mixed_vintage_pair:{basic_keys:tg.basic.n,screened_keys:tg.screened.n,strict_keys:tg.strict.n,strict_share_percent:round(100*tg.strict.n/tg.basic.n),kind:tg.kind,scheduled_pair:false}},gpu:{observed_stratum_days:gpuAudit.observed_stratum_days,possible_stratum_days:gpuAudit.possible_stratum_days,groups:gpuAudit.baseline.groups.map(x=>({model:x.model,rented:x.rented,observed_stratum_days:x.observed_stratum_days,price_proxy:x.candidate_price})),scheduled_pair:false},scheduled_slots:plan.planned_source_week_slots,scheduled_successes:0,pilot_slots_complete:0,scheduled_price_links:0,production_predictions:0};
}
function evaluate(plan,slots,links,asOf){
 const req=(b,m)=>{if(!b)throw Error(m)},sources=["aws_bedrock_us_east_1","coinmetrics_btc","litellm_catalog","gpu_market_h100_a100"],outcomes=["token","h100","a100"],series=[...outcomes,"btc"],weeks=plan.capture_plan,labels=weeks.map(x=>x.label),byWeek=new Map(labels.map((x,i)=>[x,i+1]));
 const instant=x=>{req(typeof x==="string"&&/^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{1,9})?Z$/.test(x),"UTC timestamp");const m=x.match(/^(.*?)(?:\.(\d+))?Z$/),b=Date.parse(m[1]+"Z");req(Number.isFinite(b)&&new Date(b).toISOString().slice(0,19)===m[1],"UTC value");return BigInt(b)*1000000n+BigInt((m[2]??"").padEnd(9,"0")||"0")};
 const now=instant(asOf),S=new Map(),L=new Map(),hex=x=>typeof x==="string"&&/^[a-f0-9]{64}$/.test(x);
 req(weeks.length===52&&plan.candidate_windows.length===47&&slots.length===208&&links.length===204,"support calendar dimensions");
 for(const x of slots){req(sources.includes(x.source)&&byWeek.has(x.week_label)&&["complete","planned","open","missed"].includes(x.state)&&Number.isInteger(x.attempts)&&x.attempts>=0,"slot identity");const k=x.source+"|"+x.week_label;req(!S.has(k),"duplicate slot");
  const w=weeks[byWeek.get(x.week_label)-1],close=instant(w.close),deadline=instant(w.deadline);
  if(x.state==="complete"){req(hex(x.receipt_sha256)&&instant(x.finished_utc)<=now&&instant(x.finished_utc)>close-1000000000n&&instant(x.finished_utc)<=deadline&&x.attempts>0,"selected receipt timing");}
  else{req(x.receipt_sha256===null&&x.finished_utc===null,"unselected receipt fields");req(x.state===(now<=close-1000000000n?"planned":now<=deadline?"open":"missed"),"slot timing state")}
  S.set(k,x);
 }
 const sourceFor={token:"litellm_catalog",h100:"gpu_market_h100_a100",a100:"gpu_market_h100_a100",btc:"coinmetrics_btc"};
 for(const x of links){
  req(series.includes(x.series)&&byWeek.has(x.to_week)&&byWeek.get(x.to_week)>1&&x.from_week===labels[byWeek.get(x.to_week)-2]&&["CANDIDATE","PENDING","WITHHELD"].includes(x.status),"link identity");
  const k=x.series+"|"+x.to_week;req(!L.has(k),"duplicate link");const a=S.get(sourceFor[x.series]+"|"+x.from_week),b=S.get(sourceFor[x.series]+"|"+x.to_week);
  const states=[a.state,b.state],both=states.every(s=>s==="complete");
  if(x.status==="CANDIDATE"){req(both&&x.receipt_sha256?.length===2&&x.receipt_sha256[0]===a.receipt_sha256&&x.receipt_sha256[1]===b.receipt_sha256&&typeof x.signature==="string"&&x.signature.length>0&&instant(x.available_utc)===([a.finished_utc,b.finished_utc].map(instant).reduce((p,q)=>p>q?p:q))&&instant(x.available_utc)<=now&&x.reasons.length===0,"link provenance");}
  else{req(x.available_utc===null&&x.signature===null&&x.reasons?.length>0,"withheld link reason");req(x.status==="PENDING"?!both&&!states.includes("missed"):both||states.includes("missed"),"link missing/pending state")}
  L.set(k,x);
 }
 const windows=[];
 for(const w of plan.candidate_windows){const j=w.target_index;
  req(j>=6&&j<=52&&w.target_label===labels[j-1]&&w.latest_origin_input_week===labels[j-3],"target calendar");
  const featureWeek=labels[j-3],targetWeek=w.target_label,targetStart=instant(w.target_start_utc);
  const all=outcomes.map(o=>{
   const f=L.get(o+"|"+featureWeek),b=L.get("btc|"+featureWeek),t=L.get(o+"|"+targetWeek);
   req(f&&b&&t,"candidate dependency");
   const reasons=[],pending=[];
   for(const [name,x] of [["feature",f],["btc_feature",b],["target",t]]){if(x.status==="WITHHELD")reasons.push(name+":"+x.reasons.join("+"));else if(x.status==="PENDING")pending.push(name)}
   for(const [name,x] of [["feature",f],["btc_feature",b]])if(x.status==="CANDIDATE"&&instant(x.available_utc)>=targetStart)reasons.push(name+":NOT_AVAILABLE_BEFORE_TARGET");
   if(f.status==="CANDIDATE"&&t.status==="CANDIDATE"&&f.signature!==t.signature)reasons.push("FEATURE_TARGET_SOURCE_OR_SUPPORT_SIGNATURE_CHANGED");
   return {outcome:o,status:reasons.length?"WITHHELD":pending.length?"PENDING":"DIAGNOSTIC_SUPPORT_ONLY",reasons,pending,feature_week:featureWeek,target_week:targetWeek};
  });
  const common=all.some(x=>x.status==="WITHHELD")?"WITHHELD":all.every(x=>x.status==="DIAGNOSTIC_SUPPORT_ONLY")?"DIAGNOSTIC_SUPPORT_ONLY":"PENDING";
  windows.push({target_label:targetWeek,target_index:j,calendar_start_utc:w.target_start_utc,common_status:common,outcomes:all});
 }
 const totals={};for(const s of sources){const a=slots.filter(x=>x.source===s);totals[s]={complete:a.filter(x=>x.state==="complete").length,open:a.filter(x=>x.state==="open").length,missed:a.filter(x=>x.state==="missed").length,planned:a.filter(x=>x.state==="planned").length};}
 const stats=[6,7].map(i=>{const a=windows.filter(x=>x.target_index>=i),status=(x,k)=>k==="common"?x.common_status:x.outcomes.find(y=>y.outcome===k).status;return {calendar:i===6?"manual_candidate":"routine_candidate",targets:a.length,counts:Object.fromEntries([...outcomes,"common"].map(k=>{const ready=a.filter(x=>status(x,k)==="DIAGNOSTIC_SUPPORT_ONLY").length,pending=a.filter(x=>status(x,k)==="PENDING").length,withheld=a.filter(x=>status(x,k)==="WITHHELD").length;req(ready+pending+withheld===a.length,"target partition");return [k,{supported:ready,pending,withheld,maximum_possible:ready+pending,forty_impossible:ready+pending<40}]}))}});
 return {mode:"SUPPORT_DIAGNOSTIC_ONLY",as_of_utc:asOf,source_counts:totals,operational_pilot_complete:slots.filter(x=>byWeek.get(x.week_label)<=4&&x.state==="complete").length===16,operational_pilot_slots_complete:slots.filter(x=>byWeek.get(x.week_label)<=4&&x.state==="complete").length,links:series.map(k=>({series:k,candidate:links.filter(x=>x.series===k&&x.status==="CANDIDATE").length,pending:links.filter(x=>x.series===k&&x.status==="PENDING").length,withheld:links.filter(x=>x.series===k&&x.status==="WITHHELD").length})),calendar_support:stats,windows,production_enabled:false,production_predictions:0,actual_paired_forecasts:0};
}
function absentLink(series,from,to,a,b){
 const missed=[a,b].some(x=>x.state==="missed");
 return {series,from_week:from,to_week:to,status:missed?"WITHHELD":"PENDING",receipt_sha256:null,available_utc:null,signature:null,reasons:[missed?"SELECTED_SOURCE_SLOT_MISSED":"SELECTED_SOURCE_SLOT_PENDING"]};
}
function tokenPair(a,b){
 const req=(v,m)=>{if(!v)throw Error(m)},key=r=>JSON.stringify(r.slice(0,3)),maps=[a,b].map(s=>{const m=new Map();for(const r of s.records){req(r.length===10&&typeof r[0]==="string"&&typeof r[1]==="string"&&["chat","completion"].includes(r[2])&&Number.isFinite(r[3])&&r[3]>0&&Number.isFinite(r[4])&&r[4]>0&&Array.isArray(r[5])&&[6,7,8].every(i=>typeof r[i]==="boolean")&&/^[a-f0-9]{64}$/.test(r[9])&&!m.has(key(r)),"token record");m.set(key(r),r)}req(m.size===s.stats.basic,"token count");return m});
 const basic=[...maps[0]].filter(([k])=>maps[1].has(k)).map(([k,r])=>[r,maps[1].get(k)]),screened=basic.filter(([u,v])=>u[5].length===0&&v[5].length===0),strict=screened.filter(([u,v])=>u[6]&&v[6]&&!u[7]&&!v[7]&&u[8]&&v[8]&&u[9]===v[9]);
 const stat=rs=>{const p=new Map();for(const [a,b] of rs){if(!p.has(a[1]))p.set(a[1],[]);const c=r=>.75*r[3]+.25*r[4];p.get(a[1]).push(Math.log(c(b)/c(a)));}
  const v=[...p].sort((a,b)=>a[0]<b[0]?-1:1).map(([,x])=>x.reduce((s,v)=>s+v,0)/x.length),log=v.length?v.reduce((s,x)=>s+x,0)/v.length:null,round=x=>x===null?null:Number(x.toFixed(10));
  return {n:rs.length,providers:p.size,log_pp:round(log===null?null:100*log),change_percent:round(log===null?null:100*Math.expm1(log))};
 };
 return {basic:stat(basic),screened:stat(screened),strict:stat(strict)};
}
function selfTest(plan){
 const req=(b,m)=>{if(!b)throw Error("TEST "+m)},sources=["aws_bedrock_us_east_1","coinmetrics_btc","litellm_catalog","gpu_market_h100_a100"],series=["token","h100","a100","btc"],source={token:sources[2],h100:sources[3],a100:sources[3],btc:sources[1]},W=plan.capture_plan,checks=[];
 const test=(b,m)=>{req(b,m);checks.push(m)};
 function fixture(asOf,opts={}){
  const now=Date.parse(asOf),slots=W.flatMap((w,i)=>sources.map((s,k)=>{
   const ok=now>=Date.parse(w.deadline)&&!opts.missing?.some(x=>x[0]===s&&x[1]===i+1),state=ok?"complete":now<Date.parse(w.close)?"planned":now<=Date.parse(w.deadline)?"open":"missed";
   return {source:s,week_label:w.label,state,attempts:ok?1:0,receipt_sha256:ok?(i*4+k+1).toString(16).padStart(64,"0"):null,finished_utc:ok?w.deadline:null};
  })),by=new Map(slots.map(s=>[s.source+"|"+s.week_label,s]));
  const links=W.slice(1).flatMap((w,i)=>series.map(k=>{
   const a=by.get(source[k]+"|"+W[i].label),b=by.get(source[k]+"|"+w.label);
   if(a.state!=="complete"||b.state!=="complete")return absentLink(k,a.week_label,b.week_label,a,b);
   if(opts.badLinks?.some(x=>x[0]===k&&x[1]===i+2))return {series:k,from_week:a.week_label,to_week:b.week_label,status:"WITHHELD",receipt_sha256:null,available_utc:null,signature:null,reasons:["SYNTHETIC_COMPARABILITY_FAILURE"]};
   return {series:k,from_week:a.week_label,to_week:b.week_label,status:"CANDIDATE",receipt_sha256:[a.receipt_sha256,b.receipt_sha256],available_utc:b.finished_utc,signature:opts.changeAt&&i+2>=opts.changeAt&&k==="h100"?"synthetic_B":"synthetic_A",reasons:[]};
  }));
  return {slots,links};
 }
 const before="2026-12-09T00:00:00Z",end="2027-12-09T00:00:00Z",f0=fixture(before),r0=evaluate(plan,f0.slots,f0.links,before);
 test(r0.operational_pilot_slots_complete===0&&r0.calendar_support[0].counts.common.pending===47&&r0.calendar_support[1].counts.common.pending===46,"before first week no success or forecast");
 const full=fixture(end),r=evaluate(plan,full.slots,full.links,end);
 test(r.operational_pilot_complete&&r.calendar_support[0].counts.common.supported===47&&r.calendar_support[1].counts.common.supported===46,"complete synthetic calendar");
 const one=fixture(end,{missing:[[sources[2],10]]}),q=evaluate(plan,one.slots,one.links,end);
 test(q.calendar_support[0].counts.token.supported===43&&q.calendar_support[0].counts.h100.supported===47&&q.calendar_support[0].counts.common.supported===43,"one missing price slot removes four targets");
 const fail=fixture(end,{badLinks:[["token",10]]}),f=evaluate(plan,fail.slots,fail.links,end);
 test(f.source_counts[sources[2]].complete===52&&f.calendar_support[0].counts.common.supported===45,"successful acquisition not comparable link");
 const shared=fixture(end,{missing:[[sources[3],10],[sources[1],30]]}),g=evaluate(plan,shared.slots,shared.links,end);
 test(g.calendar_support[0].counts.h100.supported===41&&g.calendar_support[0].counts.a100.supported===41&&g.calendar_support[0].counts.token.supported===45&&g.calendar_support[0].counts.common.supported===41,"GPU shared missingness and BTC lag");
 const rev=fixture(end,{changeAt:10}),h=evaluate(plan,rev.slots,rev.links,end);
 test(h.calendar_support[0].counts.h100.supported===45&&h.calendar_support[0].counts.a100.supported===47,"cross-link signature transition");
 for(const mutate of [x=>x.slots[0].receipt_sha256="bad",x=>x.links[0].receipt_sha256[0]="f".repeat(64),x=>x.links[0].available_utc="2027-12-09T00:00:01Z",x=>x.slots.push(x.slots[0]),x=>x.links[0].signature=null]){const x=fixture(end);mutate(x);let rejected=false;try{evaluate(plan,x.slots,x.links,end)}catch{rejected=true}test(rejected,"invalid provenance or shape rejected")}
 return {checks,preflight:r0.calendar_support,synthetic_comparison_failure:{source_slots_complete:f.source_counts[sources[2]].complete,common_supported:f.calendar_support[0].counts.common.supported},synthetic_complete:r.calendar_support};
}
export {historical,btcLevel,baseline,evaluate,absentLink,tokenPair,selfTest};
