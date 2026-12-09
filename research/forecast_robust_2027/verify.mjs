// Independent CP54j output checks; Node 22+, standard library.
import {readFileSync} from "node:fs";
import {dirname,resolve} from "node:path";
import {fileURLToPath} from "node:url";
function verify(r,p,raw){
 let count=0;const ck=(b,m)=>{if(!b)throw Error(m);count++},close=(a,b,t=1e-8)=>Math.abs(a-b)<=t,mean=a=>a.reduce((s,x)=>s+x,0)/a.length;
 function rates(a){if(a&&typeof a==="object"){if("count"in a&&"rate"in a&&"lo"in a){const z=1.95996398454,n=a.n,q=a.count/n,D=1+z*z/n,C=(q+z*z/(2*n))/D,H=z*Math.sqrt((q*(1-q)+z*z/(4*n))/n)/D;ck(a.count>=0&&a.count<=n&&close(a.rate,q)&&close(a.lo,Math.max(0,C-H))&&close(a.hi,Math.min(1,C+H)),"Wilson")}else for(const v of Object.values(a))rates(v)}}rates(r);
 for(const x of [...r.calibration,...r.validation]){const e=Object.entries(x.histogram);ck(e.reduce((s,[k,n])=>s+n,0)===x.attempts,"support total");ck(e.filter(([k])=>+k>=40).reduce((s,[k,n])=>s+n,0)===x.accepted+x.degenerate,"support accepted")}
 ck(close(r.methods[2].critical,Math.max(...r.calibration.map(x=>x.critical)))&&close(r.methods[1].critical,r.calibration[0].critical),"pre-fixed thresholds");
 for(const v of r.validation){
  for(const m of v.methods){const g=m.shifts[0];for(const s of m.shifts){for(let j=0;j<9;j+=3)ck(s.shift_percent[j]+s.shift_percent[j+1]===s.shift_percent[j+2],"coherent shift");ck(s.null_count===s.shift_percent.filter(x=>x<=0).length,"null mask");if(s.any_null)ck(s.any_null.count<=g.any_null.count,"partial null monotonicity");if(s.alternative_count)ck(s.all_alternatives.count<=Math.min(...s.per_contrast.filter((x,i)=>s.shift_percent[i]>0).map(x=>x.count)),"joint rejection bound")}}
  for(let m=1;m<v.methods.length;m++)for(let j=0;j<6;j++)ck(v.methods[m].shifts[j].per_contrast.every((x,k)=>x.count<=v.methods[m-1].shifts[j].per_contrast[k].count),"critical monotonicity")
 }
 for(const g of r.gates){const v=r.validation.flatMap(x=>x.methods.find(m=>m.id===g.method).shifts.filter(y=>y.any_null).map(y=>y.any_null.hi));ck(g.pass===v.every(x=>x<=.06)&&g.failed.length===v.filter(x=>x>.06).length&&close(g.worst.upper,Math.max(...v)),"gate")}
 const keys=p.outcomes.map(o=>o.outcome),pairs=[[0,1],[1,2],[0,2]];for(let j=0;j<3;j++){const q=p.predictions.filter(x=>x.outcome===keys[j]);for(let k=0;k<3;k++){const [a,b]=pairs[k],e=q.map(x=>[Math.abs(x.actual),Math.abs(x.actual-x.baseline),Math.abs(x.actual-x.hash)]),u=mean(e.map(x=>x[a])),v=mean(e.map(x=>x[b])),h=r.historical[j*3+k];ck(close(h.baseline_mae,u)&&close(h.candidate_mae,v)&&close(h.relative_improvement,(u-v)/u),"historical MAE")}}
 const [h,...lines]=raw.trimEnd().split(/\r?\n/),head=h.split(","),rows=lines.map(x=>Object.fromEntries(x.split(",").map((v,i)=>[head[i],v]))),valid=(r,k)=>r&&r[k]!==""&&r[k]!=null&&Number.isFinite(+r[k]);
 const s=rows.flatMap((a,i)=>{const b=rows[i-2];if(i<2||!keys.every(k=>valid(a,k)&&valid(b,k))||!["btc_usd_log_pp","hashrate_eh_s_log_pp"].every(k=>valid(b,k))||!["h100_regime","a100_regime"].every(k=>a[k]&&a[k]===b[k]))return [];return [{date:a.week_ending,i,y:+a[keys[0]],lag:+b[keys[0]],hash:+b.hashrate_eh_s_log_pp}]});
 for(const a of r.hurdle.predictions){const x=s.find(z=>z.date===a.target),tr=s.filter(z=>z.i<=x.i-2),global=tr.filter(z=>z.y!==0),g=a.model==="unconditional_empirical"?tr:tr.filter(z=>(z.lag!==0)===(x.lag!==0)&&(a.model!=="lag2_hashsign_hurdle"||(z.hash>=0)===(x.hash>=0))),nz=g.filter(z=>z.y!==0);const prob=a.model==="unconditional_empirical"?global.length/tr.length:(nz.length+4*global.length/tr.length)/(g.length+4);ck(a.train_end===tr.at(-1).date&&a.train_n===tr.length&&a.group_n===g.length&&a.group_nonzero===nz.length&&a.global_nonzero===global.length&&close(prob,a.probability_nonzero),"hurdle group and cutoff");
 const cdf=(f)=>a.model==="unconditional_empirical"?global.filter(f).length/global.length:(nz.filter(f).length+4*global.filter(f).length/global.length)/(nz.length+4);
 const mass=(cmp)=>prob*cdf(z=>cmp(z.y))+(1-prob)*+cmp(0),point=a.median_point,mag=a.conditional_magnitude,eps=1e-9;
 ck(mass(y=>y<point-eps)<=.5+eps&&mass(y=>y<=point+eps)>=.5-eps,"mixture median");ck(cdf(z=>Math.abs(z.y)<mag-eps)<=.5+eps&&cdf(z=>Math.abs(z.y)<=mag+eps)>=.5-eps,"magnitude median");
 }
 for(const m of r.hurdle.models){const a=r.hurdle.predictions.filter(x=>x.model===m.model);ck(close(m.brier,mean(a.map(x=>(x.probability_nonzero-+(x.actual!==0))**2)))&&close(m.median_mae,mean(a.map(x=>Math.abs(x.actual-x.median_point))))&&m.bins.reduce((s,x)=>s+x.n,0)===a.length,"hurdle metrics")}
 ck(r.production_enabled===false&&r.production_forecasts===0,"production disabled");
 return count
}
const here=dirname(fileURLToPath(import.meta.url));
const r=JSON.parse(readFileSync(resolve(here,"result.json"),"utf8")),p=JSON.parse(readFileSync(resolve(here,"../forecast_power_2027/result.json"),"utf8")),raw=readFileSync(resolve(here,"../../data/collection_36/weekly_changes.csv"),"utf8");
const n=verify(r,p,raw);if(n!==2978)throw Error("check count");console.log("PASS CP54j independent checks: "+n);
