// CP54e: frozen aggregate two-state decomposition; no network, no forecasts.
import {readFileSync} from 'node:fs';
import {gunzipSync} from 'node:zlib';
import {createHash} from 'node:crypto';
import {dirname,resolve} from 'node:path';
import {fileURLToPath} from 'node:url';
function analyze(market,changes,baseline,design){
 const req=(x,m)=>{if(!x)throw Error(m)},days=86400000,date=x=>{req(/^\d{4}-\d\d-\d\d$/.test(x),"date");const t=Date.parse(x+"T00:00:00Z");req(Number.isFinite(t)&&new Date(t).toISOString().slice(0,10)===x,"date identity");return t},round=x=>x===null?null:Number(x.toFixed(10)),sum=x=>x.reduce((s,v)=>s+v,0),mean=x=>sum(x)/x.length,dot=(a,b)=>sum(a.map((x,i)=>x*b[i])),median=x=>{let a=x.slice().sort((a,b)=>a-b),i=Math.floor(a.length/2);return a.length%2?a[i]:(a[i-1]+a[i])/2},pos=x=>Number.isFinite(x)&&x>0,num=x=>x===""||x==null?null:Number(x),near=(x,y,e=1e-9)=>Math.abs(x-y)<=e*Math.max(1,Math.abs(x),Math.abs(y));
 const models=["A100 SXM4","H100 SXM"];
 function csv(s){const lines=s.trimEnd().split(/\r?\n/),parse=line=>{const out=[];let v="",q=false;for(let i=0;i<line.length;i++){const c=line[i];if(c==='"'){if(q&&line[i+1]==='"'){v+='"';i++}else q=!q}else if(c===","&&!q){out.push(v);v=""}else v+=c}req(!q,"CSV quote");out.push(v);return out},head=parse(lines.shift());req(new Set(head).size===head.length,"CSV header");return lines.map(line=>{const a=parse(line);req(a.length===head.length,"CSV width");return Object.fromEntries(head.map((k,i)=>[k,a[i]]))})}
 function level(t,n,p,regime){req(n.every(pos)&&p.every(pos)&&n.length===2&&p.length===2,"invalid endpoint");const total=sum(n),w=n.map(v=>v/total);req(near(sum(w),1),"weight sum");return {t,n,p,w,P:dot(w,p),regime}}
 let maxResidual=0,maxPath=0,maxFisher=0;
 function decompose(a,b){
  const dP=b.P-a.P,dp=b.p.map((v,i)=>v-a.p[i]),dw=b.w.map((v,i)=>v-a.w[i]),within=dot(a.w.map((v,i)=>(v+b.w[i])/2),dp),mix=dot(a.p.map((v,i)=>(v+b.p[i])/2),dw);
  const r=Math.abs(dP-within-mix),priceFirst=dot(a.w,b.p)-a.P,priceSecond=b.P-dot(b.w,a.p),mixFirst=dot(b.w,a.p)-a.P,mixSecond=b.P-dot(a.w,b.p);
  const check=Math.max(Math.abs(within-(priceFirst+priceSecond)/2),Math.abs(mix-(mixFirst+mixSecond)/2));req(r<1e-10&&check<1e-10,"decomposition identity");
  const L=dot(a.w,b.p)/a.P,P=b.P/dot(b.w,a.p),F=Math.sqrt(L*P),fErr=Math.abs(Math.log(F)-(Math.log(L)+Math.log(P))/2);req(fErr<1e-12,"Fisher identity");
  maxResidual=Math.max(maxResidual,r);maxPath=Math.max(maxPath,check);maxFisher=Math.max(maxFisher,fErr);
  const total=100*dP/a.P,wp=100*within/a.P,mp=100*mix/a.P,sg=x=>Math.abs(x)<1e-9?0:Math.sign(x);
  return {from:a.t,to:b.t,source_regime:a.regime,from_proxy_usd_gpu_hour:a.P,to_proxy_usd_gpu_hour:b.P,from_rented_share:a.w[0],to_rented_share:b.w[0],from_rented_price:a.p[0],to_rented_price:b.p[0],from_available_price:a.p[1],to_available_price:b.p[1],total_delta_usd_gpu_hour:dP,within_delta_usd_gpu_hour:within,mix_delta_usd_gpu_hour:mix,total_change_pct:total,within_contribution_pp:wp,mix_contribution_pp:mp,base_weight_price_change_pct:100*(L-1),current_weight_price_change_pct:100*(P-1),fisher_price_change_pct:100*(F-1),mix_dominates:Math.abs(mix)>Math.abs(within)+1e-12,direction_reversed:sg(total)*sg(wp)===-1};
 }
 const raw=csv(market),weekly=raw.filter(x=>x.frequency==="weekly"&&models.includes(x.gpu_name)),btcRows=csv(changes),btc=new Map(btcRows.map(x=>[x.week_ending,x]));
 req(raw.length===800&&weekly.length===260&&btcRows.length===130&&btc.size===130,"input count");const rows=[],excluded=[],endpoint=[],daily=[];
 const weekEligible=r=>r.calendar_days==="7"&&r.observed_count_days==="7"&&r.complete_calendar_count==="True"&&r.rented_price_observed_days==="7"&&r.available_price_observed_days==="7"&&!r.missing_dates&&[r.mean_rented_state_count,r.mean_available_state_count,r.rented_offer_usd_per_gpu_hour,r.available_offer_usd_per_gpu_hour].map(num).every(pos)&&r.stratum_source_instances&&!r.stratum_source_instances.includes(";");
 const weekLevel=r=>{const l=level(r.period_end,[num(r.mean_rented_state_count),num(r.mean_available_state_count)],[num(r.rented_offer_usd_per_gpu_hour),num(r.available_offer_usd_per_gpu_hour)],r.stratum_source_instances);req(near(sum(l.n),num(r.mean_total_observed_count))&&near(l.w[0],num(r.ratio_mean_rented_to_mean_total)),"count/share reconciliation");return l};
 for(const model of models){
  const rr=weekly.filter(r=>r.gpu_name===model).sort((a,b)=>a.period_end.localeCompare(b.period_end));req(rr.length===130,"weekly model rows");
  for(let i=0;i<rr.length;i++){const a=rr[i];req(date(a.period_end)===date("2024-06-09")+i*7*days&&date(a.period_end)-date(a.period_start)===6*days,"weekly calendar");if(i===0)continue;const prev=rr[i-1],reason=[];
   if(!weekEligible(prev)||!weekEligible(a))reason.push("INCOMPLETE_OR_INVALID_ENDPOINT");if(prev.stratum_source_instances!==a.stratum_source_instances)reason.push("SOURCE_REGIME_CHANGED");if(date(a.period_end)-date(prev.period_end)!==7*days)reason.push("NOT_ADJACENT");
   if(reason.length){excluded.push({model,from:prev.period_end,to:a.period_end,reasons:reason.join(";")});continue}
   const x=decompose(weekLevel(prev),weekLevel(a)),z=btc.get(a.period_end),prefix=model.startsWith("H100")?"h100":"a100";
   req(z&&z[prefix+"_regime"]===x.source_regime&&num(z[prefix+"_offer_log_pp"])!==null&&near(100*Math.log(x.to_rented_price/x.from_rented_price),num(z[prefix+"_offer_log_pp"]),1e-6),"CP36 rented return reconciliation");
   const cov=["token_sensitivity_log_pp","hashrate_eh_s_log_pp","btc_usd_log_pp"];req(cov.every(k=>z[k]!==""&&Number.isFinite(num(z[k]))),"missing BTC/token support");
   rows.push({model,...x,...Object.fromEntries(cov.map(k=>[k,num(z[k])]))});
  }
  const eras=[...new Set(rr.filter(weekEligible).map(r=>r.stratum_source_instances))];for(const era of eras){const q=rr.filter(r=>weekEligible(r)&&r.stratum_source_instances===era);endpoint.push({model,eligible_levels:q.length,interpretation:"same-era endpoint contrast; not a chained series",...decompose(weekLevel(q[0]),weekLevel(q.at(-1)))})}
 }
 req(models.every(m=>rows.filter(x=>x.model===m).length===124)&&excluded.length===10,"weekly support count "+rows.length+" "+excluded.length);
 req(rows.filter(x=>x.model===models[0]).map(x=>x.to).join(",")===rows.filter(x=>x.model===models[1]).map(x=>x.to).join(","),"common week dates");
 req(baseline.kind==="ad_hoc"&&baseline.week_label_utc===null&&baseline.status==="captured"&&baseline.metadata.daily.length===28&&baseline.metadata.coverage==="complete_for_reported_strata","CP49 baseline identity");
 for(const model of models){
  const rr=baseline.metadata.daily.filter(x=>x.gpu_name===model),ss=["yes","no"],reg=JSON.stringify(rr[0].source_instance_jobs),missingByState=new Map();
  const levels=Array.from({length:7},(_,i)=>{const t=`2026-12-0${i+1}`,v=ss.map(s=>{const a=rr.filter(x=>x.day_utc===t&&x.rented===s);req(a.length===1,"daily unique");const r=a[0],miss=JSON.stringify(r.missing_count_strata);if(!missingByState.has(s))missingByState.set(s,miss);req(miss===missingByState.get(s)&&r.source_identity_complete===true&&JSON.stringify(r.source_instance_jobs)===reg&&r.zero_count_strata===0&&["invalid_count_strata","orphan_price_strata","positive_count_strata_without_valid_price"].every(k=>r[k].length===0),"CP49 stable reported strata");return r});return level(t,v.map(r=>num(r.observed_count_sum)),v.map(r=>num(r.offer_proxy_usd_per_gpu_hour)),reg)});
  for(let i=1;i<levels.length;i++)daily.push({model,...decompose(levels[i-1],levels[i])});
  endpoint.push({model,eligible_levels:7,interpretation:"CP49 ad-hoc daily first/last; no scheduled week",...decompose(levels[0],levels.at(-1))});
 }
 function stats(q,model,era){const abs=k=>q.map(x=>Math.abs(x[k]));return {model,era,n:q.length,mean_abs_total_pct:round(mean(abs("total_change_pct"))),mean_abs_within_pp:round(mean(abs("within_contribution_pp"))),mean_abs_mix_pp:round(mean(abs("mix_contribution_pp"))),median_abs_within_pp:round(median(abs("within_contribution_pp"))),median_abs_mix_pp:round(median(abs("mix_contribution_pp"))),mix_dominant_n:q.filter(x=>x.mix_dominates).length,sign_reversal_n:q.filter(x=>x.direction_reversed).length,mean_abs_base_vs_fisher_pp:round(mean(q.map(x=>Math.abs(x.base_weight_price_change_pct-x.fisher_price_change_pct))))}}
 const descriptive=[];for(const m of models){const q=rows.filter(x=>x.model===m);descriptive.push(stats(q,m,"all_valid_within_era_links"));for(const era of [...new Set(q.map(x=>x.source_regime))])descriptive.push(stats(q.filter(x=>x.source_regime===era),m,era));descriptive.push(stats(daily.filter(x=>x.model===m),m,"CP49_ad_hoc_daily"))}
 const corr=(a,b)=>{const x=a.map(v=>v-mean(a)),y=b.map(v=>v-mean(b));const den=Math.sqrt(dot(x,x)*dot(y,y));return den?dot(x,y)/den:null};
 const correlations=models.flatMap(model=>["total_change_pct","within_contribution_pp","mix_contribution_pp"].map(k=>{const q=rows.filter(x=>x.model===model);return {model,outcome:k,n:q.length,...Object.fromEntries(["token_sensitivity_log_pp","hashrate_eh_s_log_pp","btc_usd_log_pp"].map(v=>[v,round(corr(q.map(r=>r[k]),q.map(r=>r[v])))]))}}));
 const tests=[];const t=(b,m)=>{req(b,"TEST "+m);tests.push(m)};
 const L=(n,p)=>level("synthetic",n,p,"synthetic");
 const purePrice=decompose(L([1,1],[1,3]),L([1,1],[2,4]));t(near(purePrice.within_delta_usd_gpu_hour,1)&&near(purePrice.mix_delta_usd_gpu_hour,0),"pure price");
 const pureMix=decompose(L([1,1],[1,3]),L([3,1],[1,3]));t(near(pureMix.within_delta_usd_gpu_hour,0)&&near(pureMix.mix_delta_usd_gpu_hour,-.5),"pure mix");
 const opposing=decompose(L([1,1],[1,5]),L([9,1],[2,6]));t(opposing.direction_reversed&&opposing.mix_dominates,"opposing effects");
 const identical=decompose(L([1,2],[1,5]),L([1,2],[1,5]));t(identical.total_change_pct===0&&identical.fisher_price_change_pct===0,"unchanged");
 t(near(corr([1,2,3],[3,2,1]),-1),"correlation");t(excluded.every(x=>x.reasons.includes("INCOMPLETE_OR_INVALID_ENDPOINT")||x.reasons.includes("SOURCE_REGIME_CHANGED")),"excluded boundary");
 t(rows.every(x=>near(x.total_change_pct,x.within_contribution_pp+x.mix_contribution_pp)),"percentage point identity");t(daily.length===12,"ad hoc daily count");
 const rounded=x=>Object.fromEntries(Object.entries(x).map(([k,v])=>[k,typeof v==="number"?round(v):v]));
 const summary={schema_version:1,scope:"TWO_RENTAL_STATE_AGGREGATE_PROXY_DECOMPOSITION_NOT_FINE_STRATUM_FIXED_PRICE_INDEX",weekly_links:rows.length,weekly_links_per_model:124,excluded_links:excluded.length,cp49_daily_links:daily.length,descriptive,endpoint_contrasts:endpoint.map(rounded),correlations,checks:{synthetic_and_boundary:tests,max_identity_residual_lt:1e-10,max_path_average_residual_lt:1e-10,max_fisher_log_residual_lt:1e-12,cp36_rented_return_reconciled:rows.length,common_calendar_support:true},fine_stratum_fixed_index:"WITHHELD_RAW_STRATUM_VALUES_NOT_AVAILABLE_IN_FROZEN_PUBLIC_INPUT",scheduled_observations_added:0,new_market_observations:0,production_predictions:0,new_causal_estimates:0};
 return {summary,weekly:rows.map(rounded),daily:daily.map(rounded),excluded};
}
const here=dirname(fileURLToPath(import.meta.url)),root=resolve(here,'../..');
const d=JSON.parse(readFileSync(resolve(here,'design.json'),'utf8'));
function gitBlob(bytes){return createHash('sha1').update(Buffer.from('blob '+bytes.length+'\0')).update(bytes).digest('hex')}
const inputs=d.inputs.map(f=>{const b=readFileSync(resolve(root,f.path));if(gitBlob(b)!==f.git_blob)throw Error('input blob mismatch '+f.path);return b});
const out=analyze(gunzipSync(inputs[0]).toString('utf8'),inputs[1].toString('utf8'),JSON.parse(inputs[2].toString('utf8')),d);
const csv=x=>{const cols=Object.keys(x[0]),escape=v=>{const a=String(v??"");return /[",\n]/.test(a)?'"'+a.replaceAll('"','""')+'"':a};return cols.join(",")+"\n"+x.map(r=>cols.map(k=>escape(r[k])).join(",")).join("\n")+"\n"};
const files={'summary.json':JSON.stringify(out.summary,null,2)+'\n','weekly_links.csv':csv(out.weekly),'daily_ad_hoc_links.csv':csv(out.daily),'excluded_links.csv':csv(out.excluded)};
if(process.argv.length!==3||process.argv[2]!=='--check')throw Error('use --check');
for(const [f,s] of Object.entries(files))if(readFileSync(resolve(here,f),'utf8')!==s)throw Error('replay differs '+f);
console.log('PASS CP54e: '+out.weekly.length+' weekly model-links; '+out.daily.length+' ad-hoc daily links; '+out.summary.checks.synthetic_and_boundary.length+' checks');
