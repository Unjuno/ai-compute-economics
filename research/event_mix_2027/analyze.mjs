// CP54f: exact event-window decomposition, fixed historical data only.
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {dirname,resolve} from 'node:path';
import {fileURLToPath} from 'node:url';
function analyze(gpu,joint,html,d){
 const assert=(x,m)=>{if(!x)throw Error(m)},day=864e5,week=7*day;
 const date=s=>{assert(/^\d{4}-\d{2}-\d{2}$/.test(s),"date syntax");const t=Date.parse(s+"T00:00:00Z");assert(Number.isFinite(t)&&new Date(t).toISOString().slice(0,10)===s,"date identity");return t},iso=t=>new Date(t).toISOString().slice(0,10);
 const sum=a=>a.reduce((s,v)=>s+v,0),mean=a=>a.length?sum(a)/a.length:null,round=x=>x===null?null:Math.abs(x)<5e-9?0:Number(x.toFixed(8)),near=(x,y)=>Math.abs(x-y)<=1e-7*Math.max(1,Math.abs(x),Math.abs(y));
 const quant=(a,q)=>{if(!a.length)return null;const z=a.slice().sort((x,y)=>x-y),p=(z.length-1)*q,i=Math.floor(p);return z[i]+(p-i)*(z[Math.min(i+1,z.length-1)]-z[i])};
 const parse=s=>{const lines=s.trimEnd().split(/\r?\n/),head=lines.shift().split(",");assert(new Set(head).size===head.length,"CSV header");return lines.map(l=>{assert(!l.includes('"'),"unexpected quoted CSV");const a=l.split(",");assert(a.length===head.length,"CSV width");return Object.fromEntries(head.map((k,i)=>[k,a[i]]))})};
 const models=["A100 SXM4","H100 SXM"],groups=["open_only","closed_only","mixed","other_registered","none_registered"],roles=["open_weight_release","closed_service_candidate","open_family_service","other_market","out_of_scope"];
 const g=parse(gpu),j=parse(joint),keys=["from_proxy_usd_gpu_hour","to_proxy_usd_gpu_hour","from_rented_share","to_rented_share","from_rented_price","to_rented_price","from_available_price","to_available_price","total_delta_usd_gpu_hour","within_delta_usd_gpu_hour","mix_delta_usd_gpu_hour","total_change_pct","within_contribution_pp","mix_contribution_pp","token_sensitivity_log_pp","hashrate_eh_s_log_pp","btc_usd_log_pp"];
 const jmap=new Map(j.map(r=>[date(r.week_ending),r])),gmap=new Map();
 assert(g.length===248&&j.length===124&&jmap.size===124,"frozen panel counts");
 for(const r of g){assert(models.includes(r.model)&&date(r.to)-date(r.from)===week&&!!r.source_regime,"GPU link identity");for(const k of keys){assert(r[k]!==""&&Number.isFinite(Number(r[k])),"GPU numeric");r[k]=Number(r[k])}
 const a=r.from_proxy_usd_gpu_hour,b=r.to_proxy_usd_gpu_hour;assert(a>0&&b>0&&near(b-a,r.total_delta_usd_gpu_hour)&&near(r.total_delta_usd_gpu_hour,r.within_delta_usd_gpu_hour+r.mix_delta_usd_gpu_hour)&&near(r.total_change_pct,r.within_contribution_pp+r.mix_contribution_pp),"weekly decomposition");const t=date(r.to),x=jmap.get(t);assert(x&&x.era===r.source_regime,"joint era");for(const k of keys.slice(-3))assert(x[k]!==""&&near(Number(x[k]),r[k]),"joint BTC/token values");const id=r.model+"|"+t;assert(!gmap.has(id),"duplicate GPU link");gmap.set(id,r)}
 for(const t of jmap.keys())assert(models.every(m=>gmap.has(m+"|"+t)),"common GPU support");
 const marker='<script id="data" type="application/json">',p=html.indexOf(marker);assert(p>=0&&html.indexOf(marker,p+marker.length)<0,"dashboard block");const data=JSON.parse(html.slice(p+marker.length,html.indexOf("</script>",p)));
 assert(data.events.length===292,"event count");
 const events=data.events.map((e,i)=>{assert(roles.includes(e.broad_role)&&e.organization&&e.model_family,"event fields");return {...e,profile_row:i+1,t:date(e.event_date),org_day:JSON.stringify([e.organization,e.event_date])}});
 const start=date("2024-06-09"),last=date("2026-11-29"),anchorDates=Array.from({length:130},(_,i)=>start+i*week);
 assert(anchorDates.at(-1)===last,"calendar length");
 function anchor(t){return t+((7-new Date(t).getUTCDay())%7)*day}
 const classifications=new Map();
 function classified(t,shift){
  const k=t+"|"+shift;if(classifications.has(k))return classifications.get(k);
  const e=events.filter(x=>x.broad_role!=="out_of_scope"&&anchor(x.t+shift*day)===t),o=e.some(x=>x.broad_role==="open_weight_release"),c=e.some(x=>x.broad_role==="closed_service_candidate");
  const v={group:o&&c?"mixed":o?"open_only":c?"closed_only":e.length?"other_registered":"none_registered",events:e,clusters:[...new Set(e.map(x=>x.org_day))]};classifications.set(k,v);return v;
 }
 for(const [t,r] of jmap){const c=classified(t,0);assert(c.group===r.group&&c.events.length===Number(r.event_records)&&c.clusters.length===Number(r.org_day_clusters),"CP54c event reconciliation")}
 function support(t,n){const ts=Array.from({length:n},(_,i)=>t+i*week);if(ts.some(x=>x<start||x>last))return {ok:false,reason:"OUTSIDE_FROZEN_LINK_CALENDAR"};if(ts.some(x=>!jmap.has(x)))return {ok:false,reason:"MISSING_COMMON_LINK"};const eras=[...new Set(ts.map(x=>jmap.get(x).era))];if(eras.length!==1)return {ok:false,reason:"SOURCE_REGIME_CHANGE"};return {ok:true,ts,era:eras[0]}}
 function component(rs){
  assert(rs.length,"window links");for(let i=1;i<rs.length;i++){assert(rs[i-1].to===rs[i].from&&rs[i-1].source_regime===rs[i].source_regime&&near(rs[i-1].to_proxy_usd_gpu_hour,rs[i].from_proxy_usd_gpu_hour)&&near(rs[i-1].to_rented_share,rs[i].from_rented_share)&&near(rs[i-1].to_rented_price,rs[i].from_rented_price)&&near(rs[i-1].to_available_price,rs[i].from_available_price),"window continuity")}
  const a=rs[0],b=rs.at(-1),P0=a.from_proxy_usd_gpu_hour,P1=b.to_proxy_usd_gpu_hour,W=sum(rs.map(x=>x.within_delta_usd_gpu_hour)),M=sum(rs.map(x=>x.mix_delta_usd_gpu_hour)),D=sum(rs.map(x=>x.total_delta_usd_gpu_hour));
  assert(near(P1-P0,D)&&near(D,W+M),"window dollar identity");
  const w0=a.from_rented_share,w1=b.to_rented_share,r0=a.from_rented_price,r1=b.to_rented_price,u0=a.from_available_price,u1=b.to_available_price;
  const directW=(w0+w1)/2*(r1-r0)+(2-w0-w1)/2*(u1-u0),directM=((r0+r1)-(u0+u1))/2*(w1-w0);
  assert(near(P1-P0,directW+directM),"direct endpoint identity");
  const total=100*(P1-P0)/P0,within=100*W/P0,mix=100*M/P0,sg=x=>Math.abs(x)<=1e-8?0:Math.sign(x);
  assert(near(total,within+mix),"window normalized identity");
  return {total,within,mix,direct_within:100*directW/P0,direct_mix:100*directM/P0,path_mix_difference:100*(M-directM)/P0,abs_path_within_gross:100*sum(rs.map(x=>Math.abs(x.within_delta_usd_gpu_hour)))/P0,abs_path_mix_gross:100*sum(rs.map(x=>Math.abs(x.mix_delta_usd_gpu_hour)))/P0,mix_dominates:Math.abs(mix)>Math.abs(within)+1e-8,sign_reversal:sg(total)*sg(within)===-1};
 }
 const fields=["total","within","mix","direct_within","direct_mix","path_mix_difference","abs_path_within_gross","abs_path_mix_gross"],cv=["token_sensitivity_log_pp","hashrate_eh_s_log_pp","btc_usd_log_pp"];
 const windowRows=[],supportRows=[],primaryByDate=new Map();
 for(const shift of [-1,0,1])for(const h of [0,1,2,4])for(const t of anchorDates){
  const n=h+1,classification=classified(t,shift),post=support(t,n),pre=support(t-n*week,n),paired=post.ok&&pre.ok&&post.era===pre.era;
  const preReason=paired?"":!post.ok?"POST_UNSUPPORTED":!pre.ok?pre.reason:"PRE_POST_SOURCE_REGIME_CHANGE";
  const after=Array.from({length:n},(_,i)=>classified(t+i*week,shift)),before=Array.from({length:n},(_,i)=>classified(t-(i+1)*week,shift)),clusters=a=>[...new Set(a.flatMap(x=>x.clusters))];
  const postClusters=clusters(after),futureClusters=clusters(after.slice(1)),preClusters=clusters(before);
  const row={date_shift:shift,horizon:h,anchor_week_ending:iso(t),group:classification.group,anchor_records:classification.events.length,anchor_org_days:classification.clusters.length,post_org_days:postClusters.length,other_post_org_days:postClusters.filter(x=>!classification.clusters.includes(x)).length,future_week_org_days:futureClusters.length,pre_org_days:preClusters.length,post_supported:post.ok,post_exclusion:post.ok?"":post.reason,paired_pre_supported:paired,pre_exclusion:preReason,source_regime:post.era??"",phase_post:(t-start)/week%n,phase_paired:(t-start)/week%(2*n)};
  supportRows.push(row);
  if(!post.ok){if(shift===0&&h===4)primaryByDate.set(t,{row,byModel:{}});continue}
  const context=Object.fromEntries(cv.map(k=>[k,sum(post.ts.map(x=>Number(jmap.get(x)[k])))]));
  const preContext=Object.fromEntries(cv.map(k=>["pre_"+k,paired?sum(pre.ts.map(x=>Number(jmap.get(x)[k]))):null]));
  const byModel={};
  for(const model of models){
   const q=component(post.ts.map(x=>gmap.get(model+"|"+x))),pr=paired?component(pre.ts.map(x=>gmap.get(model+"|"+x))):null;
   const w={...row,model,...context,...preContext,...q,pre_total:pr?.total??null,pre_within:pr?.within??null,pre_mix:pr?.mix??null,net_total:pr?q.total-pr.total:null,net_within:pr?q.within-pr.within:null,net_mix:pr?q.mix-pr.mix:null};
   if(pr)assert(near(w.net_total,w.net_within+w.net_mix),"net identity");windowRows.push(w);byModel[model]=w;
  }
  if(shift===0&&h===4)primaryByDate.set(t,{row,byModel});
 }
 const summarize=(rs,scope,group,model,shift,h,subset)=>{
  const q=rs.map(x=>x),n=q.length,stat=k=>{const a=q.map(x=>x[k]);assert(a.every(Number.isFinite),"summary missing "+k);return {mean:round(mean(a)),median:round(quant(a,.5)),q1:round(quant(a,.25)),q3:round(quant(a,.75)),mean_abs:round(mean(a.map(Math.abs)))}};
  const ks=subset==="post"?[...fields,...cv]:["net_total","net_within","net_mix","pre_total","pre_within","pre_mix","total","within","mix"];
  if(n){const p=subset==="post"?["total","within","mix"]:["net_total","net_within","net_mix"];assert(near(mean(q.map(x=>x[p[0]])),mean(q.map(x=>x[p[1]]))+mean(q.map(x=>x[p[2]]))),"group mean identity")}
  return {scope,date_shift:shift,horizon:h,subset,group,model,n,small_n:n<5,other_post_overlap_n:q.filter(x=>x.other_post_org_days>0).length,future_registered_n:q.filter(x=>x.future_week_org_days>0).length,mix_dominant_n:q.filter(x=>x.mix_dominates).length,sign_reversal_n:q.filter(x=>x.sign_reversal).length,metrics:Object.fromEntries(ks.map(k=>[k,stat(k)]))};
 };
 const summaries=[],contrasts=[];
 function set(q,scope,shift,h,subset){
  for(const m of models){
   const base=q.filter(x=>x.model===m&&(subset==="post"||x.paired_pre_supported)),local=groups.map(g=>summarize(base.filter(x=>x.group===g),scope,g,m,shift,h,subset));
   summaries.push(...local);assert(sum(local.map(x=>x.n))===base.length,"group partition");
   const a=local[0],b=local[1],ok=a.n>=5&&b.n>=5,ks=subset==="post"?["total","within","mix"]:["net_total","net_within","net_mix"];
   const v={scope,date_shift:shift,horizon:h,subset,model:m,n_open:a.n,n_closed:b.n,status:ok?"DESCRIPTIVE":"WITHHELD_MIN_N"};
   for(const k of ks){v[k+"_mean_difference"]=ok?round(a.metrics[k].mean-b.metrics[k].mean):null;v[k+"_median_difference"]=ok?round(a.metrics[k].median-b.metrics[k].median):null}
   contrasts.push(v);
  }
 }
 for(const shift of [-1,0,1])for(const h of [0,1,2,4]){const q=windowRows.filter(x=>x.date_shift===shift&&x.horizon===h);for(const subset of ["post","paired_net"])set(q,"all",shift,h,subset)}
 const primary=windowRows.filter(x=>x.date_shift===0&&x.horizon===4);
 for(const era of ["backfill","vastai-exporter:8622"])for(const subset of ["post","paired_net"])set(primary.filter(x=>x.source_regime===era),"era:"+era,0,4,subset);
 for(let k=0;k<5;k++)set(primary.filter(x=>x.phase_post===k),"phase5:"+k,0,4,"post");
 for(let k=0;k<10;k++)set(primary.filter(x=>x.phase_paired===k),"phase10:"+k,0,4,"paired_net");
 // For every registry row retain original identity and only attach the shared window.
 const profiles=events.map(e=>{
  const t=anchor(e.t),p=primaryByDate.get(t),reason=e.broad_role==="out_of_scope"?"OUT_OF_SCOPE":!p?"OUTSIDE_FROZEN_ANCHOR_CALENDAR":!p.row.post_supported?p.row.post_exclusion:"";
  return {profile_row:e.profile_row,event_date:e.event_date,organization:e.organization,model_family:e.model_family,broad_role:e.broad_role,anchor_week_ending:iso(t),status:reason?"WITHHELD":"SHARED_DESCRIPTIVE_WINDOW",reason,anchor_group:p?.row.group??null,anchor_org_days:p?.row.anchor_org_days??null,other_post_org_days:p?.row.other_post_org_days??null,future_week_org_days:p?.row.future_week_org_days??null,paired_pre_supported:!reason&&p.row.paired_pre_supported,values:reason?null:Object.fromEntries(models.map(m=>[m,Object.fromEntries(["total","within","mix","net_total","net_within","net_mix","direct_within","direct_mix"].map(k=>[k,round(p.byModel[m][k])]))])),attribution:"NOT_IDENTIFIED"};
 });
 const test=[];const t=(x,m)=>{assert(x,"TEST "+m);test.push(m)};
 t(anchor(date("2026-12-06"))===date("2026-12-06")&&anchor(date("2026-12-06")+day)===date("2026-12-13"),"Sunday shift");
 t(!support(date("2026-03-15"),1).ok&&!support(last,2).ok,"missing and right-censored links");
 t(supportRows.length===130*4*3,"all anchors and variants retained");
 t(primary.length%2===0&&primary.length/2===supportRows.filter(x=>x.date_shift===0&&x.horizon===4&&x.post_supported).length,"primary common support");
 t(profiles.length===292&&new Set(profiles.map(x=>x.profile_row)).size===292,"all event rows retained");
 // Synthetic two-state endpoints: path decomposition can differ from endpoint decomposition.
 function syntheticLink(a,b){const P=z=>z.w*z.r+(1-z.w)*z.u, W=((a.w+b.w)/2)*(b.r-a.r)+(1-(a.w+b.w)/2)*(b.u-a.u),M=((a.r+b.r)-(a.u+b.u))/2*(b.w-a.w);return {from:a.t,to:b.t,source_regime:"synthetic",from_proxy_usd_gpu_hour:P(a),to_proxy_usd_gpu_hour:P(b),from_rented_share:a.w,to_rented_share:b.w,from_rented_price:a.r,to_rented_price:b.r,from_available_price:a.u,to_available_price:b.u,total_delta_usd_gpu_hour:P(b)-P(a),within_delta_usd_gpu_hour:W,mix_delta_usd_gpu_hour:M}}
 const a={t:"a",w:.5,r:1,u:5},b={t:"b",w:.9,r:2,u:6},c={t:"c",w:.9,r:3,u:5};
 t(component([syntheticLink(a,b)]).sign_reversal,"synthetic composition reverses sign");
 t(Math.abs(component([syntheticLink(a,b),syntheticLink(b,c)]).path_mix_difference)>1,"synthetic path dependence");
 for(const n of [5,10])for(let k=0;k<n;k++){const ss=primary.filter(x=>x.model===models[0]&&(n===5?x.phase_post===k:x.phase_paired===k&&x.paired_pre_supported)).map(x=>date(x.anchor_week_ending)).sort((a,b)=>a-b);t(ss.every((v,i)=>i===0||v-ss[i-1]>=n*week),"disjoint phase "+n+":"+k)}
 const rounded=r=>Object.fromEntries(Object.entries(r).map(([k,v])=>[k,typeof v==="number"?round(v):v]));
 const primarySupport=supportRows.filter(x=>x.date_shift===0&&x.horizon===4),post=primarySupport.filter(x=>x.post_supported),paired=post.filter(x=>x.paired_pre_supported);
 const stats={schema_version:1,scope:"DESCRIPTIVE_EVENT_WINDOW_GPU_TWO_STATE_DECOMPOSITION",source_event_records:292,anchor_variants:supportRows.length,supported_model_windows:windowRows.length,group_summary_rows:summaries.length,contrast_rows:contrasts.length,primary:{post_weeks:post.length,paired_pre_post_weeks:paired.length,post_other_overlap_weeks:post.filter(x=>x.other_post_org_days>0).length,post_future_registered_weeks:post.filter(x=>x.future_week_org_days>0).length,profiles_supported:profiles.filter(x=>x.status==="SHARED_DESCRIPTIVE_WINDOW").length,profiles_withheld:profiles.filter(x=>x.status==="WITHHELD").length,groups:groups.map(g=>({group:g,post:post.filter(x=>x.group===g).length,paired:paired.filter(x=>x.group===g).length})),source_era_counts:["backfill","vastai-exporter:8622"].map(era=>({era,post:post.filter(x=>x.source_regime===era).length,paired:paired.filter(x=>x.source_regime===era).length})),primary_summaries:summaries.filter(x=>x.scope==="all"&&x.date_shift===0&&x.horizon===4),primary_contrasts:contrasts.filter(x=>x.scope==="all"&&x.date_shift===0&&x.horizon===4),phase_contrasts:contrasts.filter(x=>x.scope.startsWith("phase")),era_contrasts:contrasts.filter(x=>x.scope.startsWith("era:"))},checks:test,production_predictions:0,new_market_observations:0,new_causal_estimates:0};
 return {summary:stats,support:supportRows,windows:windowRows.map(rounded),summaries,contrasts,profiles};
}
const here=dirname(fileURLToPath(import.meta.url)),root=resolve(here,'../..');
const d=JSON.parse(readFileSync(resolve(here,'design.json'),'utf8'));
function gitBlob(b){return createHash('sha1').update(Buffer.from('blob '+b.length+'\0')).update(b).digest('hex')}
const input=d.inputs.map(f=>{const b=readFileSync(resolve(root,f.path));if(gitBlob(b)!==f.git_blob)throw Error('input pin mismatch '+f.path);return b.toString('utf8')});
const out=analyze(...input,d);
const csv=x=>{const ks=Object.keys(x[0]),esc=v=>{const s=v===null?"":typeof v==="object"?JSON.stringify(v):String(v);return /[",\n\r]/.test(s)?'"'+s.replaceAll('"','""')+'"':s};return ks.join(",")+"\n"+x.map(r=>ks.map(k=>esc(r[k])).join(",")).join("\n")+"\n"};
function contrastCsv(x){
 const ks=[...new Set(x.flatMap(r=>Object.keys(r)))],esc=v=>{const s=v==null?"":typeof v==="object"?JSON.stringify(v):String(v);return /[",\n\r]/.test(s)?'"'+s.replaceAll('"','""')+'"':s};
 const rendered=ks.join(",")+"\n"+x.map(r=>ks.map(k=>esc(r[k])).join(",")).join("\n")+"\n";
 // All fields in these contrast rows are numeric or comma-free fixed labels.
 const lines=rendered.trimEnd().split("\n"),head=lines.shift().split(",");
 if(head.length!==20||lines.length!==x.length||rendered.includes("undefined"))throw Error("contrast export schema");
 for(let i=0;i<x.length;i++){const a=lines[i].split(","),r=x[i];if(a.length!==head.length)throw Error("contrast export width");
  for(let j=0;j<head.length;j++){const k=head[j],v=r[k];if(a[j]!==String(v??""))throw Error("contrast field mismatch "+k)}
  const prefix=r.subset==="post"?"":"net_";
  for(const k of ["total","within","mix"])for(const suffix of ["_mean_difference","_median_difference"]){
   const val=r[prefix+k+suffix];if(r.status==="DESCRIPTIVE"?!Number.isFinite(val):val!==null)throw Error("contrast eligibility mismatch");
  }
 }return rendered;
}
const json=x=>JSON.stringify(x,null,2)+"\n";
const files={'summary.json':json(out.summary),'support.csv':csv(out.support),'windows.csv':csv(out.windows),'group_summaries.json':json(out.summaries),'contrasts.csv':contrastCsv(out.contrasts),'event_profiles.json':json(out.profiles)};
if(process.argv.length!==3||process.argv[2]!=='--check')throw Error('use --check');
for(const [f,s] of Object.entries(files))if(readFileSync(resolve(here,f),'utf8')!==s)throw Error('replay differs '+f);
console.log('PASS CP54f: '+out.support.length+' calendar variants, '+out.windows.length+' GPU windows, '+out.profiles.length+' registry rows, '+out.summary.checks.length+' checks');
