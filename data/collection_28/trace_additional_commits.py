"""Selected residual upstream changes: exact pair and ancestry evidence.
No inference of real tariff time. Run with CACHE_ROOT fetch|build.
"""
import csv,gzip,json,io,hashlib,sys,math,subprocess,datetime as dt,urllib.request,collections
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
ROOT=Path(__file__).resolve().parents[2];OUT=Path(__file__).resolve().parent
CACHE=Path(sys.argv[1]).resolve();MODE=sys.argv[2];FP=CACHE/'upstream_first_parent_cache';RAW=CACHE/'repricing_audit28_cache';RAW.mkdir(exist_ok=True)
sha=lambda b:hashlib.sha256(b).hexdigest()
D=dt.date.fromisoformat;W=dt.timedelta(days=7)
def read(n):
 b=(ROOT/n).read_bytes()
 if n.endswith('.gz'):b=gzip.decompress(b)
 return list(csv.DictReader(io.StringIO(b.decode())))
def write(n,rs):
 s=io.StringIO(newline='');w=csv.DictWriter(s,list(rs[0]),lineterminator='\n');w.writeheader();w.writerows(rs);b=s.getvalue().encode()
 (OUT/n).write_bytes(b);return {'file':n,'sha256':sha(b),'bytes':len(b),'rows':len(rs)}
# Exact scopes are chosen from CP27 unreviewed groups; no class assignment
# from price direction. Batch titles not specific to a row are context only.
S=[
('19145805dd5d','vertex_ai-language-models','unit_or_tier_context','2024-06-23'),
('577b90aad8a7','vertex_ai-language-models','unit_or_tier_context','2024-06-23'),
('d1f8af9e44fe','vertex_ai-language-models;groq','unit_or_tier_context','2024-06-23'),
('db2cf5b5a53f','groq;vertex_ai-language-models','batch_context','2024-06-23'),
('8765e120f07c','groq','maintainer_fix_label','2024-06-30'),
('2d2282101b5f','gemini','batch_context','2024-09-15'),
('0295a2256117','gemini','batch_context','2024-09-15'),
('db3af20d840c','gemini','batch_context','2024-09-15'),
('415a3ede9e4e','gemini','batch_context','2024-09-15'),
('e5fefe510533','mistral','batch_context','2025-03-16'),
('398020a7504f','mistral','batch_context','2025-03-16'),
('56c32ef5031a','mistral','model_version_or_rate_update','2025-06-01'),
('c83a3ac9b429','deepinfra','batch_context','2025-10-05'),
('f2bb1ce31ec5','deepinfra','provider_refresh_context','2025-08-24'),
('49cb9bdbca87','deepinfra','batch_context','2025-08-24'),
('90edd98e0b2f','oci','maintainer_fix_label','2026-02-22'),
('fb15851f535d','deepinfra','provider_refresh_context','2026-08-30'),
('10631eb834c7','deepinfra','batch_context','2026-08-30'),
('2c4eb693ed92','openrouter','provider_refresh_context','2026-09-06'),
('32a3a653124c','openrouter','provider_refresh_context','2026-09-06'),
('7b96a11e5f56','openrouter','provider_refresh_context','2026-09-06'),
('631ba7f9e3d1','gemini','alias_sync_context','2026-09-20'),
('1517f1205c23','gemini','provider_refresh_context','2026-09-20'),
('a511c9d45dff','gemini','provider_refresh_context','2026-09-20'),
('41caaa301c42','gemini','provider_refresh_context','2026-09-20'),
('b893e6b926dd','gemini','provider_refresh_context','2026-09-20'),
('6edb549dbd9a','gemini','batch_context','2026-09-20'),
('d49743468018','vertex_ai;vertex_ai-mistral_models','provider_refresh_context','2026-09-13'),
('4ffd4ecc8318','vertex_ai;vertex_ai-mistral_models','provider_refresh_context','2026-09-13'),
('9456564b3cca','xai','provider_refresh_context','2026-08-16'),
('93037ea4d300','gemini','maintainer_fix_label','2025-04-13'),
('d88771ca4913','gemini','maintainer_fix_label','2025-09-07'),
('e60e64229046','watsonx','explicit_unit_error_label','2026-11-08'),
]
g=FP/'graph.git';graph=(FP/'first_parent_graph.txt').read_bytes()
assert sha(graph)==json.loads((ROOT/'data/collection_25/acquisition_manifest.json').read_text())['first_parent_graph_sha256']
fp={r.split()[0] for r in graph.decode().splitlines()}
sel=[]
for prefix,providers,kind,week in S:
 id=subprocess.check_output(['git','--git-dir='+str(g),'rev-parse',prefix+'^{commit}'],text=True).strip()
 a=subprocess.check_output(['git','--git-dir='+str(g),'show','-s','--format=%H%n%ct%n%P%n%s',id],text=True).splitlines()
 assert a[0]==id and a[2]
 sel.append({'commit':id,'parent':a[2].split()[0],'committer_epoch_utc':int(a[1]),'title':a[3],'on_first_parent':id in fp,'provider_scope':providers,'review_class':kind,'week_ending':week})
ids=sorted({s[k] for s in sel for k in ('commit','parent')})
def fetch(id):
 f=RAW/(id+'.json.gz');url=f'https://raw.githubusercontent.com/BerriAI/litellm/{id}/model_prices_and_context_window.json'
 try:
  if f.exists():b=gzip.decompress(f.read_bytes())
  else:
   for base in (CACHE/'repricing_audit_cache',FP/'raw',FP/'commit_review',CACHE/'catalog_fix_cache',CACHE/'weekly_cache/raw'):
    if (base/f.name).exists():b=gzip.decompress((base/f.name).read_bytes());break
   else:
    with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'AIComputeEconomicsResearch/0.1'}),timeout=15) as r:
     b=r.read(25_000_001)
    assert len(b)<=25_000_000
   f.write_bytes(gzip.compress(b,mtime=0))
  try:
   a=json.loads(b);assert isinstance(a,dict);status='valid_json';error=''
  except (ValueError,AssertionError) as e:status='invalid_json';error=str(e)
  return {'commit':id,'url':url,'raw_sha256':sha(b),'bytes':len(b),'status':status,'error':error}
 except Exception as e:return {'commit':id,'url':url,'raw_sha256':'','bytes':0,'status':'acquisition_failed','error':repr(e)}
if MODE=='fetch':
 with ThreadPoolExecutor(max_workers=6) as ex:rec=list(ex.map(fetch,ids))
 (RAW/'receipts.json').write_text(json.dumps(rec,indent=2)+'\n')
 print('acquisition',len(rec),dict(collections.Counter(r['status'] for r in rec)))
 raise SystemExit
assert MODE=='build'
rec=json.loads((RAW/'receipts.json').read_text());assert {r['commit'] for r in rec}==set(ids)
raw={}
for r in rec:
 if r['status']=='acquisition_failed':continue
 b=gzip.decompress((RAW/(r['commit']+'.json.gz')).read_bytes());assert sha(b)==r['raw_sha256']
 if r['status']=='valid_json':raw[r['commit']]=json.loads(b)
T={(r['week_ending'],r['model_key']):r for r in read('data/collection_27/first_parent_repricing_ledger.csv.gz') if r['review_state']=='unreviewed'}
assert len(T)==496
met={x['week_ending_utc']:x for x in json.loads(gzip.decompress((ROOT/'data/collection_25/first_parent_snapshot_manifest.json.gz').read_bytes()))}
def anc(a,b):
 rc=subprocess.run(['git','--git-dir='+str(g),'merge-base','--is-ancestor',a,b],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL).returncode
 assert rc in (0,1);return rc==0
def exact(v,r,side):
 try:return v['litellm_provider']==r['provider'] and v['mode']==r['mode'] and all(math.isclose(float(v[k+'_cost_per_token'])*1e6,float(r[side+'_'+k+'_usd_mtok']),rel_tol=1e-10,abs_tol=1e-10) for k in ('input','output'))
 except (KeyError,ValueError,TypeError):return False
matches=[]
for s in sel:
 d=s['week_ending'];prior=str(D(d)-W);id=s['commit'];parent=s['parent']
 s['reachable_current_not_prior']=anc(id,met[d]['source_commit']) and not anc(id,met[prior]['source_commit'])
 s['pair_valid']=id in raw and parent in raw;s['exact_rows']=0
 if not s['pair_valid']:continue
 a,b=raw[parent],raw[id]
 for k in sorted(a.keys()&b.keys()):
  t=T.get((d,k))
  if not t or t['provider'] not in s['provider_scope'].split(';'):continue
  if exact(a[k],t,'prior') and exact(b[k],t,'current'):
   s['exact_rows']+=1
   matches.append({'week_ending':d,'model_key':k,'provider':t['provider'],'commit':id,'parent':parent,'review_class':s['review_class'],'reachable_current_not_prior':s['reachable_current_not_prior'],'on_first_parent':s['on_first_parent']})
assert matches
o=write('additional_commit_matches.csv',matches)
m={'selected_commits':sel,'raw_receipts':rec,'exact_matches':len(matches),'unique_reachable_rows':len({(r['week_ending'],r['model_key']) for r in matches if r['reachable_current_not_prior']}),'outputs':[o],'inputs':{n:sha((ROOT/n).read_bytes()) for n in ('data/collection_27/first_parent_repricing_ledger.csv.gz','data/collection_25/first_parent_snapshot_manifest.json.gz','data/collection_25/acquisition_manifest.json')},'limits':'Purposive source pairs; reachable at current but not prior snapshot on pinned graph. Side commit timestamp is not main integration time. Exact values do not establish market rate or cause. JSON invalid/failure retained; no repair.'}
(OUT/'commit_audit.json').write_text(json.dumps(m,indent=2)+'\n')
print('matches',len(matches),'unique reachable',m['unique_reachable_rows'])
for s in sel:
 if s['exact_rows']:print(s['commit'][:12],s['review_class'],s['exact_rows'],s['reachable_current_not_prior'],s['title'][:100])
