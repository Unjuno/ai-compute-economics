"""Exhaustive first-parent weekly positive-pair inventory and targeted source audit.
No tariff-effective date inferred from commits. Optional cache for original raw evidence.
Usage: python audit_repricing.py CACHE_ROOT [fetch|build]
"""
from pathlib import Path
import sys,csv,gzip,io,json,hashlib,math,datetime as dt,collections,statistics as st,subprocess,urllib.request
from concurrent.futures import ThreadPoolExecutor
ROOT=Path(__file__).resolve().parents[2];OUT=Path(__file__).resolve().parent
CACHE=Path(sys.argv[1]).resolve();MODE=sys.argv[2];FP=CACHE/'upstream_first_parent_cache';RAW=CACHE/'repricing_audit_cache';RAW.mkdir(exist_ok=True)
D=dt.date.fromisoformat;W=dt.timedelta(days=7);DAY=dt.timedelta(days=1)
sha=lambda b:hashlib.sha256(b).hexdigest()
inputs={}
def read(n):
 b=(ROOT/n).read_bytes();inputs[n]=sha(b)
 if n.endswith('.gz'):b=gzip.decompress(b)
 return list(csv.DictReader(io.StringIO(b.decode('utf-8-sig'))))
def write(n,rows):
 assert rows,n
 s=io.StringIO(newline='');w=csv.DictWriter(s,list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows);b=s.getvalue().encode()
 if n.endswith('.gz'):b=gzip.compress(b,mtime=0)
 (OUT/n).write_bytes(b);return {'file':n,'sha256':sha(b),'bytes':len(b),'rows':len(rows)}
def fmt(x):return round(x,11) if isinstance(x,float) else x
def clean(r):return {k:fmt(v) for k,v in r.items()}
# Purposive targeted scopes. Class describes the evidence, not market truth.
# All source pairs must match both weekly endpoints. Main commits use the
# actual first parent, side commits are labelled as such and not assumed to
# be the branch integration instant. Mixed batch commits receive narrow scopes.
S=[
('d1f8af9e44fe','vertex_ai-language-models','conversion_or_mixed_pricing','2024-06-23'),
('cab057da4ade','vertex_ai-language-models','conversion_or_mixed_pricing','2024-06-23'),
('2452753e084e','gemini','maintainer_price_fix','2024-07-07'),
('899eaa9566ec','cohere;cohere_chat','revision_refresh','2024-09-15'),
('b64b7a94aea9','gemini','maintainer_price_fix','2024-09-15'),
('6005450c8fe6','vertex_ai-language-models','conversion_or_mixed_pricing','2024-10-13'),
('2acb0c0675d8','vertex_ai-language-models','unclassified_batch','2024-10-13'),
('cc84b09b953a','vertex_ai-language-models','conversion_or_mixed_pricing','2024-11-10'),
('4debf4ecebac','vertex_ai-language-models','conversion_or_mixed_pricing','2024-11-10'),
('8ce53be4987d','vertex_ai-language-models','conversion_or_mixed_pricing','2024-11-10'),
('cca9cfe667f4','vertex_ai-mistral_models','maintainer_price_fix','2024-12-29'),
('82a869a9b6e8','vertex_ai-mistral_models','maintainer_price_fix','2024-12-29'),
('9f0f2b3f016a','vertex_ai-vision-models','maintainer_price_fix','2025-02-02'),
('b8445436cdfa','vertex_ai-vision-models','maintainer_price_fix','2025-02-02'),
('346d8a913206','deepseek','announced_tariff_change_candidate','2025-02-09'),
('a2bc0c0f36ae','azure_ai','maintainer_price_fix','2025-04-20'),
('fd40bc6ddd07','sambanova','unclassified_model_update','2025-05-25'),
('c1a4d3a7045c','databricks','explicit_wrong_price','2025-05-25'),
('62ae6d8bbc0e','deepinfra','unclassified_model_update','2025-08-24'),
('f2bb1ce31ec5','deepinfra','unclassified_model_update','2025-08-24'),
('49cb9bdbca87','deepinfra','unclassified_batch','2025-08-24'),
('566adebdec41','text-completion-openai','unclassified_model_update','2025-12-07'),
('664b384dce19','moonshot','explicit_wrong_price','2025-12-07'),
('478bdcb60b96','deepseek','alias_revision_sync','2026-01-18'),
('9f6fa4fb49ad','azure_ai','maintainer_price_fix','2026-01-18'),
('e8fa8c5fa14d','vertex_ai-zai_models','maintainer_price_fix','2026-01-18'),
('829bd6a8cc7c','tencent','maintainer_price_fix','2026-10-18'),
('5a0a8ffafe6b','deepseek','maintainer_price_fix','2026-08-23'),
('947dbbf0298e','deepseek;vertex_ai-deepseek_models;vertex_ai-qwen_models','unclassified_batch','2026-08-23'),
('418c7c6012d7','deepseek;vertex_ai-deepseek_models;vertex_ai-qwen_models','unclassified_batch','2026-08-23'),
('007bd43cfb6e','deepseek;vertex_ai-deepseek_models;vertex_ai-qwen_models','unclassified_batch','2026-08-23'),
('f0849eb0c949','xai','retirement_or_alias_repricing','2026-08-30'),
('2bd7b5864023','xai','retirement_or_alias_repricing','2026-08-30'),
('10631eb834c7','xai','unclassified_batch','2026-08-30'),
('e55dbaf34710','xai','unclassified_batch','2026-08-30'),
('6e569ee0c7a5','xai','unclassified_batch','2026-08-30'),
]
GIT=FP/'graph.git';graph=(FP/'first_parent_graph.txt').read_bytes()
a25=json.loads((ROOT/'data/collection_25/acquisition_manifest.json').read_text());assert sha(graph)==a25['first_parent_graph_sha256']
fp={r.split()[0] for r in graph.decode().splitlines()}
m05=json.loads((ROOT/'data/collection_05/manifest.json').read_text())
hist={}
for f,h in m05['commit_listing_page_sha256'].items():
 b=(CACHE/'weekly_cache'/f).read_bytes();assert sha(b)==h
 hist.update({x['sha']:x for x in json.loads(b)})
assert len(hist)==2933
def get_commit(prefix):
 full=subprocess.check_output(['git','--git-dir='+str(GIT),'rev-parse',prefix+'^{commit}'],text=True).strip()
 out=subprocess.check_output(['git','--git-dir='+str(GIT),'show','-s','--format=%H%n%ct%n%P%n%s',full],text=True).splitlines()
 assert out[0]==full and out[2]
 return full,out[2].split()[0],int(out[1]),out[3]
sel=[]
for prefix,providers,kind,week in S:
 c,parent,ts,title=get_commit(prefix)
 sel.append({'commit':c,'parent':parent,'committer_epoch_utc':ts,'title':title,'on_first_parent':c in fp,'provider_scope':providers,'review_class':kind,'week_ending':week})
ids=sorted({x[k] for x in sel for k in ('commit','parent')})
def fetch(id):
 f=RAW/(id+'.json.gz')
 if f.exists():b=gzip.decompress(f.read_bytes())
 else:
  for base in (FP/'raw',FP/'commit_review',CACHE/'catalog_fix_cache',CACHE/'weekly_cache/raw'):
   if (base/f.name).exists():b=gzip.decompress((base/f.name).read_bytes());break
  else:
   u=f'https://raw.githubusercontent.com/BerriAI/litellm/{id}/model_prices_and_context_window.json'
   with urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'AIComputeEconomicsResearch/0.1','Accept':'application/json'}),timeout=20) as r:
    assert r.status==200;b=r.read(25_000_001)
   assert len(b)<=25_000_000
  f.write_bytes(gzip.compress(b,mtime=0))
 try:
  data=json.loads(b);assert isinstance(data,dict);status='valid_json';error=''
 except (ValueError,AssertionError) as e:status='invalid_json';error=str(e)
 return id,{'commit':id,'raw_sha256':sha(b),'bytes':len(b),'status':status,'parse_error':error,'source_url':f'https://raw.githubusercontent.com/BerriAI/litellm/{id}/model_prices_and_context_window.json'}
if MODE=='fetch':
 with ThreadPoolExecutor(max_workers=6) as pool:
  for i,r in pool.map(fetch,ids):print(i[:12],r['bytes'],flush=True)
 raise SystemExit
assert MODE=='build'
receipts=[];raw={}
for id in ids:
 assert (RAW/(id+'.json.gz')).exists()
 _,r=fetch(id);receipts.append(r)
 if r['status']=='valid_json':raw[id]=json.loads(gzip.decompress((RAW/(id+'.json.gz')).read_bytes()))
# Full inventory of exact positive stable-key endpoint changes.
p=collections.defaultdict(dict)
for y in (2024,2025,2026):
 for r in read(f'data/collection_25/first_parent_price_runs_{y}.csv.gz'):
  if r['price_status']!='positive_listed':continue
  d,e=D(r['first_week_ending']),D(r['last_week_ending']);k=(r['model_key'],r['provider'],r['mode'])
  v=(float(r['input_usd_per_million_tokens']),float(r['output_usd_per_million_tokens']));assert min(v)>0
  while d<=e:
   assert k not in p[d];p[d][k]=v;d+=W
assert len(p)==131
def blend(v):return .75*v[0]+.25*v[1]
def relative(a,b):return 100*math.log(blend(b)/blend(a))
def same(a,b):return all(math.isclose(x,y,rel_tol=1e-10,abs_tol=1e-10) for x,y in zip(a,b))
T={};denoms={}
for a,b in zip(sorted(p),sorted(p)[1:]):
 A,B=p[a],p[b];C=A.keys()&B.keys();den=collections.Counter(k[1] for k in C);denoms[b]=(C,den)
 for k in sorted(C):
  if A[k]==B[k]:continue
  z=relative(A[k],B[k]);T[str(b),k[0]]={'week_ending':str(b),'model_key':k[0],'provider':k[1],'mode':k[2],'prior_input_usd_mtok':A[k][0],'current_input_usd_mtok':B[k][0],'prior_output_usd_mtok':A[k][1],'current_output_usd_mtok':B[k][1],'blend75_log_pp':z,'weighted_contribution_log_pp':z/(len(den)*den[k[1]]),'matched_keys_in_provider':den[k[1]],'matched_provider_labels':len(den)}
assert len(T)==712
def exact(t,r):
 return t and t[0]==r['provider'] and t[1]==r['mode']
def pair(v):
 if not isinstance(v,dict) or v.get('mode') not in ('chat','completion'):return None
 try:
  x,y=float(v['input_cost_per_token'])*1e6,float(v['output_cost_per_token'])*1e6
  if min(x,y)<=0 or not all(map(math.isfinite,(x,y))):return None
 except (KeyError,ValueError,TypeError,OverflowError):return None
 return v.get('litellm_provider'),v['mode'],x,y
def before(r):return (r['prior_input_usd_mtok'],r['prior_output_usd_mtok'])
def after(r):return (r['current_input_usd_mtok'],r['current_output_usd_mtok'])
# Exact source transition rows and candidate ancestry evidence. For side
# commits verify reachability at current but not previous pinned snapshot.
meta=json.loads(gzip.decompress((ROOT/'data/collection_25/first_parent_snapshot_manifest.json.gz').read_bytes()));met={x['week_ending_utc']:x for x in meta}
inputs['data/collection_25/first_parent_snapshot_manifest.json.gz']=sha((ROOT/'data/collection_25/first_parent_snapshot_manifest.json.gz').read_bytes())
def ancestor(a,b):
 rc=subprocess.run(['git','--git-dir='+str(GIT),'merge-base','--is-ancestor',a,b],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL).returncode
 assert rc in (0,1),(a,b,rc)
 return rc==0
matches=[];evidence=collections.defaultdict(set);commits=collections.defaultdict(set)
for s in sel:
 d=s['week_ending'];prior=str(D(d)-W)
 reach=ancestor(s['commit'],met[d]['source_commit']);prev=ancestor(s['commit'],met[prior]['source_commit'])
 s['reachable_current_snapshot']=reach;s['reachable_prior_snapshot']=prev
 s['exact_matches']=0;s['exact_reachable_matches']=0
 s['pair_json_valid']=s['parent'] in raw and s['commit'] in raw
 if not s['pair_json_valid']:continue
 a,b=raw[s['parent']],raw[s['commit']]
 for k in sorted(a.keys()&b.keys()):
  r=T.get((d,k))
  if not r or r['provider'] not in s['provider_scope'].split(';'):continue
  u,v=pair(a[k]),pair(b[k])
  if not exact(u,r) or not exact(v,r) or not same(u[2:],before(r)) or not same(v[2:],after(r)):continue
  s['exact_matches']+=1
  usable=reach and not prev
  if usable:
   s['exact_reachable_matches']+=1;evidence[d,k].add(s['review_class']);commits[d,k].add(s['commit'])
  matches.append({'week_ending':d,'model_key':k,'provider':r['provider'],'commit':s['commit'],'parent':s['parent'],'review_class':s['review_class'],'on_first_parent':s['on_first_parent'],'reachable_current_not_prior':usable,'exact_pairs':True})
# Inherited, exact source evidence and three official rate pairs.
old=read('data/collection_24/upstream_fix_matches.csv')
for r in old:
 k=(r['week_ending'],r['model_key']);t=T[k]
 assert same(before(t),(float(r['prior_input_usd_mtok']),float(r['prior_output_usd_mtok']))) and same(after(t),(float(r['current_input_usd_mtok']),float(r['current_output_usd_mtok'])))
 evidence[k].add('inherited_'+r['review_class']);commits[k].add(r['upstream_commit'])
for r in read('data/collection_25/novita_fix_pairs.csv'):
 k=(r['week_ending'],r['model_key']);assert k in T
 evidence[k].add('inherited_novita_fix');commits[k].add(r['fix_commit'])
official={}
for r in read('data/collection_26/official_tariff_transfer.csv'):
 assert r['first_parent_both_tariff_pairs_equal']=='True'
 official[r['catalog_interval_end_inclusive'],r['model_key']]=r['tariff_event_id']
# One additional independently dated official price statement matches the new
# DeepSeek cache-miss/output pair. Old price not reverified by this source.
key=('2025-02-09','deepseek/deepseek-chat')
# Some versions of the upstream catalog have only the prefixed alias changed.
assert key in T and same(after(T[key]),(.27,1.10))
official_after={key:'deepseek-v3-discount-end-20250208'}
# Cohere refresh uses new dated model IDs; unversioned aliases are not fixed SKU.
refresh={('2024-09-15','command-r'),('2024-09-15','command-r-plus')}
assert refresh<=T.keys()
# CP23 documented time-of-day regime change: source prices may represent a
# changed tier/usage mix, so keep these exact keys out of new fix masks.
regime={k for k,r in T.items() if k[0]=='2026-08-23' and r['provider']=='deepseek' and 'deepseek-v4-' in k[1]}
assert len(regime)==4
# Raw character-billing flags for Vertex Gemini 1.5. Source docs explicitly
# describe 1.5 as character-priced. Keep flags per date and avoid assuming
# equivalent token/character mix. Require exact raw positive character rates,
# or explicit Gemini 1.5 Vertex label even if field absent, as separate masks.
char={};known_char={};rawmeta=[]
for d in sorted(p):
 m=met[str(d)];b=gzip.decompress((FP/'raw'/(m['source_commit']+'.json.gz')).read_bytes());assert sha(b)==m['raw_sha256']
 z=json.loads(b);c=set();c2=set()
 for k in p[d]:
  name,provider,mode=k;v=z[name]
  if provider!='vertex_ai-language-models' or 'gemini-1.5' not in name.lower():continue
  c2.add(k)
  try:
   inp,out=float(v['input_cost_per_character']),float(v['output_cost_per_character'])
   ok=min(inp,out)>0 and all(map(math.isfinite,(inp,out)))
  except (ValueError,TypeError,KeyError):ok=False
  if ok:
   c.add(k)
   rawmeta.append({'date':str(d),'model_key':name,'provider':provider,'mode':mode,'input_usd_per_character':inp,'output_usd_per_character':out,'input_usd_per_token_field':v['input_cost_per_token'],'output_usd_per_token_field':v['output_cost_per_token'],'source_commit':m['source_commit']})
 char[d]=c;known_char[d]=c2
# Conservative masks: existing CP25 neutralization plus exact newly reviewed
# maintainer fixes only. Conversion/alias/retirement/revision evidence remain
# separate, never claimed to be pure corrections.
base_classes={'inherited_explicit_incorrect_pricing_fix','inherited_maintainer_pricing_fix','inherited_registry_audit_fix','inherited_maintainer_list_price_correction','inherited_novita_fix'}
B={k for k,v in evidence.items() if v&base_classes};assert len(B)==120
N={k for k,v in evidence.items() if v&{'explicit_wrong_price','maintainer_price_fix'} and k not in official and k not in official_after and k not in refresh and k not in regime}
new=N-B
for k,r in T.items():
 d=D(k[0]);kk=(r['model_key'],r['provider'],r['mode'])
 v=evidence[k];r.update(evidence_classes=';'.join(sorted(v)),source_commit_ids=';'.join(sorted(commits[k])),official_flat_pair_id=official.get(k,''),official_after_pair_id=official_after.get(k,''),revision_refresh_candidate=k in refresh,tariff_regime_context=k in regime,vertex_gemini15_character_basis=kk in known_char[d] or kk in known_char[d-W],both_character_fields_observed=kk in char[d] or kk in char[d-W],inherited_fix_neutralization=k in B,new_fix_neutralization=k in new,combined_fix_neutralization=k in (B|N))
 r['review_state']='official_full_pair' if k in official else 'official_after_pair_only' if k in official_after else 'version_refresh_candidate' if k in refresh else 'tariff_regime_context' if k in regime else 'source_fix_sensitivity' if k in (B|N) else 'character_basis_ambiguous' if r['vertex_gemini15_character_basis'] else 'other_source_context' if v else 'unreviewed'
# Index sensitivity. Denominator-neutralization vs exclusion are DIFFERENT.
# Exclusion only for Gemini 1.5 Vertex with confirmed character-billing model
# family. Remaining provider weights recomputed, then fix masks neutralized.
levels=collections.defaultdict(lambda:100.);weekly=[]
for d,(C,den) in sorted(denoms.items()):
 A,Z=p[d-W],p[d];v={k:relative(A[k],Z[k]) for k in C}
 def link(ks,mask):
  de=collections.Counter(k[1] for k in ks);assert len(ks)>=20 and len(de)>=3
  return sum((0. if (str(d),k[0]) in mask else v[k])/(len(de)*de[k[1]]) for k in sorted(ks))
 elig=C-(known_char[d]|known_char[d-W]);fchar=C-(char[d]|char[d-W])
 cases={'raw':(C,set()),'cp25_fixes':(C,B),'expanded_fixes':(C,B|N),'exclude_char_fields':(fchar,set()),'exclude_vertex_gemini15':(elig,set()),'exclude_vertex_gemini15_plus_fixes':(elig,B|N)}
 row={'week_ending':str(d),'matched_keys':len(C),'matched_provider_labels':len(den),'excluded_vertex_gemini15_keys':len(C-elig),'excluded_both_character_field_keys':len(C-fchar),'new_fix_keys':sum((str(d),k[0]) in new for k in C)}
 for name,(ks,mask) in cases.items():
  ret=link(ks,mask);levels[name]*=math.exp(ret/100);row[name+'_log_pp']=ret;row[name+'_index']=levels[name]
 weekly.append(clean(row))
# Concentration by provider label and exact group, across the full 130 links.
grp=collections.defaultdict(list)
for r in T.values():grp[r['week_ending'],r['provider']].append(r)
groups=[]
for (d,g),rr in sorted(grp.items()):
 abs_total=sum(abs(r['weighted_contribution_log_pp']) for r in rr)
 groups.append(clean({'week_ending':d,'provider':g,'changed_keys':len(rr),'net_log_pp':sum(r['weighted_contribution_log_pp'] for r in rr),'gross_abs_log_pp':abs_total,'gross_abs_with_source_or_official_context':sum(abs(r['weighted_contribution_log_pp']) for r in rr if r['review_state']!='unreviewed'),'gross_abs_unreviewed':sum(abs(r['weighted_contribution_log_pp']) for r in rr if r['review_state']=='unreviewed')}))
groups.sort(key=lambda x:(-x['gross_abs_unreviewed'],x['week_ending'],x['provider']))
out=[write('first_parent_repricing_ledger.csv.gz',[clean(r) for k,r in sorted(T.items())]),write('selected_commit_matches.csv',matches),write('vertex_character_fields.csv.gz',rawmeta),write('repricing_group_priority.csv',groups),write('billing_and_fix_sensitivity.csv',weekly)]
total=sum(abs(r['weighted_contribution_log_pp']) for r in T.values())
reviewed=sum(abs(r['weighted_contribution_log_pp']) for r in T.values() if r['review_state']!='unreviewed')
m={'scope':'All 712 positive stable-key pair changes; purposive source audit and pricing-basis sensitivity','selected_commits':sel,'raw_receipts':receipts,'transition_rows':len(T),'exact_candidate_matches':len(matches),'exact_reachable_unique_keys':len({(x['week_ending'],x['model_key']) for x in matches if x['reachable_current_not_prior']}),'new_fix_keys':len(new),'inherited_fix_keys':len(B),'combined_fix_keys':len(B|N),'character_field_rows':len(rawmeta),'review_state_counts':dict(collections.Counter(r['review_state'] for r in T.values())),'gross_abs_contribution_with_context_share':reviewed/total,'gross_abs_contribution_total_log_pp':total,'end_indices':dict(levels),'input_hashes':inputs,'outputs':out,'invalid_json_receipts':sum(r['status']!='valid_json' for r in receipts),'official_context':[{'url':'https://api-docs.deepseek.com/updates/','classification':'CP23 Aug 2026 time-of-day price regime change; four following-week V4 records excluded from new fix mask'},{'url':'https://docs.cloud.google.com/vertex-ai/generative-ai/docs/migrate','classification':'Gemini 1.5 character billing; do not assume fixed tokens-to-characters ratio'},{'url':'https://cloud.google.com/blog/products/ai-machine-learning/experimentation-to-production-with-gemini-and-vertex-ai?e=48754805','classification':'Gemini Pro 50% actual published Oct 7 2024; Flash earlier Aug 12; mixed with source conversion, no exact historical flat pairs'},{'url':'https://docs.cohere.com/changelog/command-gets-refreshed','classification':'Aug 30 2024 distinct new versions/prices; unversioned catalogue alias change not same revision'},{'url':'https://api-docs.deepseek.com/news/news1226/','classification':'Feb 8 2025 announced post-promotion cache-miss/output .27/1.10; after-pair match only'}],'limits':'Selected commits, not exhaustive commit attribution. Source fix may reflect stale tariff. Character basis exclusion is a measurement sensitivity, not reconstructed price; official docs reviewed online, not new archived bodies. Ancestor test uses pinned shallow graph, not actual historical push. Gross contribution is sum of absolute weighted key log contributions; contextual review is not full price-effective validation. No causal effect.'}
(OUT/'manifest.json').write_text(json.dumps(m,indent=2)+'\n')
print(json.dumps({k:v for k,v in m.items() if k not in ('selected_commits','raw_receipts','outputs','input_hashes','official_context')},indent=2))
for s in sel:
 if s['exact_matches']:print(s['commit'][:12],s['review_class'],s['exact_matches'],s['exact_reachable_matches'])
print('TOP REMAINING',groups[:5])
