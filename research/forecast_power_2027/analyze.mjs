// CP54h offline supplemental diagnostic; Node.js 22+, CPU binary64, stdlib only.
import {readFileSync} from "node:fs";
import {createHash} from "node:crypto";
import {dirname,resolve} from "node:path";
import {fileURLToPath} from "node:url";
function analyze(raw,d){
 const req=(b,m)=>{if(!b)throw Error(m)},sum=a=>a.reduce((s,x)=>s+x,0),mean=a=>sum(a)/a.length,dot=(a,b)=>sum(a.map((x,i)=>x*b[i])),week=604800000,iso=t=>new Date(t).toISOString().slice(0,10),date=s=>Date.parse(s+"T00:00:00Z");
 const lines=raw.trimEnd().split(/\r?\n/),keys=lines.shift().split(",");
 req(lines.length===130&&new Set(keys).size===keys.length,"CP36 shape");
 const rows=lines.map((l,i)=>{const v=l.split(",");req(!l.includes('"')&&v.length===keys.length,"CSV arity "+i);const r=Object.fromEntries(keys.map((k,j)=>[k,v[j]]));r.t=date(r.week_ending);req(r.t===date("2024-06-09")+i*week&&iso(r.t)===r.week_ending,"weekly grid");return r});
 const val=(r,k)=>r&&r[k]!==""&&r[k]!=null&&Number.isFinite(Number(r[k]))?Number(r[k]):null;
 const all=d.outcomes,btc=["btc_usd_log_pp","hashrate_eh_s_log_pp"],reg=["h100_regime","a100_regime"];
 const sample=[];
 for(let i=2;i<rows.length;i++){
  const r=rows[i],b=rows[i-2];
  if(!all.every(k=>val(r,k)!==null&&val(b,k)!==null)||!btc.every(k=>val(b,k)!==null)||!reg.every(k=>r[k]&&r[k]===b[k]))continue;
  req(r.h100_regime===r.a100_regime,"GPU regime consistency");
  sample.push({t:r.t,date:r.week_ending,regime:r.h100_regime,y:all.map(k=>val(r,k)),lag:all.map(k=>val(b,k)),price:val(b,btc[0]),hash:val(b,btc[1])});
 }
 function qr(X,y){
  const p=X[0].length,Q=[],R=Array.from({length:p},()=>Array(p).fill(0));
  for(let j=0;j<p;j++){let v=X.map(r=>r[j]);for(let pass=0;pass<2;pass++)for(let i=0;i<j;i++){const z=dot(Q[i],v);R[i][j]+=z;v=v.map((x,k)=>x-z*Q[i][k])}const n=Math.sqrt(dot(v,v));req(n>1e-9,"rank deficient");R[j][j]=n;Q.push(v.map(x=>x/n))}
  const b=Q.map(q=>dot(q,y));for(let i=p-1;i>=0;i--)b[i]=(b[i]-sum(b.slice(i+1).map((x,j)=>x*R[i][i+1+j])))/R[i][i];return b
 }
 function normal(X,y){
  const p=X[0].length,A=Array.from({length:p},(_,i)=>Array.from({length:p+1},(_,j)=>sum(X.map((r,k)=>r[i]*(j===p?y[k]:r[j])))));
  for(let i=0;i<p;i++){let m=i;for(let j=i+1;j<p;j++)if(Math.abs(A[j][i])>Math.abs(A[m][i]))m=j;[A[i],A[m]]=[A[m],A[i]];const a=A[i][i];req(Math.abs(a)>1e-12,"singular");A[i]=A[i].map(x=>x/a);for(let j=0;j<p;j++)if(i!==j){const b=A[j][i];A[j]=A[j].map((x,k)=>x-b*A[i][k])}}return A.map(r=>r[p])
 }
 const pred=[],checks={fit_comparisons:0,dense_hac_comparisons:0};
 const x=(r,j,h)=>[1,r.lag[j],r.price,...(h?[r.hash]:[])];
 for(const r of sample){
  const tr=sample.filter(z=>z.t<=r.t-2*week);if(tr.length<52)continue;
  req(tr.every(z=>z.t<=r.t-2*week),"training time leak");
  for(let j=0;j<all.length;j++){
   const p=[0];for(const h of [false,true]){const X=tr.map(z=>x(z,j,h)),y=tr.map(z=>z.y[j]),a=dot(x(r,j,h),qr(X,y)),b=dot(x(r,j,h),normal(X,y));req(Math.abs(a-b)<1e-8,"independent fit");checks.fit_comparisons++;p.push(a)}
   pred.push({outcome:all[j],target:r.date,feature_week:iso(r.t-2*week),train_end:tr.at(-1).date,train_n:tr.length,regime:r.regime,actual:r.y[j],zero:p[0],baseline:p[1],hash:p[2]})
  }
 }
 req(pred.length>0&&pred.length%3===0,"test support");
 const quant=(a,p)=>{const s=a.slice().sort((x,y)=>x-y),i=(s.length-1)*p,j=Math.floor(i);return s[j]+(i-j)*(s[Math.min(j+1,s.length-1)]-s[j])};
 const sd=a=>{const m=mean(a);return Math.sqrt(sum(a.map(x=>(x-m)**2))/(a.length-1))};
 const loss=r=>Math.abs(r.actual-r.baseline)-Math.abs(r.actual-r.hash);
 const metric=(g,k)=>{const e=g.map(r=>r.actual-r[k]);return {mae:mean(e.map(Math.abs)),rmse:Math.sqrt(mean(e.map(x=>x*x))),mean_error:mean(e),q05:quant(e,.05),median:quant(e,.5),q95:quant(e,.95)}};
 function hac(g,bw){
  const n=g.length,dd=g.map(loss),m=mean(dd),z=dd.map(x=>x-m),t=g.map(r=>date(r.target));let meat=dot(z,z);
  for(let i=0;i<n;i++)for(let j=0;j<i;j++){const k=(t[i]-t[j])/week;req(Number.isInteger(k)&&k>0,"HAC calendar order");if(k<=bw)meat+=2*(1-k/(bw+1))*z[i]*z[j]}
  const dense=sum(z.map((a,i)=>sum(z.map((b,j)=>a*b*Math.max(0,1-Math.abs(t[i]-t[j])/week/(bw+1))))));
  req(Math.abs(meat-dense)<1e-8*Math.max(1,Math.abs(meat))&&meat>=-1e-10,"HAC independent form");checks.dense_hac_comparisons++;
  return Math.max(0,meat)/(n-1);
 }
 // Abramowitz-Stegun normal-tail approximation; maximum absolute error ~7.5e-8.
 function cdf(z){const a=Math.abs(z),t=1/(1+.2316419*a),q=Math.exp(-a*a/2)/Math.sqrt(2*Math.PI)*t*(.319381530+t*(-.356563782+t*(1.781477937+t*(-1.821255978+t*1.330274429))));return z>=0?1-q:q}
 function inv(p){let lo=-12,hi=12;for(let i=0;i<80;i++){const m=(lo+hi)/2;if(cdf(m)<p)lo=m;else hi=m}return (lo+hi)/2}
 function power(z,a){const c=inv(1-a/2);return cdf(-c-z)+1-cdf(c-z)}
 function need(a){let lo=0,hi=10;for(let i=0;i<80;i++){const m=(lo+hi)/2;if(power(m,a)<.8)lo=m;else hi=m}return (lo+hi)/2}
 const test=(a,b)=>Math.abs(a-b)<2e-6;
 req(test(inv(.975),1.95996398454)&&test(power(0,.05),.05)&&test(power(need(.05),.05),.8),"normal power inversion");
 req(Math.abs(qr([[1,0],[1,1],[1,2]],[2,5,8])[1]-3)<1e-10&&Math.abs(normal([[1,0],[1,1],[1,2]],[2,5,8])[0]-2)<1e-10,"linear fit self-test");
 const outcomes=all.map(k=>{
  const g=pred.filter(r=>r.outcome===k),dd=g.map(loss),n=g.length,m=mean(dd),base=metric(g,"baseline"),hash=metric(g,"hash"),zero=metric(g,"zero");
  req(n===pred.length/3&&base.mae>0&&Math.abs(m-(base.mae-hash.mae))<1e-10,"paired loss identity");
  const bandwidths=[0,4,8].map(bw=>{
   const lrv=hac(g,bw),s=Math.sqrt(lrv);req(s>0,"zero long-run variance");if(bw===0)req(Math.abs(s-sd(dd))<1e-10,"iid SD identity");
   const scenarios=[.05,.05/3].flatMap(a=>[37,40,46,47].map(N=>{
    const mde=100*need(a)*s/Math.sqrt(N)/base.mae;
    return {alpha:a,n:N,mde_relative_pct:mde,power_5pct:power(.05*base.mae*Math.sqrt(N)/s,a),power_10pct:power(.10*base.mae*Math.sqrt(N)/s,a),power_20pct:power(.20*base.mae*Math.sqrt(N)/s,a),n_for_5pct:Math.ceil((need(a)*s/(.05*base.mae))**2)}
   }));
   req(scenarios[0].mde_relative_pct>scenarios[1].mde_relative_pct&&scenarios[5].mde_relative_pct>scenarios[1].mde_relative_pct,"MDE monotonicity");
   return {bandwidth_calendar_weeks:bw,long_run_variance:lrv,long_run_sd:s,scenarios}
  });
  return {outcome:k,n,first:g[0].target,last:g.at(-1).target,zero,baseline:base,hash,actual_zero_count:g.filter(r=>r.actual===0).length,mean_loss_difference:m,relative_mae_reduction_pct:100*m/base.mae,loss_difference:{sd:sd(dd),median:quant(dd,.5),q05:quant(dd,.05),q95:quant(dd,.95),min:Math.min(...dd),max:Math.max(...dd),positive:dd.filter(x=>x>0).length,negative:dd.filter(x=>x<0).length,ties:dd.filter(x=>x===0).length,max_abs_share:Math.max(...dd.map(Math.abs))/sum(dd.map(Math.abs))},by_regime:[...new Set(g.map(r=>r.regime))].map(regime=>{const z=g.filter(r=>r.regime===regime);return {regime,n:z.length,baseline:metric(z,"baseline"),hash:metric(z,"hash"),mean_loss_difference:mean(z.map(loss)),sd_loss_difference:sd(z.map(loss))}}),bandwidths}
 });
 return {checkpoint:"54h",scope:"FROZEN_RETROSPECTIVE_POWER_SENSITIVITY_ONLY",eligible_weeks:sample.length,test_weeks:pred.length/3,first_test:pred[0].target,last_test:pred.at(-1).target,first_train_n:pred[0].train_n,production_forecasts:0,production_enabled:false,checks,outcomes,predictions:pred}
}
const here=dirname(fileURLToPath(import.meta.url)),root=resolve(here,"../..");
const d=JSON.parse(readFileSync(resolve(here,"design.json"),"utf8"));
const raw=readFileSync(resolve(root,d.input.path));
if(createHash("sha256").update(raw).digest("hex")!==d.input.sha256)throw Error("CP36 SHA-256 mismatch");
const result=analyze(raw.toString("utf8"),d);
const round=x=>typeof x==="number"?Number(x.toFixed(10)):Array.isArray(x)?x.map(round):x&&typeof x==="object"?Object.fromEntries(Object.entries(x).map(([k,v])=>[k,round(v)])):x;
const out=round(result);
function same(a,b){return typeof a==="number"&&typeof b==="number"?Math.abs(a-b)<=1e-8*Math.max(1,Math.abs(a),Math.abs(b)):a===b?true:Array.isArray(a)&&Array.isArray(b)?a.length===b.length&&a.every((x,i)=>same(x,b[i])):a&&b&&typeof a==="object"&&typeof b==="object"?Object.keys(a).length===Object.keys(b).length&&Object.keys(a).every(k=>same(a[k],b[k])):false}
if(process.argv.length!==3||!["--check","--stdout"].includes(process.argv[2]))throw Error("use --check or --stdout");
if(process.argv[2]==="--check"){if(!same(out,JSON.parse(readFileSync(resolve(here,"result.json"),"utf8"))))throw Error("CP54h result regeneration mismatch");console.log("PASS CP54h: "+out.test_weeks+" retrospective weeks, "+out.checks.fit_comparisons+" independent fits, "+out.checks.dense_hac_comparisons+" independent HAC checks; no production forecasts");}else console.log(JSON.stringify(out,null,2));
