// CP54i offline conditional simulation; Node.js 22+, CPU binary64, stdlib only.
import {readFileSync} from "node:fs";
import {createHash} from "node:crypto";
import {dirname,resolve} from "node:path";
import {fileURLToPath} from "node:url";
function analyze(prior,raw,d){
 const req=(b,m)=>{if(!b)throw Error(m)},week=604800000,dt=s=>Date.parse(s+"T00:00:00Z"),iso=t=>new Date(t).toISOString().slice(0,10),sum=a=>a.reduce((s,x)=>s+x,0),mean=a=>sum(a)/a.length,keys=prior.outcomes.map(x=>x.outcome),B=prior.outcomes.map(x=>x.baseline.mae),critN=2.3939798;
 function rng(seed){let s=seed>>>0;req(s!==0,"seed");return ()=>{s^=s<<13;s^=s>>>17;s^=s<<5;return (s>>>0)/4294967296}}
 function wilson(k,n){const z=1.95996398454,p=k/n,den=1+z*z/n,c=(p+z*z/(2*n))/den,h=z*Math.sqrt(p*(1-p)/n+z*z/(4*n*n))/den;return {count:k,n,rate:p,lo:Math.max(0,c-h),hi:Math.min(1,c+h)}}
 function stat(v,t){const n=v.length;req(n>=2&&t.length===n,"stat dimensions");const m=mean(v),z=v.map(x=>x-m);let meat=sum(z.map(x=>x*x));for(let i=1;i<n;i++)for(let j=i-1;j>=0;j--){const k=t[i]-t[j];if(k>4)break;req(k>0&&Number.isInteger(k),"calendar lag");meat+=2*(1-k/5)*z[i]*z[j]}req(meat>0,"degenerate HAC variance");const se=Math.sqrt(meat/(n*(n-1)));return {m,se,z:m/se}}
 // Independent dense HAC plus location-shift check.
 const v=[1,-2,3,1,-1],t=[0,1,4,5,9],s=stat(v,t),m=mean(v),dense=sum(v.map((a,i)=>sum(v.map((b,j)=>(a-m)*(b-m)*Math.max(0,1-Math.abs(t[i]-t[j])/5)))));req(Math.abs(s.se-Math.sqrt(dense/20))<1e-12&&Math.abs(stat(v.map(x=>x+2),t).se-s.se)<1e-12,"HAC test");
 const by=new Map();for(const p of prior.predictions){let a=by.get(p.target);if(!a){a={regime:p.regime,v:Array(3).fill(null)};by.set(p.target,a)}const j=keys.indexOf(p.outcome);req(j>=0&&a.v[j]===null&&a.regime===p.regime,"prior pairing");a.v[j]=Math.abs(p.actual-p.baseline)-Math.abs(p.actual-p.hash)}
 const grid=[];for(let t=dt(prior.first_test);t<=dt(prior.last_test);t+=week){const a=by.get(iso(t));if(a)req(a.v.every(Number.isFinite),"complete outcome vector");grid.push(a??null)}
 req(by.size===65&&grid.filter(Boolean).length===65&&keys.length===3,"historical loss rows");
 const cut=grid.findIndex(x=>x?.regime!=="backfill"&&x!==null);req(cut>0&&grid.slice(0,cut).every(x=>!x||x.regime==="backfill")&&grid.slice(cut).every(x=>!x||x.regime!=="backfill"),"regime ordering");
 const pools={all:grid,backfill:grid.slice(0,cut),exporter:grid.slice(cut)};const centered={};
 for(const [k,a] of Object.entries(pools)){const mu=keys.map((_,j)=>mean(a.filter(Boolean).map(x=>x.v[j])));centered[k]=a.map(x=>x?x.v.map((v,j)=>v-mu[j]):null);req(keys.every((_,j)=>Math.abs(mean(centered[k].filter(Boolean).map(x=>x[j])))<1e-12),"null centering")}
 const L=d.loss_experiment;
 function draw(sc,U){const p=centered[sc.pool],a=[];while(a.length<L.horizon_calendar_slots){const start=Math.floor(U()*p.length);for(let i=0;i<sc.block&&a.length<L.horizon_calendar_slots;i++)a.push(p[(start+i)%p.length])}
  const n=a.filter(Boolean).length;if(n<L.eligible_n)return {n};const idx=[];const vs=[[],[],[]];for(let i=0;i<a.length&&idx.length<L.eligible_n;i++)if(a[i]){idx.push(i);for(let j=0;j<3;j++)vs[j].push(a[i][j])}
  return {n,stats:vs.map(x=>stat(x,idx))}
 }
 function samples(sc,seed,N,consume){const U=rng(seed),hist={};let accepted=0,attempts=0;while(accepted<N){req(++attempts<=200000,"acceptance cap");const a=draw(sc,U);hist[a.n]=(hist[a.n]??0)+1;if(!a.stats)continue;accepted++;consume(a.stats)}return {accepted,attempts,acceptance:accepted/attempts,raw_support_histogram:hist}}
 const cal=[];const calmeta=samples(L.scenarios[0],L.calibration.seed,L.calibration.accepted,s=>cal.push(Math.max(...s.map(x=>Math.abs(x.z)))));cal.sort((a,b)=>a-b);const critical=cal[Math.ceil((cal.length+1)*.95)-1];req(Number.isFinite(critical)&&critical>0,"calibration critical");
 const methods=[{id:"normal_bonferroni",critical:critN},{id:"fixed_max_t",critical}],valid=[];
 for(let si=0;si<L.scenarios.length;si++){const sc=L.scenarios[si],counts=methods.map(()=>L.validation.shifts.map(()=>({two:[0,0,0],pos:[0,0,0],any_two:0,any_pos:0,all_pos:0})));
  const meta=samples(sc,L.validation.seeds[si],L.validation.accepted_per_scenario,ss=>{for(let a=0;a<methods.length;a++)for(let b=0;b<L.validation.shifts.length;b++){const r=L.validation.shifts[b],z=ss.map((x,j)=>x.z+r*B[j]/x.se),c=methods[a].critical,o=counts[a][b];let at=false,ap=false,all=true;for(let j=0;j<3;j++){const tt=Math.abs(z[j])>c,pp=z[j]>c;if(tt){o.two[j]++;at=true}if(pp){o.pos[j]++;ap=true}else all=false}o.any_two+=+at;o.any_pos+=+ap;o.all_pos+=+all}});
  const N=meta.accepted;valid.push({scenario:sc.id,...meta,methods:methods.map((a,i)=>({...a,shifts:L.validation.shifts.map((r,b)=>{const o=counts[i][b];return {relative_shift:r,per_series:keys.map((k,j)=>({outcome:k,two_sided:wilson(o.two[j],N),positive:wilson(o.pos[j],N)})),any_two:wilson(o.any_two,N),any_positive:wilson(o.any_pos,N),all_positive:wilson(o.all_pos,N)}})}))})
 }
 // Conditional coefficient-null refitting experiment on the fixed CP36 calendar.
 const lines=raw.trimEnd().split(/\r?\n/),header=lines.shift().split(","),rows=lines.map((l,i)=>{const v=l.split(",");req(v.length===header.length,"csv width");const r=Object.fromEntries(header.map((k,j)=>[k,v[j]]));req(dt(r.week_ending)===dt("2024-06-09")+i*week,"CP36 calendar");return r});
 req(rows.length===130,"CP36 dimensions");
 const val=(r,k)=>r&&r[k]!==""&&r[k]!=null&&Number.isFinite(Number(r[k]))?Number(r[k]):null;
 const eligible=rows.map((a,i)=>{if(i<2)return false;const b=rows[i-2];return keys.every(k=>val(a,k)!==null&&val(b,k)!==null)&&["btc_usd_log_pp","hashrate_eh_s_log_pp"].every(k=>val(b,k)!==null)&&["h100_regime","a100_regime"].every(k=>a[k]&&a[k]===b[k])});
 req(eligible.filter(Boolean).length===118,"CP54h eligibility");
 const dates=rows.map(x=>x.week_ending),first=dates.indexOf(prior.first_test),last=dates.indexOf(prior.last_test),windows=[{id:"early46",lo:first,hi:first+45},{id:"late46",lo:last-45,hi:last}];req(first>=2&&last===129&&first+45<=last,"window bounds");
 const price=rows.map((_,i)=>i<2?0:val(rows[i-2],"btc_usd_log_pp")??0),hash=rows.map((_,i)=>i<2?0:val(rows[i-2],"hashrate_eh_s_log_pp")??0);
 function empty(){return {A:Array.from({length:4},()=>Array(4).fill(0)),b:Array(4).fill(0)}}
 function add(a,x,y){for(let i=0;i<4;i++){a.b[i]+=x[i]*y;for(let j=0;j<4;j++)a.A[i][j]+=x[i]*x[j]}}
 function solve(a,p){const M=a.A.slice(0,p).map((r,i)=>[...r.slice(0,p),a.b[i]]);for(let i=0;i<p;i++){let j=i;for(let k=i+1;k<p;k++)if(Math.abs(M[k][i])>Math.abs(M[j][i]))j=k;[M[i],M[j]]=[M[j],M[i]];const z=M[i][i];req(Math.abs(z)>1e-10,"singular refit");for(let k=i;k<=p;k++)M[i][k]/=z;for(let j=0;j<p;j++)if(j!==i){const z=M[j][i];for(let k=i;k<=p;k++)M[j][k]-=z*M[i][k]}}return M.map(r=>r[p])}
 const dot=(a,b)=>sum(a.map((v,i)=>v*b[i])),hist=rows.map(r=>keys.map(k=>val(r,k))),coeff=keys.map((_,j)=>{const a=empty();for(let i=2;i<rows.length;i++)if(eligible[i])add(a,[1,hist[i-2][j],price[i],hash[i]],hist[i][j]);return solve(a,3)});
 req(coeff.every(c=>Math.abs(c[1])<1),"unstable AR2 null");
 const res=rows.flatMap((_,i)=>eligible[i]?[keys.map((_,j)=>hist[i][j]-dot(coeff[j],[1,hist[i-2][j],price[i]]))]:[]),rmean=keys.map((_,j)=>mean(res.map(x=>x[j]))),innov=res.map(x=>x.map((v,j)=>v-rmean[j]));
 // Fit independently on the historical replay to verify the sufficient-statistic implementation.
 function replay(y){
  const a=keys.map(empty),p=[];let train=0;
  for(let i=2;i<rows.length;i++){const k=i-2;if(k>=2&&eligible[k]){for(let j=0;j<3;j++)add(a[j],[1,y[k-2][j],price[k],hash[k]],y[k][j]);train++}
   if(!eligible[i]||train<52)continue;
   const q=keys.map((_,j)=>{const x=[1,y[i-2][j],price[i],hash[i]],base=dot(solve(a[j],3),x),full=dot(solve(a[j],4),x);return {base,full,zero:Math.abs(y[i][j]),e0:Math.abs(y[i][j]-base),e1:Math.abs(y[i][j]-full)}});
   p.push({i,train,q});
  }return p
 }
 const verify=replay(hist);req(verify.length===65,"refit historical replay");
 let fitChecks=0;for(const p of verify)for(let j=0;j<3;j++){const q=prior.predictions.find(r=>r.target===dates[p.i]&&r.outcome===keys[j]);req(q&&q.train_n===p.train&&Math.abs(q.baseline-p.q[j].base)<1e-7&&Math.abs(q.hash-p.q[j].full)<1e-7,"historical refit mismatch");fitChecks+=2}
 const reps=d.refit_experiment.replicates,U=rng(d.refit_experiment.seed),out=windows.map(w=>({...w,n:verify.filter(p=>p.i>=w.lo&&p.i<=w.hi).length,improvement:[0,0,0],base_mae:[0,0,0],hash_mae:[0,0,0],zero_mae:[0,0,0],zero_best:[0,0,0],methods:methods.map(a=>({...a,pos:[0,0,0],any_pos:0}))}));
 for(let r=0;r<reps;r++){const y=[hist[0].map(x=>x??0),hist[1].map(x=>x??0)];for(let i=2;i<rows.length;i++){const e=innov[Math.floor(U()*innov.length)];y.push(keys.map((_,j)=>dot(coeff[j],[1,y[i-2][j],price[i]])+e[j]))}
  const p=replay(y);req(p.length===65,"simulation common support");
  for(const w of out){const a=p.filter(q=>q.i>=w.lo&&q.i<=w.hi),tt=a.map(q=>q.i);req(a.length===w.n,"fixed window support");const z=[];
   for(let j=0;j<3;j++){const b=mean(a.map(x=>x.q[j].e0)),h=mean(a.map(x=>x.q[j].e1)),zero=mean(a.map(x=>x.q[j].zero));req(b>0,"positive baseline");w.improvement[j]+=(b-h)/b;w.base_mae[j]+=b;w.hash_mae[j]+=h;w.zero_mae[j]+=zero;w.zero_best[j]+=+(zero<=b&&zero<=h);z.push(stat(a.map(x=>x.q[j].e0-x.q[j].e1),tt).z)}
   for(const m of w.methods){let any=false;for(let j=0;j<3;j++)if(z[j]>m.critical){m.pos[j]++;any=true}m.any_pos+=+any}
  }
 }
 return {checkpoint:"54i",scope:"CONDITIONAL_SYNTHETIC_DIAGNOSTIC_ONLY",production_enabled:false,production_forecasts:0,outcomes:keys,baseline_mae:B,pools:Object.fromEntries(Object.entries(pools).map(([k,v])=>[k,{calendar_slots:v.length,supported:v.filter(Boolean).length}])),calibration:{...calmeta,critical,normal_critical:critN},validation:valid,criterion:methods.map(m=>({method:m.id,all_wilson_upper_le_006:valid.every(v=>v.methods.find(x=>x.id===m.id).shifts[0].any_two.hi<=.06)})),refit:{replicates:reps,coefficients:coeff,innovation_vectors:innov.length,independent_historical_prediction_checks:fitChecks,windows:out.map(w=>({id:w.id,first:dates[w.lo],last:dates[w.hi],calendar_slots:46,supported:w.n,per_series:keys.map((k,j)=>({outcome:k,mean_relative_mae_improvement:w.improvement[j]/reps,mean_baseline_mae:w.base_mae[j]/reps,mean_hash_mae:w.hash_mae[j]/reps,mean_zero_mae:w.zero_mae[j]/reps,zero_best:wilson(w.zero_best[j],reps)})),methods:w.methods.map(m=>({id:m.id,critical:m.critical,positive:m.pos.map((k,j)=>({outcome:keys[j],...wilson(k,reps)})),any_positive:wilson(m.any_pos,reps)}))}))},checks:{dense_hac:true,location_shift:true,centered_pools:3,historical_predictions:fitChecks}};
}
const here=dirname(fileURLToPath(import.meta.url)),root=resolve(here,"../..");
const d=JSON.parse(readFileSync(resolve(here,"design.json"),"utf8"));
const raw=d.inputs.map(f=>{const b=readFileSync(resolve(root,f.path));const sha=createHash("sha1").update("blob "+b.length+"\0").update(b).digest("hex");if(sha!==f.git_blob)throw Error("blob pin mismatch "+f.path);if(f.sha256&&createHash("sha256").update(b).digest("hex")!==f.sha256)throw Error("sha256 mismatch");return b.toString("utf8")});
const round=x=>typeof x==="number"?Number(x.toFixed(10)):Array.isArray(x)?x.map(round):x&&typeof x==="object"?Object.fromEntries(Object.entries(x).map(([k,v])=>[k,round(v)])):x;
const out=round(analyze(JSON.parse(raw[0]),raw[1],d));
function same(a,b){return typeof a==="number"&&typeof b==="number"?Math.abs(a-b)<=1e-8*Math.max(1,Math.abs(a),Math.abs(b)):a===b?true:Array.isArray(a)&&Array.isArray(b)?a.length===b.length&&a.every((x,i)=>same(x,b[i])):a&&b&&typeof a==="object"&&typeof b==="object"?Object.keys(a).length===Object.keys(b).length&&Object.keys(a).every(k=>same(a[k],b[k])):false}
if(process.argv.length!==3||!["--check","--stdout"].includes(process.argv[2]))throw Error("use --check or --stdout");
if(process.argv[2]==="--check"){if(!same(out,JSON.parse(readFileSync(resolve(here,"result.json"),"utf8"))))throw Error("CP54i regeneration mismatch");console.log("PASS CP54i: 10000 calibration, 40000 validation, 1000 nested refit simulations; conditional diagnostic only");}else console.log(JSON.stringify(out,null,2));
