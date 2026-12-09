// CP54i independent output arithmetic and support checks, no simulation rerun.
import {readFileSync} from "node:fs";
import {dirname,resolve} from "node:path";
import {fileURLToPath} from "node:url";
const here=dirname(fileURLToPath(import.meta.url));
const r=JSON.parse(readFileSync(resolve(here,"result.json"),"utf8")),p=JSON.parse(readFileSync(resolve(here,"../forecast_power_2027/result.json"),"utf8"));
let nchecks=0;
function check(x,m){if(!x)throw Error(m);nchecks++}
function checkRates(x){if(x&&typeof x==="object"){if("count"in x&&"rate"in x&&"lo"in x){const z=1.95996398454,n=x.n,q=x.count/n,D=1+z*z/n,C=(q+z*z/(2*n))/D,H=z*Math.sqrt((q*(1-q)+z*z/(4*n))/n)/D;check(Math.abs(q-x.rate)<1e-9&&Math.abs(Math.max(0,C-H)-x.lo)<1e-9&&Math.abs(Math.min(1,C+H)-x.hi)<1e-9,"Wilson check")}else for(const v of Object.values(x))checkRates(v)}}
checkRates(r);
for(const v of [r.calibration,...r.validation]){const h=Object.entries(v.raw_support_histogram);check(h.reduce((s,[k,n])=>s+n,0)===v.attempts,"attempts");check(h.filter(([k])=>+k>=40).reduce((s,[k,n])=>s+n,0)===v.accepted,"accepted")}
for(const v of r.validation){for(let i=0;i<4;i++){const a=v.methods[0].shifts[i],b=v.methods[1].shifts[i];check(a.any_two.count>=b.any_two.count&&a.any_positive.count>=b.any_positive.count&&a.all_positive.count>=b.all_positive.count&&a.per_series.every((x,j)=>x.positive.count>=b.per_series[j].positive.count),"critical nesting");if(i)for(const m of v.methods)check(m.shifts[i].per_series.every((x,j)=>x.positive.count>=m.shifts[i-1].per_series[j].positive.count),"shift monotonicity")}}
for(const w of r.refit.windows)check(new Set(p.predictions.filter(x=>x.target>=w.first&&x.target<=w.last).map(x=>x.target)).size===w.supported,"historical window support");
if(nchecks!==362)throw Error("check count changed");
console.log("PASS CP54i independent output checks: "+nchecks);
