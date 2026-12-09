// CP37: deterministic retrospective rolling-origin forecast comparison.
// Node.js 22+, built-in modules only. Run from the repository root.
// All fits use strictly earlier observations; independent numerical checks are included.
import fs from "node:fs";
import path from "node:path";
import crypto from "node:crypto";
function analyze(raw,d){
 const chk=(x,msg)=>{if(!x)throw Error(msg)};
 const sum=x=>x.reduce((a,b)=>a+b,0), mean=x=>sum(x)/x.length, dot=(a,b)=>sum(a.map((v,i)=>v*b[i])), day=s=>Date.parse(s+"T00:00:00Z")/86400000, iso=t=>new Date(t*86400000).toISOString().slice(0,10);
 const rnd=x=>x===null?null:Math.round(x*1e8)/1e8;
 const lines=raw.trimEnd().split(/\r?\n/),header=lines.shift().split(",");chk(lines.length===130,"CP36 row count");const rows=lines.map(s=>{const a=s.split(",");chk(a.length===header.length&&!s.includes('"'),"unexpected CSV quoting or width");const r=Object.fromEntries(header.map((h,i)=>[h,a[i]]));r.day=day(r.week_ending);chk(Number.isInteger(r.day)&&new Date(r.day*86400000).getUTCDay()===0,"invalid Sunday");return r;});
 for(let i=1;i<rows.length;i++)chk(rows[i].day-rows[i-1].day===7,"calendar gap in CP36 grid");
 const by=new Map(rows.map(r=>[r.day,r])), outcomes=d.outcomes;
 const val=(r,k)=>r&&r[k]!==undefined&&r[k]!==""&&Number.isFinite(Number(r[k]))?Number(r[k]):null;
 const good=(r,k)=>val(r,k)!==null;
 const sample=[];for(const r of rows){const p=by.get(r.day-7),b=by.get(r.day-14);if(!p||!b||!outcomes.every(k=>good(r,k)&&good(p,k))||!d.btc_features.every(k=>good(b,k))||!r.h100_regime||!r.a100_regime||r.h100_regime!==p.h100_regime||r.a100_regime!==p.a100_regime)continue;chk(r.h100_regime===r.a100_regime,"different GPU source regimes");sample.push({day:r.day,date:r.week_ending,regime:r.h100_regime,y:outcomes.map(k=>val(r,k)),lag:outcomes.map(k=>val(p,k)),price:val(b,d.btc_features[0]),hash:val(b,d.btc_features[1])});}
 chk(sample.length>d.train_min,"insufficient support");
 // Modified Gram-Schmidt with reorthogonalization; independent normal-equation elimination below.
 function qr(X,y){const p=X[0].length,Q=[],R=Array.from({length:p},()=>Array(p).fill(0));for(let j=0;j<p;j++){let v=X.map(r=>r[j]);for(let pass=0;pass<2;pass++)for(let i=0;i<j;i++){const z=dot(Q[i],v);R[i][j]+=z;v=v.map((x,k)=>x-z*Q[i][k]);}const n=Math.sqrt(dot(v,v));chk(n>1e-9,"rank-deficient design");R[j][j]=n;Q.push(v.map(x=>x/n));}const b=Q.map(q=>dot(q,y));for(let i=p-1;i>=0;i--)b[i]=(b[i]-sum(b.slice(i+1).map((x,k)=>x*R[i][i+1+k])))/R[i][i];return b;}
 function normal(X,y){const p=X[0].length,A=Array.from({length:p},(_,i)=>Array.from({length:p+1},(_,j)=>sum(X.map((r,k)=>r[i]*(j===p?y[k]:r[j])))));for(let i=0;i<p;i++){let m=i;for(let j=i+1;j<p;j++)if(Math.abs(A[j][i])>Math.abs(A[m][i]))m=j;[A[i],A[m]]=[A[m],A[i]];const z=A[i][i];chk(Math.abs(z)>1e-12,"singular normal equations");A[i]=A[i].map(x=>x/z);for(let j=0;j<p;j++)if(j!==i){const z=A[j][i];A[j]=A[j].map((x,k)=>x-z*A[i][k]);}}return A.map(r=>r[p]);}
 const features=(r,j,m)=>[1,...(m>=2?[r.lag[j]]:[]),...(m>=3?[r.price]:[]),...(m>=4?[r.hash]:[])];
 const Xtest=[[1,0],[1,1],[1,2],[1,3]],yt=[2,5,8,11];chk(Math.abs(qr(Xtest,yt)[1]-3)<1e-10&&Math.abs(normal(Xtest,yt)[0]-2)<1e-10,"linear fit unit test");
 const preds=[];let maxDiff=0, fits=0;const modes=["expanding","rolling52"];
 for(const mode of modes)for(let i=d.train_min;i<sample.length;i++){const r=sample[i],tr=sample.slice(mode==="expanding"?0:i-d.train_min,i);chk(tr.length>=d.train_min&&tr.every(z=>z.day<r.day),"future training row");for(let j=0;j<outcomes.length;j++){const y=tr.map(z=>z.y[j]);const p=[0];for(let m=1;m<d.models.length;m++){const X=tr.map(z=>features(z,j,m)),x=features(r,j,m);const a=dot(x,qr(X,y)),b=dot(x,normal(X,y));const diff=Math.abs(a-b);maxDiff=Math.max(maxDiff,diff);chk(diff<1e-8,"independent OLS discrepancy");p.push(a);fits++;}chk(Math.abs(p[1]-mean(y))<1e-9,"mean model mismatch");preds.push({mode,outcome:outcomes[j],target:r.date,origin:iso(r.day-7),btc_feature_week:iso(r.day-14),train_start:tr[0].date,train_end:tr.at(-1).date,train_n:tr.length,regime:r.regime,actual:r.y[j],own_lag:r.lag[j],btc_price_lag2:r.price,hash_lag2:r.hash,p});}}
 const metric=(g,m)=>{const e=g.map(r=>r.actual-r.p[m]);return {mae:mean(e.map(Math.abs)),rmse:Math.sqrt(mean(e.map(x=>x*x)))};};
 // Standard normal two-sided tail approximation (max absolute error about 1.5e-7).
 const pnorm=z=>{const x=Math.abs(z),t=1/(1+0.2316419*x);return Math.min(1,2*Math.exp(-x*x/2)/Math.sqrt(2*Math.PI)*t*(0.319381530+t*(-0.356563782+t*(1.781477937+t*(-1.821255978+t*1.330274429)))));};
 let maxHacDiff=0;
 function hac(g){const n=g.length,v=g.map(r=>Math.abs(r.actual-r.p[3])-Math.abs(r.actual-r.p[4])),mu=mean(v),z=v.map(x=>x-mu),t=g.map(r=>day(r.target));let meat=dot(z,z);for(let i=0;i<n;i++)for(let j=0;j<i;j++){const k=(t[i]-t[j])/7;chk(k>0&&Number.isInteger(k),"invalid HAC distance");if(k<=4)meat+=2*(1-k/5)*z[i]*z[j];}const dense=sum(z.map((a,i)=>sum(z.map((b,j)=>a*b*Math.max(0,1-Math.abs(t[i]-t[j])/35)))));maxHacDiff=Math.max(maxHacDiff,Math.abs(meat-dense));chk(Math.abs(meat-dense)<1e-7&&meat>=-1e-9,"HAC dense check");const se=Math.sqrt(Math.max(0,meat)/(n*(n-1)));return {mean_loss_improvement:mu,hac_se:se,ci95_lower:mu-1.95996398454*se,ci95_upper:mu+1.95996398454*se,p:se?pnorm(mu/se):null};}
 const metrics=[];const comparisons=[];
 for(const mode of modes)for(const outcome of outcomes){const g=preds.filter(r=>r.mode===mode&&r.outcome===outcome);const groups=[["all",g],...[...new Set(g.map(r=>r.regime))].map(regime=>[regime,g.filter(r=>r.regime===regime)])];for(const [regime,h] of groups){for(let m=0;m<d.models.length;m++)metrics.push({mode,outcome,regime,n:h.length,model:d.models[m],...metric(h,m)});const b=metric(h,3),a=metric(h,4);comparisons.push({mode,outcome,regime,n:h.length,baseline_mae:b.mae,hash_mae:a.mae,relative_mae_reduction_pct:100*(1-a.mae/b.mae),baseline_rmse:b.rmse,hash_rmse:a.rmse,relative_rmse_reduction_pct:100*(1-a.rmse/b.rmse),...(regime==="all"?hac(h):{})});}}
 const primary=comparisons.filter(x=>x.mode==="expanding"&&x.regime==="all");
 const order=primary.slice().sort((a,b)=>a.p-b.p);let hp=0;order.forEach((r,i)=>{hp=Math.max(hp,Math.min(1,(order.length-i)*r.p));r.holm_p=hp;});
 for(const r of primary){const roll=comparisons.find(x=>x.mode==="rolling52"&&x.regime==="all"&&x.outcome===r.outcome);r.rolling_mae_reduction_pct=roll.relative_mae_reduction_pct;r.signal=r.relative_mae_reduction_pct>=5&&r.ci95_lower>0&&r.holm_p<0.05&&r.hash_rmse<=r.baseline_rmse&&roll.relative_mae_reduction_pct>0?"EXPLORATORY_SIGNAL":"NO_ROBUST_IMPROVEMENT";}
 const roundObj=r=>Object.fromEntries(Object.entries(r).map(([k,v])=>[k,typeof v==="number"?rnd(v):v]));
 const flat=preds.map(({p,...r})=>roundObj({...r,...Object.fromEntries(d.models.map((m,i)=>["pred_"+m,p[i]]))}));
 const csv=(a)=>[Object.keys(a[0]).join(","),...a.map(r=>Object.values(r).join(","))].join("\n")+"\n";
 const summary={checkpoint:37,input_sha256:d.input.sha256,eligible_weeks:sample.length,eligible_first:sample[0].date,eligible_last:sample.at(-1).date,initial_training_weeks:d.train_min,initial_train_end:sample[d.train_min-1].date,test_weeks:sample.length-d.train_min,test_first:sample[d.train_min].date,test_last:sample.at(-1).date,test_era_counts:Object.fromEntries([...new Set(sample.slice(d.train_min).map(r=>r.regime))].map(x=>[x,sample.slice(d.train_min).filter(r=>r.regime===x).length])),prediction_rows:preds.length,fit_checks:fits,independent_checks:{method:"reorthogonalized QR vs pivoted normal equations; dense vs triangular calendar HAC; synthetic exact linear fit; historical-only training dates and mean model",max_absolute_prediction_discrepancy:maxDiff.toExponential(4),max_absolute_hac_meat_discrepancy:maxHacDiff.toExponential(4)},primary:primary.map(roundObj),comparisons:comparisons.map(roundObj),metrics:metrics.map(roundObj),limits:"Pseudo-out-of-sample on a frozen revised source vintage, retrospectively selected complete weeks. No genuine historical information set, causal effect, investment forecast, or guaranteed live skill. Price outcomes are proxy list/offer changes. Training combines valid within-regime changes; era summaries are descriptive. Normal HAC intervals exclude measurement error, and 52 rows is an operational guard."};
 return {"predictions.csv":csv(flat),"summary.json":JSON.stringify(summary,null,2)+"\n",summary};
}
const here=path.dirname(new URL(import.meta.url).pathname);
const root=path.resolve(here,"../..");
const d=JSON.parse(fs.readFileSync(path.join(here,"design.json"),"utf8"));
const bytes=fs.readFileSync(path.join(root,d.input.path));
if(crypto.createHash("sha256").update(bytes).digest("hex")!==d.input.sha256)throw Error("CP36 input SHA-256 mismatch");
const out=analyze(bytes.toString("utf8"),d);
for(const name of ["predictions.csv","summary.json"]){
 const target=path.join(here,name);
 if(process.argv.includes("--check")){
  const previous=fs.readFileSync(target,"utf8");
  // Verify all numbers with absolute tolerance 1e-7 across V8 versions;
  // exact row/date/label equality; JSON structural equality.
  const same=(a,b)=>typeof a==="number"&&typeof b==="number"?Math.abs(a-b)<=1e-7:
    a===b?true:Array.isArray(a)&&Array.isArray(b)?a.length===b.length&&a.every((x,i)=>same(x,b[i])):
    a&&b&&typeof a==="object"&&typeof b==="object"?Object.keys(a).length===Object.keys(b).length&&Object.keys(a).every(k=>same(a[k],b[k])):false;
  if(name.endsWith(".json")){
   const a=JSON.parse(previous),b=JSON.parse(out[name]);
   // Differences in independent floating-point residual magnitudes are not substantive;
   // each run enforces the same strict internal verification bounds.
   for(const o of [a,b])delete o.independent_checks;
   if(!same(a,b))throw Error("summary regeneration mismatch");
  } else {
   const parse=t=>t.trimEnd().split(/\r?\n/).map(r=>r.split(",").map(v=>v!==""&&Number.isFinite(Number(v))?Number(v):v));
   if(!same(parse(previous),parse(out[name])))throw Error("prediction regeneration mismatch");
  }
 }else fs.writeFileSync(target,out[name],"utf8");
}
console.log(JSON.stringify({status:"PASS",test_weeks:out.summary.test_weeks,fit_checks:out.summary.fit_checks,primary:out.summary.primary},null,2));
