"""Review selected upstream correction/registry-audit commits against exact weekly key transitions.
Use parent and child raw JSON from pinned upstream commits, verified cached API-page history.
No upstream code executed. A maintainer fix label is not proof of a market-effective tariff.
Usage: python3 data/collection_24/review_catalog_fixes.py WEEKLY_CACHE FIX_CACHE
"""
from pathlib import Path
import csv,gzip,io,json,hashlib,math,datetime as dt,collections,statistics as st,sys,urllib.request
from concurrent.futures import ThreadPoolExecutor
ROOT=Path(__file__).resolve().parents[2];OUT=Path(__file__).resolve().parent
WEEKCACHE=Path(sys.argv[1]);CACHE=Path(sys.argv[2]);CACHE.mkdir(parents=True,exist_ok=True)
D=dt.date.fromisoformat;DAY=dt.timedelta(days=1);W=7*DAY
def sha(b):return hashlib.sha256(b).hexdigest()
inputs={}
def read(n):
 b=(ROOT/n).read_bytes();inputs[n]=sha(b)
 if n.endswith('.gz'):b=gzip.decompress(b)
 return list(csv.DictReader(io.StringIO(b.decode('utf-8-sig'))))
def write(n,r):
 assert r
 s=io.StringIO(newline='');w=csv.DictWriter(s,list(r[0]),lineterminator='\n');w.writeheader();w.writerows(r);b=s.getvalue().encode()
 if n.endswith('.gz'):b=gzip.compress(b,mtime=0)
 (OUT/n).write_bytes(b);return {'file':n,'rows':len(r),'bytes':len(b),'sha256':sha(b)}
# Purposive reviews, selected from large-magnitude weekly contributors and explicit
# maintainer descriptions. "fix" may mean stale tariff or correction, not proof
# that an earlier effective rate never existed.
SELECT=[
 ('8b179f0a89d0','maintainer_pricing_fix','watsonx'),
 ('3bc8f76d1244','explicit_incorrect_pricing_fix','watsonx'),
 ('fb15851f535d','registry_audit_fix','wandb'),
 ('7a8226e75275','registry_audit_fix','wandb'),
 ('9c5b20abdd79','maintainer_list_price_correction','watsonx'),
 ('664b384dce19','explicit_incorrect_pricing_fix','wandb'),
 ('6e8e3b30f997','pricing_update_with_unit_test','databricks'),
 ('b68fee48a670','maintainer_pricing_fix','groq'),
 ('cab057da4ade','maintainer_pricing_fix','vertex_ai-language-models'),
 ('795b29dfc461','pricing_update_not_proven_correction','cohere;cohere_chat')
]
m=json.loads((ROOT/'data/collection_05/manifest.json').read_text())
cs=[]
for f,h in m['commit_listing_page_sha256'].items():
 p=WEEKCACHE/f;b=p.read_bytes();assert sha(b)==h
 cs+=json.loads(b)
assert len(cs)==2933
by={c['sha']:c for c in cs}
sel=[]
for prefix,kind,providers in SELECT:
 hits=[c for c in cs if c['sha'].startswith(prefix)];assert len(hits)==1
 c=hits[0];assert len(c['parents'])==1
 sel.append((c,kind,set(providers.split(';'))))
ids=sorted({s for c,_,_ in sel for s in (c['sha'],c['parents'][0]['sha'])})
def fetch(id):
 p=CACHE/(id+'.json.gz')
 if p.exists():b=gzip.decompress(p.read_bytes())
 elif (WEEKCACHE/'raw'/(id+'.json.gz')).exists():b=gzip.decompress((WEEKCACHE/'raw'/(id+'.json.gz')).read_bytes())
 else:
  u=f'https://raw.githubusercontent.com/BerriAI/litellm/{id}/model_prices_and_context_window.json'
  with urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'AIComputeEconomicsResearch/0.1','Accept':'application/json'}),timeout=20) as f:
   assert f.status==200;b=f.read(25_000_001)
  assert len(b)<=25_000_000
  p.write_bytes(gzip.compress(b,mtime=0))
 data=json.loads(b);assert isinstance(data,dict)
 if not p.exists():p.write_bytes(gzip.compress(b,mtime=0))
 return id,data,{'commit':id,'raw_sha256':sha(b),'bytes':len(b),'source_url':f'https://raw.githubusercontent.com/BerriAI/litellm/{id}/model_prices_and_context_window.json'}
with ThreadPoolExecutor(max_workers=4) as ex:raw={id:(data,r) for id,data,r in ex.map(fetch,ids)}
trans=read('data/collection_23/weekly_key_transitions.csv.gz')
tr={(x['interval_end_inclusive_catalog_date'],x['model_key']):x for x in trans if x['positive_stable_key_repricing']=='True'}
assert len(tr)==670
def pair(v):
 if not isinstance(v,dict) or v.get('mode') not in ('chat','completion'):return None
 try:
  p=(float(v['input_cost_per_token'])*1e6,float(v['output_cost_per_token'])*1e6)
  if not all(math.isfinite(x) and x>0 for x in p):return None
 except (KeyError,ValueError,TypeError,OverflowError):return None
 return v.get('litellm_provider'),v.get('mode'),*p
def equal(a,b):return a[:2]==b[:2] and all(math.isclose(x,y,rel_tol=1e-10,abs_tol=1e-10) for x,y in zip(a[2:],b[2:]))
changes=[];receipts=[]
for c,kind,providers in sel:
 id=c['sha'];parent=c['parents'][0]['sha'];before,after=raw[parent][0],raw[id][0]
 date=D(c['commit']['committer']['date'][:10]);d=date+(6-date.weekday())*DAY
 reviewed=0;matched=0
 for k in sorted(before.keys()&after.keys()):
  a,b=pair(before[k]),pair(after[k])
  if not a or not b or a[:2]!=b[:2] or a[0] not in providers or equal(a,b):continue
  reviewed+=1;r=tr.get((str(d),k))
  if not r:continue
  old=(r['prior_provider'],r['prior_mode'],float(r['prior_input_usd_mtok']),float(r['prior_output_usd_mtok']))
  new=(r['current_provider'],r['current_mode'],float(r['current_input_usd_mtok']),float(r['current_output_usd_mtok']))
  if not (equal(a,old) and equal(b,new)):continue
  matched+=1
  changes.append({'week_ending':str(d),'model_key':k,'provider':a[0],'mode':a[1],'upstream_commit':id,'parent_commit':parent,'commit_at':c['commit']['committer']['date'],'review_class':kind,'prior_input_usd_mtok':r['prior_input_usd_mtok'],'current_input_usd_mtok':r['current_input_usd_mtok'],'prior_output_usd_mtok':r['prior_output_usd_mtok'],'current_output_usd_mtok':r['current_output_usd_mtok'],'commit_url':f'https://github.com/BerriAI/litellm/commit/{id}','exact_parent_child_and_weekly_pairs':True,'market_effective_date_verified':False})
 receipts.append({'commit':id,'parent':parent,'commit_at':c['commit']['committer']['date'],'review_class':kind,'provider_scope':sorted(providers),'title':c['commit']['message'].splitlines()[0],'selected_stable_positive_price_changes':reviewed,'exact_weekly_matches':matched,'commit_url':f'https://github.com/BerriAI/litellm/commit/{id}'})
print('RECEIPTS',[(x['commit'][:12],x['review_class'],x['selected_stable_positive_price_changes'],x['exact_weekly_matches']) for x in receipts])
# Preserve distinctions: exclude only explicit incorrect-pricing fixes in narrow
# sensitivity, then broaden to maintainer fix/audit labels. Never edit raw history.
groups=collections.defaultdict(set)
for r in changes:groups[(r['week_ending'],r['model_key'])].add(r['review_class'])
N={k for k,v in groups.items() if 'explicit_incorrect_pricing_fix' in v}
B={k for k,v in groups.items() if v&{'explicit_incorrect_pricing_fix','maintainer_pricing_fix','registry_audit_fix','maintainer_list_price_correction'}}
assert N<=B and N
p=collections.defaultdict(dict)
for y in (2024,2025,2026):
 for r in read(f'data/collection_05/weekly_price_runs_{y}.csv.gz'):
  if r['price_status']!='positive_listed':continue
  a,b=D(r['first_week_ending']),D(r['last_week_ending'])
  k=(r['model_key'],r['provider'],r['mode'])
  v=.75*float(r['input_usd_per_million_tokens'])+.25*float(r['output_usd_per_million_tokens'])
  while a<=b:p[a][k]=v;a+=W
assert len(p)==131
# Neutralize the identified price movement within the index, holding the ORIGINAL
# matched-provider and matched-key denominator fixed. This is a counterfactual
# sensitivity on catalogue changes, not a corrected historic market index.
rows=[];levels={'baseline':100.,'explicit_incorrect_only':100.,'broader_fix_labels':100.}
reference={r['catalog_date']:r for r in read('data/collection_23/catalog_decomposition.csv.gz') if r['frequency']=='weekly_sunday' and float(r['input_share'])==.75}
contrib=[]
for a,d in zip(sorted(p),sorted(p)[1:]):
 A,Z=p[a],p[d];common=A.keys()&Z.keys()
 byp=collections.defaultdict(list)
 for k in sorted(common):byp[k[1]].append((k,100*math.log(Z[k]/A[k])))
 den=len(byp)
 val={k:st.fmean(x[1] for x in v)/den for k,v in byp.items()}
 base=st.fmean(st.fmean(x[1] for x in v) for v in byp.values());assert math.isclose(base,float(reference[str(d)]['matched_provider_log_pp']),abs_tol=1e-8)
 # Save the leading provider and concentration, not just top movements.
 lead=max(val,key=lambda k:(abs(val[k]),k));abs_total=sum(abs(x) for x in val.values())
 dropped={}
 for name,s in [('baseline',set()),('explicit_incorrect_only',N),('broader_fix_labels',B)]:
  loss=sum(v/len(byp[k[1]])/den for k,v in (kv for v in byp.values() for kv in v) if (str(d),k[0]) in s)
  new=base-loss;levels[name]*=math.exp(new/100)
  dropped[name]=(new,loss)
 # Arithmetic check of per-label attribution.
 assert abs(sum(val.values())-base)<1e-9
 rows.append({'week_ending':str(d),'matched_provider_labels':den,'matched_keys':len(common),'baseline_log_pp':round(base,10),'leading_provider_label':lead,'leading_provider_contribution_log_pp':round(val[lead],10),'leading_abs_share':round(abs(val[lead])/abs_total,10) if abs_total else 0.,'explicit_incorrect_keys':sum((str(d),k[0]) in N for k in common),'broader_fix_keys':sum((str(d),k[0]) in B for k in common),'explicit_incorrect_only_log_pp':round(dropped['explicit_incorrect_only'][0],10),'broader_fix_labels_log_pp':round(dropped['broader_fix_labels'][0],10),'neutralized_explicit_log_pp':round(dropped['explicit_incorrect_only'][1],10),'neutralized_broader_log_pp':round(dropped['broader_fix_labels'][1],10),'baseline_index':round(levels['baseline'],10),'explicit_incorrect_only_index':round(levels['explicit_incorrect_only'],10),'broader_fix_labels_index':round(levels['broader_fix_labels'],10)})
 for k,v in sorted(val.items(),key=lambda z:(-abs(z[1]),z[0]))[:3]:
  if not v:continue
  contrib.append({'week_ending':str(d),'provider_label':k,'contribution_log_pp':round(v,10),'provider_matched_keys':len(byp[k]),'changed_keys':sum(abs(z)>1e-12 for _,z in byp[k]),'provider_labels_in_link':den})
outputs=[write('upstream_fix_matches.csv',changes),write('correction_sensitivity_weekly.csv',rows),write('top_provider_weekly_contributions.csv',contrib)]
receipt={'scope':'Selected maintainer commits and exact parent/child tariff pairs matched to adjacent weekly catalogue transitions. No independent historical rate correction or first-parent reconstruction. Raw bytes retained locally.','selected_commits':receipts,'raw_receipts':[raw[id][1] for id in ids],'weekly_cache_manifest_sha256':sha((ROOT/'data/collection_05/manifest.json').read_bytes()),'input_hashes':inputs,'unique_matched_transitions':len(groups),'explicit_incorrect_matches':len(N),'broader_fix_matches':len(B),'end_indices':levels,'outputs':outputs,'limits':'Purposive 10 commits, incomplete correction review. Narrow explicit incorrect labels may include stale tariff updates; broad labels even less definitive. Exact weekly pair and commit timestamps do not prove deployment or historical effective date. Neutralization fixes original weights and zeroes selected log changes, not backdates corrected values. Use only sensitivity; raw observations unchanged. The selected cohere pricing update is not automatically classified as correction.'}
(OUT/'catalog_fix_audit.json').write_text(json.dumps(receipt,indent=2)+'\n')
print('unique matches',len(groups),'explicit',len(N),'broader',len(B),'end indices',levels)
for r in sorted(rows,key=lambda x:-abs(x['baseline_log_pp']))[:8]:print(r)
