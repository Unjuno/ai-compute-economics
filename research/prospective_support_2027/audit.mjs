// CP54g offline reproduction and verified-cache support diagnostic.
// All reports are descriptive; no forecast issuance, scoring or source collection.
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {execFileSync} from 'node:child_process';
import {dirname,resolve} from 'node:path';
import {fileURLToPath} from 'node:url';
import {normalize} from '../token_support_2027/normalize.mjs';
import {historical,btcLevel,baseline,evaluate,absentLink,tokenPair,selfTest} from './core.mjs';
const here=dirname(fileURLToPath(import.meta.url)),root=resolve(here,'../..');
const req=(b,m)=>{if(!b)throw Error(m)},hash=x=>createHash('sha256').update(x).digest('hex'),bytes=x=>Buffer.byteLength(x,'utf8'),json=x=>JSON.stringify(x,null,2)+'\n';
function gitBlob(b){return createHash('sha1').update(Buffer.from('blob '+b.length+'\0')).update(b).digest('hex')}
const d=JSON.parse(readFileSync(resolve(here,'design.json'),'utf8'));
const inputs=d.inputs.map(f=>{const b=readFileSync(resolve(root,f.path));req(gitBlob(b)===f.git_blob,'input pin '+f.path);return b.toString('utf8')});
const plan=JSON.parse(inputs[2]),forecastDesign=JSON.parse(inputs[9]);
req(forecastDesign.production_enabled===false,'production gate');
const args=process.argv.slice(2);
const sources=['aws_bedrock_us_east_1','coinmetrics_btc','litellm_catalog','gpu_market_h100_a100'];
const series=['token','h100','a100','btc'],sourceFor={token:sources[2],h100:sources[3],a100:sources[3],btc:sources[1]};
if(args.length===1&&args[0]==='--check'){
 const h=historical(inputs[0],inputs[1]),b=baseline(inputs[3],inputs[4],inputs[5],JSON.parse(inputs[6]),JSON.parse(inputs[7]),JSON.parse(inputs[8]),forecastDesign,plan,hash),tests=selfTest(plan);
 const result={schema_version:1,checkpoint:'54g',baseline:b,historical_replay:h.summary,synthetic_tests:tests,actual_forecasts:0,production_enabled:false};
 const k=Object.keys(h.rows[0]),csv=k.join(',')+'\n'+h.rows.map(r=>k.map(a=>String(r[a])).join(',')).join('\n')+'\n';
 req(readFileSync(resolve(here,'result.json'),'utf8')===json(result),'result replay differs');
 req(readFileSync(resolve(here,'historical_windows.csv'),'utf8')===csv,'historical CSV replay differs');
 const mf=JSON.parse(inputs[8]),expected=JSON.parse(inputs[7]);
 const ss=mf.inputs.map(r=>{const raw=readFileSync(resolve(root,'research/token_support_2027',r.filename));req(hash(raw)===r.derived_sha256,'CP54d derived hash');return JSON.parse(raw)});
 let pairs=0;for(const [i,j] of [[0,1],[1,2]]){const q=tokenPair(ss[i],ss[j]),e=expected.pairs.find(x=>x.pair===i+'-'+j);for(const k of ['basic','screened','strict']){const p=e[k],a=p.scenarios.find(x=>x.input_share===.75);req(q[k].n===p.n&&q[k].providers===p.providers&&Math.abs(q[k].log_pp-a.log_pp)<1e-9&&Math.abs(q[k].change_percent-a.change_percent)<1e-9,'token comparator mismatch');pairs++}}
 console.log('PASS CP54g: 80 rolling windows, 160 calendar replays; '+tests.checks.length+' support boundary tests; '+pairs+' real catalogue comparison checks; baseline receipt/BTC hashes verified');
}else if(args.length===3&&args[0]==='--stores'){
 // p.status and gpu.status perform complete private-cache verify before selection.
 const bridge=JSON.parse(execFileSync('python3',['-m','research.prospective_support_2027.cache_bridge',resolve(args[1]),resolve(args[2])],{cwd:root,encoding:'utf8',maxBuffer:16*1024*1024}));
 const by=new Map(bridge.slots.map(s=>[s.source+'|'+s.week_label,s]));
 const selected=new Map();
 const stamp=x=>{const t=Date.parse(x);req(Number.isFinite(t),'timestamp');return t};
 const pairSig=r=>JSON.stringify([r.source_config_sha256,r.collector_sha256,r.shared_collector_sha256??null]);
 const closeFor=s=>plan.capture_plan.find(w=>w.label===s.week_label).close;
 const get=s=>{
  const k=s.source+'|'+s.week_label;if(selected.has(k))return selected.get(k);
  req(s.state==='complete'&&/^[a-f0-9]{64}$/.test(s.receipt_sha256),'selected slot');
  const b=readFileSync(s.receipt_file),r=JSON.parse(b);req(hash(b)===s.receipt_sha256&&r.source===s.source&&r.week_label_utc===s.week_label&&r.finished_utc===s.finished_utc&&r.available_to_analysis_utc===r.finished_utc,'selected receipt changed');
  req(r.kind==='weekly'&&r.status==='captured'&&r.timeliness==='on_time'&&r.error_code===null,'selected status');
  const v={r,s,raw:null,normalized:null,btc:null,signature:pairSig(r),closed:stamp(r.started_utc)>=stamp(closeFor(s))};
  // Check exact raw body bytes again after Python verification, to bind analysis to receipt.
  v.raw=s.raw_blob_files.map((p,i)=>{const b=readFileSync(p),q=r.requests[i];req(q&&hash(b)===q.body_sha256&&b.length===q.bytes,'raw hash changed');return b});
  req(v.raw.length===r.requests.length,'request count');
  if(s.source===sources[2]){
   const m=r.metadata,q=r.requests[1];req(v.raw.length===2&&q,'catalogue request count');
   const raw=v.raw[1].toString('utf8');req(hash(raw)===q.body_sha256,'catalogue UTF8 round trip');
   v.normalized=normalize(raw,{label:s.week_label,commit:m.source_version,kind:'weekly_verified_receipt',expected_raw_sha256:q.body_sha256,expected_bytes:q.bytes,expected_keys:m.catalog_keys,expected_price_key_rows:m.token_price_key_rows},hash,bytes);
  }else if(s.source===sources[1]){
   req(v.raw.length===1,'BTC request count');v.btc=btcLevel(r,JSON.parse(v.raw[0]));req(v.btc.last_day_utc===s.week_label&&stamp(v.btc.observation_end_exclusive_utc)<=stamp(r.started_utc),'BTC closed week');
  }
  // Do not retain source bodies in memory after reading; derived objects only.
  v.raw=null;selected.set(k,v);return v;
 };
 // Recheck every selected receipt including AWS; no tariff output is claimed.
 for(const s of bridge.slots)if(s.state==='complete')get(s);
 const gpuPairCache=new Map(),links=[];
 const candidate=(k,a,b,sig,values)=>({series:k,from_week:a.week_label,to_week:b.week_label,status:'CANDIDATE',receipt_sha256:[a.receipt_sha256,b.receipt_sha256],available_utc:b.finished_utc,signature:sig,reasons:[],values});
 const withheld=(k,a,b,reasons,values=null)=>({series:k,from_week:a.week_label,to_week:b.week_label,status:'WITHHELD',receipt_sha256:[a.receipt_sha256,b.receipt_sha256],available_utc:null,signature:null,reasons,values});
 const gpuSig=(r,m)=>{
  const labels=r.metadata.metrics.count.source_series_labels.filter(l=>l.gpu_name===m&&l.rented==='yes').map(l=>JSON.stringify(Object.fromEntries(Object.entries(l).filter(([k])=>k!=='__name__').sort((a,b)=>a[0]<b[0]?-1:1)))).sort();
  return hash(JSON.stringify([pairSig(r),labels]));
 };
 for(let i=1;i<plan.capture_plan.length;i++)for(const k of series){
  const a=by.get(sourceFor[k]+'|'+plan.capture_plan[i-1].label),b=by.get(sourceFor[k]+'|'+plan.capture_plan[i].label);req(a&&b,'missing selected slot');
  if(a.state!=='complete'||b.state!=='complete'){links.push(absentLink(k,a.week_label,b.week_label,a,b));continue}
  const x=get(a),y=get(b);
  if(!x.closed||!y.closed){links.push(withheld(k,a,b,['CAPTURE_STARTED_BEFORE_FULL_WEEK_CLOSE']));continue}
  if(x.signature!==y.signature){links.push(withheld(k,a,b,['COLLECTOR_OR_CONFIG_CHANGED']));continue}
  req(stamp(b.finished_utc)>stamp(a.finished_utc),'adjacent finish order');
  if(k==='token'){
   const q=tokenPair(x.normalized,y.normalized);
   links.push(q.strict.n>0?candidate(k,a,b,hash(JSON.stringify([x.signature,'CP54d_strict_context_pair_75pct'])),q):withheld(k,a,b,['EMPTY_STRICT_CATALOGUE_SUPPORT'],q));
  }else if(k==='btc'){
   const log=(u,v)=>100*Math.log(v/u),round=x=>Number(x.toFixed(10)),v={hashrate_log_pp:round(log(x.btc.hashrate_eh_s,y.btc.hashrate_eh_s)),btc_usd_log_pp:round(log(x.btc.btc_usd,y.btc.btc_usd))};
   links.push(candidate(k,a,b,hash(x.signature),v));
  }else{
   const cacheKey=a.receipt_sha256+'|'+b.receipt_sha256;
   if(!gpuPairCache.has(cacheKey)){
    const q=JSON.parse(execFileSync(process.execPath,[resolve(root,'research/gpu_support_2027/support_audit.mjs'),'--pair',a.receipt_file,b.receipt_file],{cwd:root,encoding:'utf8',maxBuffer:2*1024*1024}));
    req(JSON.stringify(q.receipt_sha256)===JSON.stringify([a.receipt_sha256,b.receipt_sha256])&&q.production_enabled===false,'GPU pair provenance');gpuPairCache.set(cacheKey,q);
   }
   const m=k==='h100'?'H100 SXM':'A100 SXM4',g=gpuPairCache.get(cacheKey).groups.find(z=>z.model===m&&z.rented==='yes');req(g,'GPU group missing');
   if(g.status!=='DESCRIPTIVE_PROXY_PAIR_CANDIDATE'){links.push(withheld(k,a,b,g.reasons));continue}
   const sig=gpuSig(x.r,m);req(sig===gpuSig(y.r,m),'GPU signature mismatch');
   links.push(candidate(k,a,b,sig,{log_pp:g.log_change_percentage_points,ordinary_change_percent:g.ordinary_change_percent,from_price:g.from_price,to_price:g.to_price}));
  }
 }
 const slots=bridge.slots.map(({receipt_file,raw_blob_files,...s})=>s),out=evaluate(plan,slots,links,bridge.as_of_utc);
 // Output includes only derived facts and receipt hashes, not private file paths or raw source bytes.
 process.stdout.write(json({...out,slots,link_details:links,scope:'Verified private-cache support diagnostic only; strict token key sets can differ by link, GPU observed strata not constant quality, no forecast issued or scored.',raw_cache_verification:'existing CP46/49 status verified both stores; selected hashes rechecked'}));
}else throw Error('use --check or --stores CORE_STORE GPU_STORE');
