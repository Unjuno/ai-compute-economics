"""Independent checks for CP27 inventory, evidence flags, index and regression.
Optional cache-root verifies raw source and commit graph evidence. NumPy 2.2.6.
"""
import csv,gzip,io,json,hashlib,collections,datetime as dt,math,statistics as st,argparse,subprocess
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[2];OUT=Path(__file__).resolve().parent
ap=argparse.ArgumentParser();ap.add_argument('--cache-root',type=Path);args=ap.parse_args()
D=dt.date.fromisoformat;W=dt.timedelta(days=7)
sha=lambda b:hashlib.sha256(b).hexdigest()
def read(n):
 b=(ROOT/n).read_bytes()
 if n.endswith('.gz'):b=gzip.decompress(b)
 return list(csv.DictReader(io.StringIO(b.decode())))
def loc(n):return read('data/collection_27/'+n)
def near(a,b,tol=4e-7):assert math.isclose(float(a),float(b),abs_tol=tol,rel_tol=1e-9),(a,b)
def j(n):return json.loads((OUT/n).read_text())
def yes(v):return v=='True'
m=j('manifest.json');pm=j('provider_sensitivity_manifest.json')
for a in (m,pm):
 for f,h in a['input_hashes'].items():assert sha((ROOT/f).read_bytes())==h,f
 for x in a['outputs']:
  b=(OUT/x['file']).read_bytes();assert len(b)==x['bytes'] and sha(b)==x['sha256'];assert len(loc(x['file']))==x['rows']
p=collections.defaultdict(dict)
for y in (2024,2025,2026):
 for r in read(f'data/collection_25/first_parent_price_runs_{y}.csv.gz'):
  if r['price_status']!='positive_listed':continue
  d,e=D(r['first_week_ending']),D(r['last_week_ending']);k=(r['model_key'],r['provider'],r['mode'])
  v=(float(r['input_usd_per_million_tokens']),float(r['output_usd_per_million_tokens']))
  while d<=e:
   assert k not in p[d];p[d][k]=v;d+=W
assert len(p)==131
rows=loc('first_parent_repricing_ledger.csv.gz');T={(r['week_ending'],r['model_key']):r for r in rows};assert len(rows)==len(T)==712
old=read('data/collection_24/upstream_fix_matches.csv')
oldmask={(r['week_ending'],r['model_key']) for r in old if r['review_class'] in ('explicit_incorrect_pricing_fix','maintainer_pricing_fix','registry_audit_fix','maintainer_list_price_correction')}
oldmask|={(r['week_ending'],r['model_key']) for r in read('data/collection_25/novita_fix_pairs.csv')}
assert len(oldmask)==120
src=loc('selected_commit_matches.csv');assert len(src)==99
S={r['commit']:r for r in m['selected_commits']};assert len(S)==36
srcset=collections.defaultdict(set)
for r in src:
 s=S[r['commit']];assert r['parent']==s['parent'] and r['review_class']==s['review_class'] and r['provider'] in s['provider_scope'].split(';')
 assert yes(r['reachable_current_not_prior'])==(s['reachable_current_snapshot'] and not s['reachable_prior_snapshot'])
 assert r['week_ending']==s['week_ending'] and (r['week_ending'],r['model_key']) in T
 if yes(r['reachable_current_not_prior']):srcset[r['week_ending'],r['model_key']].add(r['review_class'])
assert len(srcset)==74
receipt={r['commit']:r for r in m['raw_receipts']};assert len(receipt)==66 and sum(x['status']=='invalid_json' for x in receipt.values())==4
if args.cache_root:
 cache=args.cache_root/'repricing_audit_cache';fp=args.cache_root/'upstream_first_parent_cache'
 meta=json.loads(gzip.decompress((ROOT/'data/collection_25/first_parent_snapshot_manifest.json.gz').read_bytes()))
 met={x['week_ending_utc']:x for x in meta}
 raw={}
 for id,r in receipt.items():
  b=gzip.decompress((cache/(id+'.json.gz')).read_bytes());assert len(b)==r['bytes'] and sha(b)==r['raw_sha256']
  try:raw[id]=json.loads(b);assert isinstance(raw[id],dict)
  except (ValueError,AssertionError):assert r['status']=='invalid_json'
  else:assert r['status']=='valid_json'
 def ancestor(a,b):
  rc=subprocess.run(['git','--git-dir='+str(fp/'graph.git'),'merge-base','--is-ancestor',a,b],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL).returncode
  assert rc in (0,1);return rc==0
 for id,s in S.items():
  d=s['week_ending'];prior=str(D(d)-W)
  assert s['reachable_current_snapshot']==ancestor(id,met[d]['source_commit'])
  assert s['reachable_prior_snapshot']==ancestor(id,met[prior]['source_commit'])
  assert s['pair_json_valid']==(id in raw and s['parent'] in raw)
 for r in src:
  t=T[r['week_ending'],r['model_key']]
  for side,id in [('prior',r['parent']),('current',r['commit'])]:
   v=raw[id][r['model_key']];assert v['litellm_provider']==r['provider'] and v['mode']==t['mode']
   for k in ('input','output'):near(float(v[k+'_cost_per_token'])*1e6,t[side+'_'+k+'_usd_mtok'],1e-8)
char=collections.defaultdict(set)
for r in loc('vertex_character_fields.csv.gz'):
 k=(r['model_key'],r['provider'],r['mode']);d=D(r['date']);assert k in p[d] and r['provider']=='vertex_ai-language-models' and 'gemini-1.5' in k[0].lower()
 char[d].add(k)
 assert float(r['input_usd_per_character'])>0 and float(r['output_usd_per_character'])>0
 for i,k2 in enumerate(('input','output')):near(float(r[k2+'_usd_per_token_field'])*1e6,p[d][k][i],1e-8)
assert sum(map(len,char.values()))==950
if args.cache_root:
 actual=collections.defaultdict(set)
 for d in p:
  m0=met[str(d)];b=gzip.decompress((fp/'raw'/(m0['source_commit']+'.json.gz')).read_bytes());assert sha(b)==m0['raw_sha256'];z=json.loads(b)
  for k in p[d]:
   if k[1]!='vertex_ai-language-models' or 'gemini-1.5' not in k[0].lower():continue
   v=z[k[0]]
   try:ok=all(math.isfinite(float(v[x])) and float(v[x])>0 for x in ('input_cost_per_character','output_cost_per_character'))
   except (KeyError,ValueError,TypeError):ok=False
   if ok:actual[d].add(k)
 assert {k:v for k,v in actual.items() if v}=={k:v for k,v in char.items() if v}
# All 712 key changes and evidence classification, with contribution weights.
full=collections.defaultdict(dict);seen=set();newmask=set()
def is_vertex(k):return k[1]=='vertex_ai-language-models' and 'gemini-1.5' in k[0].lower()
for a,b in zip(sorted(p),sorted(p)[1:]):
 A,B=p[a],p[b];C=A.keys()&B.keys();n=collections.Counter(k[1] for k in C)
 for k in C:
  x,y=A[k],B[k];z=100*math.log((.75*y[0]+.25*y[1])/(.75*x[0]+.25*x[1]))
  full[str(b)][k]=z
  if x==y:continue
  key=(str(b),k[0]);r=T[key];seen.add(key)
  assert r['provider']==k[1] and r['mode']==k[2]
  for i,f in enumerate(('input','output')):near(r['prior_'+f+'_usd_mtok'],x[i]);near(r['current_'+f+'_usd_mtok'],y[i])
  near(r['blend75_log_pp'],z);near(r['weighted_contribution_log_pp'],z/(len(n)*n[k[1]]))
  assert int(r['matched_keys_in_provider'])==n[k[1]] and int(r['matched_provider_labels'])==len(n)
  assert yes(r['vertex_gemini15_character_basis'])==is_vertex(k)
  assert yes(r['both_character_fields_observed'])==(k in char[a] or k in char[b])
  assert yes(r['inherited_fix_neutralization'])==(key in oldmask)
  candidate=bool(srcset[key]&{'explicit_wrong_price','maintainer_price_fix'})
  exclude=bool(r['official_flat_pair_id'] or r['official_after_pair_id'] or yes(r['revision_refresh_candidate']) or yes(r['tariff_regime_context']))
  good=candidate and not exclude and key not in oldmask
  assert yes(r['new_fix_neutralization'])==good
  if good:newmask.add(key)
  assert yes(r['combined_fix_neutralization'])==(good or key in oldmask)
assert seen==set(T) and len(newmask)==21 and len(oldmask|newmask)==141
assert sum(bool(r['official_flat_pair_id']) for r in rows)==3
assert sum(bool(r['official_after_pair_id']) for r in rows)==1
assert sum(yes(r['revision_refresh_candidate']) for r in rows)==2 and sum(yes(r['tariff_regime_context']) for r in rows)==4
total=sum(abs(float(r['weighted_contribution_log_pp'])) for r in rows)
near(m['gross_abs_contribution_total_log_pp'],total)
near(m['gross_abs_contribution_with_context_share'],sum(abs(float(r['weighted_contribution_log_pp'])) for r in rows if r['review_state']!='unreviewed')/total)
assert dict(collections.Counter(r['review_state'] for r in rows))==m['review_state_counts']
def link(d,ex=set(),fix=set(),exclude_vertex=False,exclude_fields=False):
 z=full[d];date=D(d);keep=[k for k in z if k[1] not in ex and not(exclude_vertex and is_vertex(k)) and not(exclude_fields and (k in char[date] or k in char[date-W]))]
 den=collections.Counter(k[1] for k in keep);assert len(den)>=3
 return sum((0 if (d,k[0]) in fix else z[k])/(len(den)*den[k[1]]) for k in keep)
cases={'raw':(set(),False,False),'cp25_fixes':(oldmask,False,False),'expanded_fixes':(oldmask|newmask,False,False),'exclude_char_fields':(set(),False,True),'exclude_vertex_gemini15':(set(),True,False),'exclude_vertex_gemini15_plus_fixes':(oldmask|newmask,True,False)}
cumulative=collections.Counter();rets=collections.defaultdict(dict)
for r in loc('billing_and_fix_sensitivity.csv'):
 d=r['week_ending']
 for name,(fix,ex,ef) in cases.items():
  a=link(d,fix=fix,exclude_vertex=ex,exclude_fields=ef);cumulative[name]+=a;rets[name][d]=a
  near(r[name+'_log_pp'],a);near(r[name+'_index'],100*math.exp(cumulative[name]/100))
design=read('data/collection_24/baseline_design.csv.gz');X={}
for sample in ('common_h100','all_token'):
 a=[x for x in design if x['sample']==sample and x['outcome']=='matched_provider'];names=[k for k in a[0] if k not in ('sample','outcome','week_ending','outcome_log_pp')]
 ds=[x['week_ending'] for x in a];mat=np.array([[float(x[k]) for k in names] for x in a]);X[sample]=ds,mat,names
def fit(y,sample):
 ds,x,names=X[sample];v=np.array([y[d] for d in ds]);q,r=np.linalg.qr(x,mode='reduced');b=np.linalg.solve(r,q.T@v);e=v-x@b;n,k=x.shape
 ri=np.linalg.solve(r,np.eye(k));bread=ri@ri.T;z=x*e[:,None];tt=np.array([(D(d)-D(ds[0])).days//7 for d in ds]);kernel=np.maximum(0,1-abs(tt[:,None]-tt[None,:])/5)
 cov=n/(n-k)*bread@z.T@kernel@z@bread
 a=np.array([k.startswith('open_lag') for k in names],float);c=np.array([k.startswith('closed_lag') for k in names],float);w=a-c
 return float(a@b),float(c@b),float(w@b),math.sqrt(max(0,float(w@cov@w)))
def checkfit(r,y):
 for k,v in zip(('open_log_pp','closed_log_pp','open_minus_closed_log_pp','difference_hac4_se'),fit(y,r['sample'])):near(r[k],v)
for r in loc('billing_lag_sensitivity.csv'):
 y=rets[r['sensitivity']];near(r['end_index'],100*math.exp(sum(y.values())/100));checkfit(r,y)
rr=loc('provider_exclusion_sensitivity.csv.gz');assert len(rr)==460
cached={}
for r in rr:
 ex=set(filter(None,r['excluded_provider_labels'].split(';')));mode=r['price_mode'];key=(frozenset(ex),mode)
 if key not in cached:cached[key]={d:link(d,ex=ex,fix=oldmask|newmask if mode=='expanded_fixes' else set()) for d in full}
 y=cached[key];near(r['end_index'],100*math.exp(sum(y.values())/100));checkfit(r,y)
 assert int(r['affected_links'])==sum(any(k[1] in ex for k in v) for v in full.values())
assert len({r['exclusion_name'] for r in rr if r['exclusion_kind']=='leave_one_label_out'})==110
print('PASS: 712 complete positive pair changes; 141 selected fix masks; 950 character-field observations; 130 sensitivity links; 460 exclusion fits and 12 billing fits independently recomputed by QR/HAC4')
if args.cache_root:print('PASS: 66 source receipts including four invalid JSONs; 99 exact selected commit pair matches and pinned-graph reachability')
