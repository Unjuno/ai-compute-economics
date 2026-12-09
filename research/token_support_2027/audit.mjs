// CP54d. Offline derived replay and optional exact raw normalization.
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {dirname,resolve} from 'node:path';
import {fileURLToPath} from 'node:url';
import {normalize} from './normalize.mjs';
function compare(snapshots,d){
 const req=(x,m)=>{if(!x)throw Error(m)},round=x=>x==null?null:Number(x.toFixed(10)),key=r=>JSON.stringify(r.slice(0,3)),provider=r=>r[1],avg=x=>x.reduce((s,v)=>s+v,0)/x.length;
 const eligible=r=>r[5].length===0,strictEnd=r=>eligible(r)&&r[6]&&!r[7]&&r[8],metadataSame=(a,b)=>a[9]===b[9],direction=(a,b)=>{const i=Math.sign(b[3]-a[3]),o=Math.sign(b[4]-a[4]);return i===0&&o===0?"unchanged":i<=0&&o<=0?"cut":i>=0&&o>=0?"rise":"mixed"};
 const pct=x=>100*Math.expm1(x),shares=[0,.5,.75,1];
 const maps=snapshots.map((s,i)=>{
  req(s.commit===d.snapshots[i].commit&&s.label===d.snapshots[i].label&&s.records.length===s.stats.basic&&/^[a-f0-9]{64}$/.test(s.raw_sha256),"snapshot identity");
  const m=new Map();for(const r of s.records){req(r.length===10&&typeof r[0]==="string"&&typeof r[1]==="string"&&["chat","completion"].includes(r[2])&&Number.isFinite(r[3])&&r[3]>0&&Number.isFinite(r[4])&&r[4]>0&&Array.isArray(r[5])&&[6,7,8].every(i=>typeof r[i]==="boolean")&&/^[0-9a-f]{64}$/.test(r[9])&&!m.has(key(r)),"derived record shape or duplicate");m.set(key(r),r)}
  req(s.records.filter(eligible).length===s.stats.screened&&s.records.filter(strictEnd).length===s.stats.strict_endpoint_candidate,"endpoint counts");
  return m;
 });
 let indexChecks=0;
 function index(pairs){
  const groups=new Map();for(const [a,b] of pairs){if(!groups.has(provider(a)))groups.set(provider(a),[]);groups.get(provider(a)).push([a,b])}
  const out={n:pairs.length,providers:groups.size,unchanged:0,cut:0,rise:0,mixed:0,scenarios:[]};
  for(const [a,b] of pairs)out[direction(a,b)]++;
  req(out.unchanged+out.cut+out.rise+out.mixed===out.n,"direction partition");
  for(const share of shares){
   const logs=[],byProvider=[];
   for(const [p,rr] of [...groups].sort((a,b)=>a[0]<b[0]?-1:a[0]>b[0]?1:0)){
    const cost=r=>share*r[3]+(1-share)*r[4];
    const a=avg(rr.map(([u,v])=>Math.log(cost(v))-Math.log(cost(u)))),b=avg(rr.map(([u,v])=>Math.log(cost(v)/cost(u))));
    req(Math.abs(a-b)<1e-12,"independent log calculation");logs.push(a);byProvider.push({provider:p,n:rr.length,changed:rr.filter(([u,v])=>direction(u,v)!=="unchanged").length,log_pp:round(a*100)});
   }
   const m=logs.length?avg(logs):null,independent=logs.length?Math.exp(logs.reduce((s,v)=>s+v,0)/logs.length):null;
   if(m!==null){req(Math.abs(pct(m)-100*(independent-1))<1e-10,"geometric ratio cross-check");indexChecks++}
   out.scenarios.push({input_share:share,change_percent:m===null?null:round(pct(m)),log_pp:m===null?null:round(m*100),provider_detail:share===.75?byProvider:undefined})
  }return out;
 }
 const summaries=[],changes=[];
 for(const [i,j] of d.pairs){
  const A=maps[i],B=maps[j],basic=[...A].filter(([k])=>B.has(k)).map(([k,a])=>[a,B.get(k)]),screened=basic.filter(([a,b])=>eligible(a)&&eligible(b)),strict=screened.filter(([a,b])=>strictEnd(a)&&strictEnd(b)&&metadataSame(a,b));
  const onlyA=[...A].filter(([k])=>!B.has(k)).map(([,r])=>r),onlyB=[...B].filter(([k])=>!A.has(k)).map(([,r])=>r),laterByRawKey=new Map(snapshots[j].records.map(r=>[r[0],r])),relabel=onlyA.filter(r=>laterByRawKey.has(r[0])).length,changeBasic=basic.filter(([a,b])=>direction(a,b)!=="unchanged");
  const excluded={scope:0,unknown_text:0,alias:0,no_https_source:0,metadata_changed:0};
  for(const [a,b] of basic){
   if(!eligible(a)||!eligible(b))excluded.scope++;if(!a[6]||!b[6])excluded.unknown_text++;if(a[7]||b[7])excluded.alias++;if(!a[8]||!b[8])excluded.no_https_source++;if(!metadataSame(a,b))excluded.metadata_changed++;
   if(direction(a,b)!=="unchanged"){
    const cost=r=>.75*r[3]+.25*r[4];
    changes.push({pair:`${i}-${j}`,model_key:a[0],provider:a[1],mode:a[2],prior_input_usd_mtok:round(a[3]*1e6),prior_output_usd_mtok:round(a[4]*1e6),current_input_usd_mtok:round(b[3]*1e6),current_output_usd_mtok:round(b[4]*1e6),direction:direction(a,b),scope_before:a[5],scope_after:b[5],explicit_text_both_before:a[6],explicit_text_both_after:b[6],alias_before:a[7],alias_after:b[7],source_https_both:a[8]&&b[8],metadata_same:metadataSame(a,b),screened:eligible(a)&&eligible(b),strict:strictEnd(a)&&strictEnd(b)&&metadataSame(a,b),weighted_cost_change_percent:round(pct(Math.log(cost(b)/cost(a))))});
   }
  }
  req(A.size===basic.length+onlyA.length&&B.size===basic.length+onlyB.length&&strict.length<=screened.length&&screened.length<=basic.length,"pair support partition");
  summaries.push({pair:`${i}-${j}`,from:snapshots[i].label,to:snapshots[j].label,kind:j===2?"reconstructed_to_ad_hoc_not_weekly":"reconstructed_sunday_cutoff_link",basic_exits:onlyA.length,basic_entries:onlyB.length,same_raw_key_provider_or_mode_changed:relabel,matched_metadata_changed:basic.filter(([a,b])=>!metadataSame(a,b)).length,price_changes_with_metadata_change:changeBasic.filter(([a,b])=>!metadataSame(a,b)).length,strict_loss_reasons_overlapping:excluded,basic:index(basic),screened:index(screened),strict:index(strict)});
 }
 return {summary:{schema_version:1,scope:"CATALOG_FIELD_COMPARISON_ONLY",snapshots:snapshots.map(({records,fields,...r})=>r),pairs:summaries,changed_pair_rows:changes.length,checks:{independent_log_geometric_scenarios:indexChecks,direction_partition:true,matched_support_partition:true,endpoint_counts:true},production_predictions:0,scheduled_observation_successes_added:0,verified_effective_tariff_changes:0,verified_fixed_revision_pairs:0},changes};
}
function selfTest(normalize,compare,hash,bytes){
 const ok=(x,m)=>{if(!x)throw Error("TEST "+m)};let n=0;const t=(x,m)=>{ok(x,m);n++};
 const sample=(input,output,extra={})=>({mode:"chat",litellm_provider:"p",input_cost_per_token:input,output_cost_per_token:output,supported_modalities:["text"],supported_output_modalities:["text"],source:"https://example.test",...extra});
 const spec={label:"a",commit:"a",kind:"synthetic"};
 const raw=JSON.stringify({a:sample(1,2),b:sample(1,2,{alias_of:"a"}),c:sample(1,2,{input_cost_per_character:0}),d:sample(0,2),e:sample(1,2,{supported_output_modalities:["audio"]}),f:sample(1,2,{supported_modalities:null}),g:sample("1",2),h:sample(1,2,{supported_endpoints:["/v1/realtime"]})});
 const a=normalize(raw,spec,hash,bytes);
 t(a.stats.basic===6&&a.stats.screened===3&&a.stats.strict_endpoint_candidate===1,"scope and prices");t(a.records.find(x=>x[0]==="f")[6]===false,"unknown modality");
 const dup=normalize('{"a":'+JSON.stringify(sample(1,2))+',"a":'+JSON.stringify(sample(1,2))+',"b":{"mode":"chat","mode":"completion","litellm_provider":"p","input_cost_per_token":1,"output_cost_per_token":2}}',spec,hash,bytes);
 t(dup.stats.duplicate_properties===2&&dup.stats.duplicate_excluded===2&&dup.stats.basic===0,"duplicates");
 const next={...spec,label:"b",commit:"b"},b=normalize(JSON.stringify({a:sample(1.1,2.2),b:sample(1,2,{alias_of:"a"}),c:sample(1,2,{input_cost_per_character:0}),f:sample(1,2,{supported_modalities:["text"]})}),next,hash,bytes);
 const r=compare([a,b],{snapshots:[spec,next],pairs:[[0,1]]}).summary.pairs[0];
 t(r.basic.n===4&&r.screened.n===3&&r.strict.n===1,"matched support");t(r.strict.scenarios.every(x=>Math.abs(x.change_percent-10)<1e-8),"known 10% ratio");t(r.basic_exits===2&&r.basic_entries===0&&r.matched_metadata_changed===1,"entries exits context");
 const c=normalize(JSON.stringify({a:sample(1,2,{source:"https://example.test/other"})}),next,hash,bytes);
 t(compare([a,c],{snapshots:[spec,next],pairs:[[0,1]]}).summary.pairs[0].strict.n===0,"changed context excluded");
 return n;
}
const here=dirname(fileURLToPath(import.meta.url)),hash=s=>createHash('sha256').update(s,'utf8').digest('hex'),bytes=s=>Buffer.byteLength(s,'utf8'),json=x=>JSON.stringify(x,null,2)+'\n',compact=x=>JSON.stringify(x)+'\n';
const d=JSON.parse(readFileSync(resolve(here,'design.json'),'utf8')),m=JSON.parse(readFileSync(resolve(here,'source_manifest.json'),'utf8'));
const args=process.argv.slice(2);
if(!((args.length===1&&args[0]==='--check')||(args.length===2&&args[0]==='--raw-dir')))throw Error('use --check or --raw-dir DIR');
const snapshots=m.inputs.map((r,i)=>{const s=readFileSync(resolve(here,r.filename),'utf8');if(hash(s)!==r.derived_sha256)throw Error('derived snapshot hash');const a=JSON.parse(s);if(a.raw_sha256!==r.source_sha256||a.raw_bytes!==r.source_bytes||a.commit!==r.source_commit)throw Error('source identity');if(args[0]==='--raw-dir'){const p=resolve(args[1],r.source_commit+'.json'),raw=readFileSync(p,'utf8');if(hash(raw)!==r.source_sha256||bytes(raw)!==r.source_bytes)throw Error('raw fingerprint mismatch');const replay=normalize(raw,d.snapshots[i],hash,bytes);if(compact(replay)!==s)throw Error('raw normalization replay differs')}return a});
const r=compare(snapshots,d),n=selfTest(normalize,compare,hash,bytes);
for(const [name,val] of [['summary.json',r.summary],['changed_pairs.json',r.changes]])if(readFileSync(resolve(here,name),'utf8')!==json(val))throw Error('replay differs '+name);
console.log('PASS CP54d: '+snapshots.length+' snapshots, '+r.summary.pairs.length+' comparisons, '+n+' synthetic checks, '+r.summary.checks.independent_log_geometric_scenarios+' ratio checks; raw replay '+(args[0]==='--raw-dir'?'included':'not requested'));
