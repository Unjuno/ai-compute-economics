// CP54c; frozen historical descriptive analysis, no network or forecast.
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {dirname,resolve} from 'node:path';
import {fileURLToPath} from 'node:url';
function analyze(csv,html,design){
  const req=(x,m)=>{if(!x)throw Error(m)};
  const round=x=>x===null?null:Math.abs(x)<5e-9?0:Number(x.toFixed(8));
  const day=86400000,week=7*day;
  const date=s=>{req(/^\d{4}-\d\d-\d\d$/.test(s),"bad date "+s);const t=Date.parse(s+"T00:00:00Z");req(Number.isFinite(t)&&new Date(t).toISOString().slice(0,10)===s,"date value");return t};
  const iso=t=>new Date(t).toISOString().slice(0,10);
  const avg=x=>x.reduce((s,v)=>s+v,0)/x.length;
  const dot=(x,y)=>x.reduce((s,v,i)=>s+v*y[i],0);
  const quant=(x,q)=>{if(!x.length)return null;const a=x.slice().sort((u,v)=>u-v),p=(a.length-1)*q,i=Math.floor(p);return a[i]+(p-i)*(a[Math.min(i+1,a.length-1)]-a[i])};
  const med=x=>quant(x,.5);
  const corr=(x,y)=>{const a=x.map(v=>v-avg(x)),b=y.map(v=>v-avg(y));const d=Math.sqrt(dot(a,a)*dot(b,b));return d?dot(a,b)/d:null};
  const midrank=(x)=>x.map(v=>100*(x.filter(u=>u<v).length+.5*x.filter(u=>u===v).length)/x.length);
  const marker='<script id="data" type="application/json">',start=html.indexOf(marker);
  req(start>=0&&html.indexOf(marker,start+marker.length)<0,"dashboard JSON marker");
  const end=html.indexOf("</script>",start),data=JSON.parse(html.slice(start+marker.length,end));
  req(data.events.length===design.sample.expected_event_records&&data.levels.length===design.sample.expected_weekly_levels,"dashboard counts");
  for(let i=0;i<data.levels.length;i++)req(date(data.levels[i].week_ending)===date("2024-06-02")+i*week,"dashboard level dates");
  const lines=csv.trim().split(/\r?\n/),header=lines.shift().split(",");
  const fields=[...design.sample.primary_outcomes,...design.sample.variants,...design.sample.btc];
  req(new Set(header).size===header.length&&["week_ending",...fields,"h100_regime","a100_regime"].every(x=>header.includes(x)),"CSV fields");
  const events=new Map();let inPeriodEvents=0,excludedEvents=0;
  const legalRoles=[design.events.roles.open,design.events.roles.closed,...design.events.roles.context,design.events.roles.excluded];
  for(const e of data.events){
    req(legalRoles.includes(e.broad_role)&&typeof e.organization==="string"&&e.organization.length&&typeof e.model_family==="string","event identity");
    const t=date(e.event_date),s=t+((7-new Date(t).getUTCDay())%7)*day;
    if(e.broad_role===design.events.roles.excluded||s<date("2024-06-02")||s>date("2026-11-29")){excludedEvents++;continue}
    inPeriodEvents++;
    const k=iso(s);if(!events.has(k))events.set(k,[]);events.get(k).push(e);
  }
  const all=lines.map((line,i)=>{
    req(!line.includes('"'),"unexpected quoted CSV field");const vals=line.split(",");req(vals.length===header.length,"CSV arity");
    const r=Object.fromEntries(header.map((k,j)=>[k,vals[j]]));const t=date(r.week_ending);
    req(t===date("2024-06-09")+i*week&&new Date(t).getUTCDay()===0,"weekly date sequence");
    for(const f of fields){if(r[f]==="")r[f]=null;else{req(/^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?$/.test(r[f])&&Number.isFinite(Number(r[f])),"invalid numeric");r[f]=Number(r[f]);}}
    const p=data.levels[i],q=data.levels[i+1];
    req(q.week_ending===r.week_ending&&p.h100_regime!==undefined&&q.h100_regime!==undefined,"dashboard levels alignment");
    for(const [f,k,regime] of [["token_sensitivity_log_pp","token_sensitivity",null],["token_raw_log_pp","token_raw",null],["token_dynamic_log_pp","token_dynamic",null],["h100_offer_log_pp","h100_offer","h100_regime"],["a100_offer_log_pp","a100_offer","a100_regime"],["hashrate_eh_s_log_pp","hashrate_eh_s",null],["btc_usd_log_pp","btc_usd",null]]){
      if(r[f]!==null){
        req(Number(p[k])>0&&Number(q[k])>0&&(!regime||(p[regime]===q[regime]&&q[regime]===r[regime]&&!!q[regime])),"nonpositive or crossed source level");
        req(Math.abs(r[f]-100*Math.log(Number(q[k])/Number(p[k])))<1e-6,"saved return/level mismatch "+f+" "+r.week_ending);
      }
    }
    return r;
  });
  req(all.length===130&&all.at(-1).week_ending==="2026-11-29","weekly input span");
  const primary=all.filter(r=>[...design.sample.primary_outcomes,...design.sample.btc].every(k=>r[k]!==null)&&r.h100_regime===r.a100_regime&&!!r.h100_regime);
  req(primary.length===design.sample.expected_common_primary_changes,"primary complete count "+primary.length);
  const rows=primary.filter(r=>fields.every(k=>r[k]!==null));
  req(rows.length===primary.length,"variant support differs; review needed");
  const regimes=[...new Set(rows.map(r=>r.h100_regime))];req(regimes.length===2&&regimes.includes("backfill"),"source era count");
  for(const r of rows){
    const ev=events.get(r.week_ending)??[],o=ev.some(x=>x.broad_role===design.events.roles.open),c=ev.some(x=>x.broad_role===design.events.roles.closed);
    r.group=o&&c?"mixed":o?"open_only":c?"closed_only":ev.length?"other_registered":"none_registered";r.main=o||c?1:0;r.era=r.h100_regime;
    r.event_records=ev.length;r.org_day_clusters=new Set(ev.map(e=>JSON.stringify([e.organization,e.event_date]))).size;
    r.event_context=ev.map(e=>({date:e.event_date,organization:e.organization,model:e.model_family,role:e.broad_role}));
    r.quarter=r.week_ending.slice(0,4)+"Q"+(Math.floor((Number(r.week_ending.slice(5,7))-1)/3)+1);
  }
  let rankChecks=0;
  for(const era of regimes){
    const rr=rows.filter(r=>r.era===era);
    for(const f of fields){const vals=rr.map(r=>Math.abs(r[f])),ranks=midrank(vals);req(Math.abs(avg(ranks)-50)<1e-10,"rank average");rankChecks++;
      rr.forEach((r,i)=>{r["rank_"+f]=ranks[i]});}
  }
  const t="token_sensitivity_log_pp",h="h100_offer_log_pp",a="a100_offer_log_pp",bh="hashrate_eh_s_log_pp",bp="btc_usd_log_pp";
  for(const r of rows){
    const R=k=>r["rank_"+k];r.score=(2*R(t)+R(h)+R(a))/4;
    r.score_raw=(2*R("token_raw_log_pp")+R(h)+R(a))/4;
    r.score_dynamic=(2*R("token_dynamic_log_pp")+R(h)+R(a))/4;
    r.score_equal_series=(R(t)+R(h)+R(a))/3;
    const signs=[r[t],r[h],r[a]].map(Math.sign);
    r.direction=signs.every(x=>x===1)?"all_positive":signs.every(x=>x===-1)?"all_negative":signs.includes(-1)&&signs.includes(1)?"mixed_positive_negative":signs.every(x=>x===0)?"all_zero":"one_sided_with_zero";
    r.high=r.score>=75;
  }
  function summarize(rr,label){
    const x=rr.map(r=>r.score);return {group:label,n:rr.length,median_score:round(med(x)),q1_score:round(quant(x,.25)),q3_score:round(quant(x,.75)),mean_score:rr.length?round(avg(x)):null,high_n:rr.filter(r=>r.high).length,high_fraction:rr.length?round(rr.filter(r=>r.high).length/rr.length):null,median_signed_log_pp:Object.fromEntries([t,h,a].map(k=>[k,round(med(rr.map(r=>r[k])))])),median_abs_btc_hash_rank:round(med(rr.map(r=>r["rank_"+bh]))),median_abs_btc_price_rank:round(med(rr.map(r=>r["rank_"+bp]))),direction_counts:Object.fromEntries(["all_positive","all_negative","mixed_positive_negative","one_sided_with_zero","all_zero"].map(k=>[k,rr.filter(r=>r.direction===k).length]))};
  }
  const groups=[...design.events.cohorts.map(g=>summarize(rows.filter(r=>r.group===g),g)),summarize(rows.filter(r=>r.main===1),"main_registered"),summarize(rows.filter(r=>r.main===0),"no_main_registered"),summarize(rows,"all")];
  const names=[t,h,a,bh,bp];
  const matrix=(rank)=>names.map(k=>({series:k,...Object.fromEntries(names.map(l=>[l,round(corr(rows.map(r=>r[rank?"rank_"+k:k]),rows.map(r=>r[rank?"rank_"+l:l])))]))}));
  // Solve by pivoted Gaussian elimination on normal equations; independent MGS QR below.
  function solve(A,b){
    const p=b.length,m=A.map((r,i)=>r.slice().concat(b[i]));
    for(let j=0;j<p;j++){let k=j;for(let i=j+1;i<p;i++)if(Math.abs(m[i][j])>Math.abs(m[k][j]))k=i;
      req(Math.abs(m[k][j])>1e-10,"singular normal equations");[m[j],m[k]]=[m[k],m[j]];
      const v=m[j][j];for(let l=j;l<=p;l++)m[j][l]/=v;
      for(let i=0;i<p;i++)if(i!==j){const c=m[i][j];for(let l=j;l<=p;l++)m[i][l]-=c*m[j][l];}
    }return m.map(r=>r[p]);
  }
  function qrFit(X,y){
    const n=X.length,p=X[0].length,Q=[],R=Array.from({length:p},()=>Array(p).fill(0));
    for(let j=0;j<p;j++){let v=X.map(r=>r[j]);for(let k=0;k<j;k++){R[k][j]=dot(Q[k],v);v=v.map((x,i)=>x-R[k][j]*Q[k][i]);}
      R[j][j]=Math.sqrt(dot(v,v));req(R[j][j]>1e-9,"rank deficient QR");Q.push(v.map(x=>x/R[j][j]));}
    const z=Q.map(q=>dot(q,y)),b=Array(p).fill(0);for(let j=p-1;j>=0;j--)b[j]=(z[j]-R[j].slice(j+1).reduce((s,r,k)=>s+r*b[j+1+k],0))/R[j][j];return b;
  }
  let fitChecks=0,maxQr=0,maxOrth=0,maxHac=0;
  function regression(rr,score,includeEra,label){
    if(rr.length<25)return {label,n:rr.length,status:"WITHHELD_MIN_N"};
    const cols=["intercept","main_event","abs_hash_rank_per10","abs_btc_price_rank_per10",...(includeEra?["live_era"]:[])];
    const X=rr.map(r=>[1,r.main,r["rank_"+bh]/10,r["rank_"+bp]/10,...(includeEra?[r.era==="backfill"?0:1]:[])]),y=rr.map(r=>r[score]),n=X.length,p=cols.length;
    const XtX=Array.from({length:p},(_,i)=>Array.from({length:p},(_,j)=>X.reduce((s,r)=>s+r[i]*r[j],0)));
    const Xty=Array.from({length:p},(_,i)=>X.reduce((s,r,k)=>s+r[i]*y[k],0));
    let beta,bq,inv;
    try{beta=solve(XtX,Xty);bq=qrFit(X,y);inv=Array.from({length:p},(_,j)=>solve(XtX,Array.from({length:p},(_,i)=>i===j?1:0)));}catch(e){return {label,n,status:"WITHHELD_RANK",reason:String(e.message)}}
    const qrErr=Math.max(...beta.map((v,i)=>Math.abs(v-bq[i])));req(qrErr<1e-8,"OLS QR mismatch");maxQr=Math.max(maxQr,qrErr);
    const e=y.map((v,i)=>v-dot(X[i],beta)),orth=Math.max(...cols.map((_,j)=>Math.abs(X.reduce((s,r,i)=>s+r[j]*e[i],0))));req(orth<1e-7,"residual orthogonality");maxOrth=Math.max(maxOrth,orth);
    const sse=dot(e,e),centered=y.map(v=>v-avg(y)),sst=dot(centered,centered);
    const X0=X.map(r=>r.filter((_,i)=>i!==2)),b0=qrFit(X0,y),e0=y.map((v,i)=>v-dot(X0[i],b0)),sse0=dot(e0,e0);
    req(sse<=sse0+1e-8,"nested residual inequality");
    const times=rr.map(r=>date(r.week_ending)),kernel=(i,j)=>Math.max(0,1-Math.abs(times[i]-times[j])/week/5);
    // HAC sandwich meat and independent direct projected residual form.
    const U=X.map((r,i)=>r.map(v=>v*e[i])),meat=Array.from({length:p},()=>Array(p).fill(0));
    for(let i=0;i<n;i++)for(let j=0;j<n;j++){const w=kernel(i,j);if(!w)continue;for(let k=0;k<p;k++)for(let l=0;l<p;l++)meat[k][l]+=w*U[i][k]*U[j][l];}
    const se=cols.map((_,k)=>{
      let v=0;for(let i=0;i<p;i++)for(let j=0;j<p;j++)v+=inv[k][i]*meat[i][j]*inv[k][j];
      const z=U.map(u=>dot(inv[k],u));let v2=dot(z,z);for(let i=0;i<n;i++)for(let j=0;j<i;j++)v2+=2*kernel(i,j)*z[i]*z[j];
      const err=Math.abs(v-v2);req(err<1e-8*Math.max(1,Math.abs(v2)),"HAC projected mismatch");maxHac=Math.max(maxHac,err);
      req(v>=-1e-8,"negative variance");return Math.sqrt(Math.max(v,0)*n/(n-p));
    });
    fitChecks++;
    return {label,n,status:"DESCRIPTIVE_ONLY",r_squared:round(1-sse/sst),hash_partial_r_squared:round(sse0>0?(sse0-sse)/sse0:null),coefficients:cols.map((k,i)=>({term:k,coefficient:round(beta[i]),hac4_se:round(se[i]),nominal95_low:round(beta[i]-1.959963984540054*se[i]),nominal95_high:round(beta[i]+1.959963984540054*se[i])}))};
  }
  const fits=[regression(rows,"score",true,"primary"),regression(rows,"score_raw",true,"token_raw"),regression(rows,"score_dynamic",true,"token_dynamic"),regression(rows,"score_equal_series",true,"equal_three_series"),...regimes.map(e=>regression(rows.filter(r=>r.era===e),"score",false,"era_"+e))];
  const quarters=[...new Set(rows.map(r=>r.quarter))].sort(),loo=quarters.map(q=>regression(rows.filter(r=>r.quarter!==q),"score",true,"omit_"+q));
  const sens=term=>{const x=loo.filter(f=>f.status==="DESCRIPTIVE_ONLY").map(f=>f.coefficients.find(c=>c.term===term).coefficient);return {n_fits:x.length,min:round(Math.min(...x)),max:round(Math.max(...x)),positive:x.filter(v=>v>0).length,negative:x.filter(v=>v<0).length,zero:x.filter(v=>v===0).length}};
  const top=rows.slice().sort((u,v)=>v.score-u.score||u.week_ending.localeCompare(v.week_ending)).slice(0,10).map(r=>({week_ending:r.week_ending,era:r.era,group:r.group,score:round(r.score),signed_log_pp:Object.fromEntries(names.map(k=>[k,r[k]])),event_records:r.event_records,org_day_clusters:r.org_day_clusters,events:r.event_context}));
  const panel=rows.map(r=>({week_ending:r.week_ending,era:r.era,group:r.group,main_event:r.main,event_records:r.event_records,org_day_clusters:r.org_day_clusters,...Object.fromEntries(fields.map(k=>[k,r[k]])),...Object.fromEntries(fields.map(k=>["abs_rank_"+k,round(r["rank_"+k])])),score:round(r.score),score_raw:round(r.score_raw),score_dynamic:round(r.score_dynamic),score_equal_series:round(r.score_equal_series),high:r.high,direction:r.direction}));
  req(groups.slice(0,5).reduce((s,g)=>s+g.n,0)===rows.length&&groups[5].n+groups[6].n===rows.length,"cohort partition");
  req(panel.every(r=>r.score>=0&&r.score<=100),"score range");
  req(midrank([0,0,1,2]).map(round).join(",")==="25,25,62.5,87.5","tie example");
  req(Math.abs(corr([1,2,3],[2,4,6])-1)<1e-12&&Math.abs(corr([1,2,3],[6,4,2])+1)<1e-12,"correlation examples");
  req(Math.abs(avg(rows.map(r=>r.score))-50)<1e-10,"score mean midrank");
  const independentEventCount=rows.reduce((s,r)=>s+data.events.filter(e=>legalRoles.includes(e.broad_role)&&e.broad_role!==design.events.roles.excluded&&date(e.event_date)>=date(r.week_ending)-6*day&&date(e.event_date)<=date(r.week_ending)).length,0);
  req(independentEventCount===rows.reduce((s,r)=>s+r.event_records,0),"independent event range assignment");
  const summary={schema_version:1,scope:"RETROSPECTIVE_DESCRIPTIVE_JOINT_MARKET_MOVEMENT",sample:{input_weekly_changes:all.length,common_weeks:rows.length,first:rows[0].week_ending,last:rows.at(-1).week_ending,excluded_weeks:all.filter(r=>!rows.some(v=>v.week_ending===r.week_ending)).map(r=>r.week_ending),source_eras:regimes.map(era=>({era,n:rows.filter(r=>r.era===era).length})),registry_records:data.events.length,in_period_in_scope_records:inPeriodEvents,out_of_scope_or_period_records:excludedEvents,common_sample_event_records:independentEventCount,common_sample_unique_org_day_clusters:rows.reduce((s,r)=>s+r.org_day_clusters,0)},groups,mean_score_difference_main_minus_no_main:round(groups[5].mean_score-groups[6].mean_score),signed_correlations:matrix(false),absolute_rank_correlations:matrix(true),fits,quarter_deletion:{fits:loo,main_event:sens("main_event"),hash:sens("abs_hash_rank_per10")},top10_calendar_weeks:top,checks:{within_era_rank_mean_checks:rankChecks,successful_regressions:fitChecks,max_abs_qr_coefficient_error:round(maxQr),max_abs_residual_orthogonality:round(maxOrth),max_abs_hac_variance_error:round(maxHac),cohort_partition:true,return_level_reconciliation:true,independent_calendar_assignment:true,synthetic_tie_and_correlation:true},new_market_observations:0,new_production_forecasts:0,new_causal_estimates:0,scientific_scope:"No predictive or causal claim; CP37 fixed historical forecast unchanged. Coin Metrics Community Data CC BY-NC 4.0; inherited source terms retained."};
  return {summary,panel};
}
const here=dirname(fileURLToPath(import.meta.url)),root=resolve(here,'../..');
const design=JSON.parse(readFileSync(resolve(here,'design.json'),'utf8'));
function gitBlob(bytes){return createHash('sha1').update(Buffer.from('blob '+bytes.length+'\0')).update(bytes).digest('hex')}
const inputs=design.input_files.map(f=>{const b=readFileSync(resolve(root,f.path));if(gitBlob(b)!==f.git_blob)throw Error('git blob mismatch '+f.path);if(f.sha256&&createHash('sha256').update(b).digest('hex')!==f.sha256)throw Error('SHA256 mismatch');return b.toString('utf8')});
const {summary,panel}=analyze(...inputs,design);
const csvOut=p=>{const ks=Object.keys(p[0]);return ks.join(",")+"\n"+p.map(r=>ks.map(k=>String(r[k])).join(",")).join("\n")+"\n"};
const outputs={'summary.json':JSON.stringify(summary,null,2)+'\n','weekly_joint_panel.csv':csvOut(panel)};
if(process.argv[2]==='--check'){for(const [n,v] of Object.entries(outputs)){if(readFileSync(resolve(here,n),'utf8')!==v)throw Error('regenerated output differs: '+n)}console.log('PASS CP54c: '+panel.length+' weeks; '+summary.checks.successful_regressions+' QR/HAC cross-checks');}
else if(process.argv.length===2)process.stdout.write(outputs['summary.json']);else throw Error('use --check or no argument');
