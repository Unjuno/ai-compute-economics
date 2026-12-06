"""Investigate the main-ancestry-only Novita price jump with pinned upstream raw bytes.
Selected maintainer add/fix commits, not a provider invoice/effective-price audit.
Usage: python3 data/collection_25/review_novita_fix.py UPSTREAM_CACHE
"""
from pathlib import Path
import csv,gzip,io,json,hashlib,math,datetime as dt,collections,sys,subprocess,urllib.request
ROOT=Path(__file__).resolve().parents[2];OUT=Path(__file__).resolve().parent
CACHE=Path(sys.argv[1]);GIT=CACHE/'graph.git';RAW=CACHE/'commit_review';RAW.mkdir(parents=True,exist_ok=True)
D=dt.date.fromisoformat;W=dt.timedelta(days=7)
def sha(b):return hashlib.sha256(b).hexdigest()
def csvout(n,rs):
 s=io.StringIO(newline='');w=csv.DictWriter(s,list(rs[0]),lineterminator='\n');w.writeheader();w.writerows(rs)
 b=s.getvalue().encode();(OUT/n).write_bytes(b);return {'file':n,'sha256':sha(b),'bytes':len(b),'rows':len(rs)}
def pair(v):
 if not isinstance(v,dict) or v.get('mode') not in ('chat','completion') or v.get('litellm_provider')!='novita':return None
 try:
  a,b=float(v['input_cost_per_token'])*1e6,float(v['output_cost_per_token'])*1e6
  if not (math.isfinite(a) and math.isfinite(b) and a>0 and b>0):return None
 except (ValueError,TypeError,KeyError,OverflowError):return None
 return v['mode'],a,b
def same(a,b):
 return a is not None and b is not None and a[0]==b[0] and all(math.isclose(x,y,rel_tol=1e-10,abs_tol=1e-10) for x,y in zip(a[1:],b[1:]))
graph=(CACHE/'first_parent_graph.txt').read_bytes()
am=json.loads((OUT/'acquisition_manifest.json').read_text())
assert sha(graph)==am['first_parent_graph_sha256']
g={r[0]:r for r in map(str.split,graph.decode().splitlines())}
commits={'add':'0575bd2d1cebb6b829b7103376924bdeb8c7ff61','fix':'b7c5662273975708a497de15c375d97b0ab5c8d3'}
receipts=[];raw={}
for kind,id in commits.items():
 row=g[id];assert len(row)==3
 p=row[2]
 title=subprocess.check_output(['git','--git-dir='+str(GIT),'show','-s','--format=%s',id],text=True).strip()
 receipts.append({'role':kind,'commit':id,'parent':p,'committer_utc':dt.datetime.fromtimestamp(int(row[1]),dt.timezone.utc).isoformat(),'title':title,'source_url':f'https://github.com/BerriAI/litellm/commit/{id}'})
 for s in (p,id):
  f=RAW/(s+'.json.gz');u=f'https://raw.githubusercontent.com/BerriAI/litellm/{s}/model_prices_and_context_window.json'
  if not f.exists():
   with urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'AIComputeEconomicsResearch/0.1'}),timeout=15) as r:b=r.read(25_000_001)
   assert len(b)<25_000_001;f.write_bytes(gzip.compress(b,mtime=0))
  b=gzip.decompress(f.read_bytes());raw[s]=(json.loads(b),{'commit':s,'source_url':u,'bytes':len(b),'sha256':sha(b)})
pan={}
for r in csv.DictReader(gzip.open(OUT/'first_parent_price_runs_2026.csv.gz','rt')):
 for d in ('2026-01-04','2026-01-11','2026-01-18'):
  if r['first_week_ending']<=d<=r['last_week_ending'] and r['provider']=='novita' and r['price_status']=='positive_listed':
   pan[d,r['model_key']]=(r['mode'],float(r['input_usd_per_million_tokens']),float(r['output_usd_per_million_tokens']))
a=raw[receipts[0]['parent']][0];b=raw[commits['add']][0];c=raw[receipts[1]['parent']][0];e=raw[commits['fix']][0]
rows=[]
for k in sorted(set(c)&set(e)):
 x,y=pair(c[k]),pair(e[k])
 if not x or not y or same(x,y):continue
 old=pan.get(('2026-01-11',k));new=pan.get(('2026-01-18',k))
 equal=same(old,x) and same(new,y)
 ratio=(x[1]/y[1],x[2]/y[2])
 factor=all(math.isclose(v,10000.,rel_tol=1e-10) for v in ratio)
 rows.append({'week_ending':'2026-01-18','model_key':k,'provider':'novita','mode':x[0],'prior_input_usd_mtok':x[1],'current_input_usd_mtok':y[1],'prior_output_usd_mtok':x[2],'current_output_usd_mtok':y[2],'prior_over_current_input':round(ratio[0],9),'prior_over_current_output':round(ratio[1],9),'both_weekly_endpoint_pairs_exact':equal,'both_sides_factor_10000':factor,'added_with_same_prior_pair':pair(a.get(k)) is None and same(pair(b.get(k)),x),'no_positive_key_at_2026_01_04':('2026-01-04',k) not in pan,'fix_commit':commits['fix'],'market_effective_date_verified':False})
out=[csvout('novita_fix_pairs.csv',rows)]
m={'selected_commits':receipts,'raw_receipts':[x[1] for k,x in sorted(raw.items())],'weekly_comparable_fix_pairs':len(rows),'exact_weekly_endpoint_pairs':sum(r['both_weekly_endpoint_pairs_exact'] for r in rows),'exact_and_both_factor_10000':sum(r['both_weekly_endpoint_pairs_exact'] and r['both_sides_factor_10000'] for r in rows),'exact_pairs_added_same_prior_price':sum(r['both_weekly_endpoint_pairs_exact'] and r['added_with_same_prior_pair'] for r in rows),'outputs':out,'limits':'Upstream explicitly describes a model price fix. A subset with the same factor of 10,000 on both sides, alongside other extreme changes, is strong evidence of a catalogue scale issue, not independent historical provider tariff proof. Do not infer billing error, market-effective date or backdate a price. Neutralize selected weekly movement only in sensitivity.'}
(OUT/'novita_fix_audit.json').write_text(json.dumps(m,indent=2)+'\n')
print(json.dumps(m,indent=2))
