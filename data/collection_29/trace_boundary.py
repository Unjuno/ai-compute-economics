"""Trace one adjacent first-parent boundary into the current observed price pair.
Bisection maintains false/true bracket even if predicate nonmonotonic.
Not necessarily first change, last change or historical push/market time.
Select top 20 residual key-week rows by absolute contribution, before official review.
Usage: python trace_boundary.py CACHE_ROOT
"""
from pathlib import Path
import csv,gzip,io,json,hashlib,math,datetime as dt,subprocess,urllib.request,collections,sys
from concurrent.futures import ThreadPoolExecutor
ROOT=Path(__file__).resolve().parents[2];OUT=Path(__file__).resolve().parent
CACHE=Path(sys.argv[1]).resolve();FP=CACHE/'upstream_first_parent_cache';RAW=CACHE/'boundary29_cache';RAW.mkdir(exist_ok=True)
sha=lambda b:hashlib.sha256(b).hexdigest()
def read(n):
 b=(ROOT/n).read_bytes()
 if n.endswith('.gz'):b=gzip.decompress(b)
 return list(csv.DictReader(io.StringIO(b.decode())))
def write(n,r):
 s=io.StringIO(newline='');w=csv.DictWriter(s,list(r[0]),lineterminator='\n');w.writeheader();w.writerows(r);b=s.getvalue().encode();(OUT/n).write_bytes(b);return {'file':n,'bytes':len(b),'rows':len(r),'sha256':sha(b)}
G=(FP/'first_parent_graph.txt').read_bytes();assert sha(G)==json.loads((ROOT/'data/collection_25/acquisition_manifest.json').read_text())['first_parent_graph_sha256']
# Ascending ancestry, timestamps monotonic on this pinned graph.
g=list(reversed([x.split() for x in G.decode().splitlines()]));pos={x[0]:i for i,x in enumerate(g)}
assert len(g)==20546 and all(g[i+1][2]==g[i][0] for i in range(len(g)-1))
meta={x['week_ending_utc']:x for x in json.loads(gzip.decompress((ROOT/'data/collection_25/first_parent_snapshot_manifest.json.gz').read_bytes()))}
D=dt.date.fromisoformat;W=dt.timedelta(days=7)
l=read('data/collection_28/extended_repricing_ledger.csv.gz')
sel=sorted([r for r in l if r['has_any_context']=='False'],key=lambda r:(-abs(float(r['weighted_contribution_log_pp'])),r['week_ending'],r['model_key']))[:20]
assert len(sel)==20
cache={};receipts={}
def fetch(i):
 id=g[i][0];f=RAW/(id+'.json.gz');url=f'https://raw.githubusercontent.com/BerriAI/litellm/{id}/model_prices_and_context_window.json'
 try:
  if f.exists():b=gzip.decompress(f.read_bytes())
  else:
   for p in (FP/'raw',CACHE/'repricing_audit28_cache',CACHE/'repricing_audit_cache',CACHE/'catalog_fix_cache',FP/'commit_review',CACHE/'weekly_cache/raw'):
    if (p/f.name).exists():b=gzip.decompress((p/f.name).read_bytes());break
   else:
    with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'AIComputeEconomicsResearch/0.1'}),timeout=12) as f0:b=f0.read(25_000_001)
    assert len(b)<=25_000_000
   f.write_bytes(gzip.compress(b,mtime=0))
  try:
   z=json.loads(b);assert isinstance(z,dict);status='valid_json';err=''
  except (ValueError,AssertionError) as e:z=None;status='invalid_json';err=str(e)
  return i,z,{'commit':id,'graph_pos_ascending':i,'raw_sha256':sha(b),'bytes':len(b),'status':status,'error':err,'url':url}
 except Exception as e:return i,None,{'commit':id,'graph_pos_ascending':i,'raw_sha256':'','bytes':0,'status':'acquisition_failed','error':repr(e),'url':url}
def load(ii):
 todo=sorted(set(ii)-cache.keys())
 with ThreadPoolExecutor(max_workers=6) as ex:
  for i,z,r in ex.map(fetch,todo):cache[i]=z;receipts[i]=r
def price(i,r,side):
 z=cache[i]
 if z is None:return None
 v=z.get(r['model_key'])
 try:
  if v['litellm_provider']!=r['provider'] or v['mode']!=r['mode']:return False
  return all(math.isclose(float(v[f+'_cost_per_token'])*1e6,float(r[side+'_'+f+'_usd_mtok']),rel_tol=1e-10,abs_tol=1e-10) for f in ('input','output'))
 except (KeyError,TypeError,ValueError):return False
tasks=[]
for r in sel:
 d=r['week_ending'];a=meta[str(D(d)-W)]['source_commit'];b=meta[d]['source_commit'];lo,hi=pos[a],pos[b];assert lo<hi
 tasks.append({'r':r,'lo':lo,'hi':hi,'initial_lo':lo,'initial_hi':hi,'status':'searching','steps':[]})
load([t[k] for t in tasks for k in ('lo','hi')])
for t in tasks:
 assert price(t['lo'],t['r'],'prior') is True and price(t['lo'],t['r'],'current') is False and price(t['hi'],t['r'],'current') is True
for round0 in range(20):
 active=[t for t in tasks if t['status']=='searching' and t['hi']-t['lo']>1]
 if not active:break
 load([(t['lo']+t['hi'])//2 for t in active])
 for t in active:
  m=(t['lo']+t['hi'])//2;v=price(m,t['r'],'current');t['steps'].append({'pos':m,'matches_current':v})
  if v is None:t['status']='blocked_invalid_or_unavailable_midpoint'
  elif v:t['hi']=m
  else:t['lo']=m
 print('round',round0+1,'active',len(active),'raw files',len(cache),flush=True)
rows=[]
for t in tasks:
 r=t['r'];lo,hi=t['lo'],t['hi'];assert price(lo,r,'current') is False and price(hi,r,'current') is True
 if t['status']=='searching':assert hi-lo==1;t['status']='adjacent_boundary_found'
 exact=t['status']=='adjacent_boundary_found' and price(lo,r,'prior') is True
 title=subprocess.check_output(['git','--git-dir='+str(FP/'graph.git'),'show','-s','--format=%s',g[hi][0]],text=True).strip() if t['status']=='adjacent_boundary_found' else ''
 rows.append({'week_ending':r['week_ending'],'model_key':r['model_key'],'provider':r['provider'],'weighted_contribution_log_pp':r['weighted_contribution_log_pp'],'initial_prior_commit':g[t['initial_lo']][0],'initial_current_commit':g[t['initial_hi']][0],'initial_graph_distance':t['initial_hi']-t['initial_lo'],'boundary_prior_commit':g[lo][0],'boundary_current_commit':g[hi][0],'boundary_prior_graph_pos':lo,'boundary_current_graph_pos':hi,'boundary_committer_date_utc':dt.datetime.fromtimestamp(int(g[hi][1]),dt.timezone.utc).isoformat(),'status':t['status'],'exact_weekly_prior_pair_at_boundary':exact,'boundary_current_title':title,'search_steps_json':json.dumps(t['steps'],separators=(',',':'))})
m={'selected_rows':len(sel),'selection':'top20 CP28 no-context key/week by absolute weighted contribution, deterministic tie break','raw_receipts':[receipts[i] for i in sorted(receipts)],'boundary_status_counts':dict(collections.Counter(r['status'] for r in rows)),'exact_pair_adjacent_boundaries':sum(r['exact_weekly_prior_pair_at_boundary'] for r in rows),'outputs':[write('first_parent_boundaries.csv',rows)],'input_hashes':{n:sha((ROOT/n).read_bytes()) for n in ('data/collection_28/extended_repricing_ledger.csv.gz','data/collection_25/first_parent_snapshot_manifest.json.gz','data/collection_25/acquisition_manifest.json')},'graph_sha256':sha(G),'limits':'Bisection finds one false-to-true adjacent state for final pair. Nonmonotonic paths possible; not proof first or last transition. Prior pair must match exactly for stronger pair context. Commit dates not actual integration/push or market-effective times. Invalid midpoint blocks; no imputation. Commit title alone not cause.'}
(OUT/'boundary_manifest.json').write_text(json.dumps(m,indent=2)+'\n')
print('summary',m['boundary_status_counts'],m['exact_pair_adjacent_boundaries'],'raw',len(receipts))
for r in rows:print(r['week_ending'],r['model_key'],r['status'],r['exact_weekly_prior_pair_at_boundary'],r['boundary_current_commit'][:12],r['boundary_current_title'][:160])
