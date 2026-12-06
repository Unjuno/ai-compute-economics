"""Independent audit of CP25 acquisition, price arithmetic and CP24-spec regressions.
Optional --cache verifies full graph and raw snapshot/commit receipts. NumPy only.
"""
import argparse,csv,gzip,io,json,hashlib,math,statistics as st,datetime as dt,collections
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[2];OUT=Path(__file__).resolve().parent
ap=argparse.ArgumentParser();ap.add_argument('--cache',type=Path);args=ap.parse_args()
D=dt.date.fromisoformat;W=dt.timedelta(days=7)
def sha(b):return hashlib.sha256(b).hexdigest()
def read(n):
 b=(ROOT/n).read_bytes()
 if n.endswith('.gz'):b=gzip.decompress(b)
 return list(csv.DictReader(io.StringIO(b.decode('utf-8-sig'))))
def loc(n):return read('data/collection_25/'+n)
def j(n):return json.loads((OUT/n).read_text())
def near(a,b,tol=3e-7):assert math.isclose(float(a),float(b),abs_tol=tol,rel_tol=1e-9),(a,b)
for name in ('acquisition_manifest.json','novita_fix_audit.json','comparison_manifest.json'):
 m=j(name)
 for n,h in m.get('input_hashes',{}).items():assert sha((ROOT/n).read_bytes())==h,n
 for x in m['outputs']:
  b=(OUT/x['file']).read_bytes();assert len(b)==x['bytes'] and sha(b)==x['sha256']
  if x['file'].endswith('.json.gz'):assert len(json.loads(gzip.decompress(b)))==x['rows']
  else:assert len(loc(x['file']))==x['rows']
mf=j('acquisition_manifest.json');m=j('comparison_manifest.json');nov=j('novita_fix_audit.json')
OLD=json.loads(gzip.decompress((ROOT/'data/collection_05/weekly_snapshot_manifest.json.gz').read_bytes()))
assert sha((ROOT/'data/collection_05/weekly_snapshot_manifest.json.gz').read_bytes())==mf['legacy_snapshot_manifest_sha256']
NEW=json.loads(gzip.decompress((OUT/'first_parent_snapshot_manifest.json.gz').read_bytes()))
C=loc('first_parent_cutoff_boundaries.csv')
assert len(OLD)==len(NEW)==len(C)==131
graph=None
if args.cache:
 graph=(args.cache/'first_parent_graph.txt').read_bytes();assert sha(graph)==mf['first_parent_graph_sha256']
 graph=[x.split() for x in graph.decode().splitlines()];assert len(graph)==mf['graph_rows']==20546 and graph[0][0]==mf['pinned_head']
 assert all(a[2]==b[0] and int(a[1])>=int(b[1]) for a,b in zip(graph,graph[1:]))
 fpg={x[0] for x in graph}
 for r in nov['selected_commits']:
  v=next(x for x in graph if x[0]==r['commit']);assert v[2]==r['parent'] and dt.datetime.fromisoformat(r['committer_utc']).timestamp()==int(v[1])
 for r in nov['raw_receipts']:
  b=gzip.decompress((args.cache/'commit_review'/(r['commit']+'.json.gz')).read_bytes());assert len(b)==r['bytes'] and sha(b)==r['sha256']
for a,b,c in zip(OLD,NEW,C):
 assert a['week_ending_utc']==b['week_ending_utc']==c['week_ending']
 assert a['source_commit']==b['legacy_source_commit'] and a['normalized_payload_sha256']==b['legacy_payload_sha256']
 assert b['cutoff_utc']==a['cutoff_utc']==c['cutoff_utc']
 assert b['source_commit']==c['selected_commit']
 cutoff=dt.datetime.fromisoformat(c['cutoff_utc'].replace('Z','+00:00')).timestamp()
 assert int(c['selected_commit_epoch_utc'])<=cutoff<int(c['next_newer_epoch_utc'])
 assert dt.datetime.fromisoformat(b['catalog_commit_at'].replace('Z','+00:00')).timestamp()==int(c['selected_commit_epoch_utc'])
 if graph:
  i=int(c['selected_graph_row'])-1;assert graph[i][0]==b['source_commit'] and graph[i-1][0]==c['next_newer_first_parent_commit']
  assert next(x for x in graph if int(x[1])<=cutoff)[0]==b['source_commit']
  assert b['legacy_commit_on_first_parent']==(a['source_commit'] in fpg)
 if args.cache:
  p=args.cache/'raw'/(b['source_commit']+'.json.gz');assert sha(gzip.decompress(p.read_bytes()))==b['raw_sha256']
  assert sha((args.cache/'raw'/(b['source_commit']+'.LICENSE')).read_bytes())==b['license_sha256']
 assert sha((ROOT/'data/collection_05'/('litellm_license_'+b['license_sha256']+'.txt')).read_bytes())==b['license_sha256']
FIELDS=['model_key','provider','mode','input_usd_per_million_tokens','output_usd_per_million_tokens','price_status']
def panel(files,metas):
 ds=[r['week_ending_utc'] for r in metas];pos={d:i for i,d in enumerate(ds)};p=[{} for d in ds]
 for f in files:
  for r in read(f):
   a,b=pos[r['first_week_ending']],pos[r['last_week_ending']];assert a<=b
   for i in range(a,b+1):
    assert r['model_key'] not in p[i]
    p[i][r['model_key']]={k:r[k] for k in FIELDS}
 for a,b in zip(p,metas):
  s=io.StringIO(newline='');w=csv.DictWriter(s,FIELDS,lineterminator='\n');w.writeheader();w.writerows(a[k] for k in sorted(a))
  assert len(a)==b['rows'] and sha(s.getvalue().encode())==b['normalized_payload_sha256']
 return dict(zip(map(D,ds),p))
A=panel([f'data/collection_05/weekly_price_runs_{y}.csv.gz' for y in (2024,2025,2026)],OLD)
B=panel([f'data/collection_25/first_parent_price_runs_{y}.csv.gz' for y in (2024,2025,2026)],NEW)
assert sum(map(len,A.values()))==177805 and sum(map(len,B.values()))==177457
ds=list(A);assert ds==list(B)
dif=loc('snapshot_key_differences.csv.gz');dx={(D(x['week_ending']),x['model_key']):x for x in dif};assert len(dx)==535
cmp=loc('weekly_snapshot_comparison.csv');assert len(cmp)==131
seen=set()
for d,x in zip(ds,cmp):
 assert str(d)==x['week_ending'] and int(x['legacy_rows'])==len(A[d]) and int(x['first_parent_rows'])==len(B[d])
 assert (x['same_payload']=='True')==(A[d]==B[d])
 counts=collections.Counter()
 for k in A[d].keys()|B[d].keys():
  a,b=A[d].get(k),B[d].get(k)
  if a==b:continue
  r=dx[d,k];seen.add((d,k));kind='legacy_only' if b is None else 'first_parent_only' if a is None else 'metadata_different' if (a['provider'],a['mode'])!=(b['provider'],b['mode']) else 'status_different' if a['price_status']!=b['price_status'] else 'tariffs_different'
  assert kind==r['difference_kind'];counts[kind]+=1
  for h,v in [('legacy',a),('first_parent',b)]:
   for f in FIELDS[1:]:assert r[h+'_'+f]==(v[f] if v else '')
 for k in ('legacy_only','first_parent_only','metadata_different','status_different','tariffs_different'):assert int(x[k])==counts[k]
assert seen==set(dx) and sum(x['same_payload']=='True' for x in cmp)==117
review=loc('fix_mask_transfer.csv');assert len(review)==53
orig={(r['week_ending'],r['model_key'],r['upstream_commit']):r for r in read('data/collection_24/upstream_fix_matches.csv')}
def pair_matches(v,r,side):
 if v is None or v['provider']!=r['provider'] or v['mode']!=r['mode'] or v['price_status']!='positive_listed':return False
 return all(math.isclose(float(v[f+'_usd_per_million_tokens']),float(r[side+'_'+f+'_usd_mtok']),rel_tol=1e-10,abs_tol=1e-10) for f in ('input','output'))
groups=collections.defaultdict(set)
for r in review:
 x=orig[r['week_ending'],r['model_key'],r['upstream_commit']];d=D(r['week_ending']);k=r['model_key']
 ok=pair_matches(B[d-W].get(k),x,'prior') and pair_matches(B[d].get(k),x,'current');assert (r['both_weekly_endpoint_tariffs_match_first_parent']=='True')==ok
 if ok:groups[d,k].add(x['review_class'])
N={k for k,v in groups.items() if 'explicit_incorrect_pricing_fix' in v}
Q={k for k,v in groups.items() if v&{'explicit_incorrect_pricing_fix','maintainer_pricing_fix','registry_audit_fix','maintainer_list_price_correction'}}
nv=loc('novita_fix_pairs.csv');assert len(nv)==77
V=set()
if args.cache:
 raw={r['commit']:json.loads(gzip.decompress((args.cache/'commit_review'/(r['commit']+'.json.gz')).read_bytes())) for r in nov['raw_receipts']}
for r in nv:
 d=D(r['week_ending']);k=r['model_key']
 assert pair_matches(B[d-W].get(k),r,'prior') and pair_matches(B[d].get(k),r,'current')
 assert r['both_weekly_endpoint_pairs_exact']=='True';V.add((d,k))
 for f in ('input','output'):
  near(float(r['prior_'+f+'_usd_mtok'])/float(r['current_'+f+'_usd_mtok']),r['prior_over_current_'+f],1e-6)
 if args.cache:
  for side,commit in [('prior',nov['selected_commits'][1]['parent']),('current',nov['selected_commits'][1]['commit'])]:
   x=raw[commit][k];assert x['litellm_provider']=='novita' and x['mode']==r['mode']
   for f in ('input','output'):near(float(x[f+'_cost_per_token'])*1e6,r[side+'_'+f+'_usd_mtok'],1e-7)
assert len(N)==24 and len(Q)==43 and len(V)==77 and len(Q|V)==120
assert sum(r['both_sides_factor_10000']=='True' for r in nv)==16
# Recompute every index link directly from normalized input and exact weights.
def vals(p,mix):
 return {(k,x['provider'],x['mode']):math.log(mix*float(x['input_usd_per_million_tokens'])+(1-mix)*float(x['output_usd_per_million_tokens'])) for k,x in p.items() if x['price_status']=='positive_listed' and float(x['input_usd_per_million_tokens'])>0 and float(x['output_usd_per_million_tokens'])>0}
def balanced(v,ks):
 den=collections.Counter(k[1] for k in ks);return sum(v[k]/den[k[1]] for k in ks)/len(den)
rows=loc('history_price_indices.csv.gz');assert len(rows)==1048
lookup={(r['history'],float(r['input_share']),D(r['week_ending'])):r for r in rows};assert len(lookup)==1048
for h,p in [('legacy_path',A),('first_parent',B)]:
 for mix in (0.,.5,.75,1.):
  v0=vals(p[ds[0]],mix);basep=balanced(v0,set(v0));basek=st.fmean(v0.values())
  cum=collections.Counter();u=v0
  for i,d in enumerate(ds):
   v=vals(p[d],mix);J,K=set(u),set(v);C=J&K;r=lookup[h,mix,d]
   assert int(r['positive_keys'])==len(K)
   near(r['dynamic_key_index'],100*math.exp(st.fmean(v.values())-basek))
   near(r['dynamic_provider_index'],100*math.exp(balanced(v,K)-basep))
   if i:
    den=collections.Counter(k[1] for k in C);x={k:100*(v[k]-u[k]) for k in C};assert int(r['matched_keys'])==len(C) and int(r['matched_provider_labels'])==len(den)
    weights={k:x[k]/(len(den)*den[k[1]]) for k in C}
    mp=sum(weights.values());mk=st.fmean(x.values());cum['mp']+=mp;cum['mk']+=mk
    near(r['matched_provider_log_pp'],mp);near(r['matched_key_log_pp'],mk)
    near(r['dynamic_provider_log_pp'],100*(balanced(v,K)-balanced(u,J)))
    near(r['dynamic_key_log_pp'],100*(st.fmean(v.values())-st.fmean(u.values())))
    near(r['dynamic_provider_log_pp'],sum(float(r[k]) for k in ('matched_provider_log_pp','entry_within_provider_log_pp','exit_within_provider_log_pp','provider_composition_log_pp')))
    if h=='first_parent' and mix==.75:
     for label,mask in [('explicit',N),('broader',Q),('novita',V),('combined',Q|V)]:
      z=sum(x for k,x in weights.items() if (d,k[0]) not in mask);near(r['neutralized_'+label+'_log_pp'],z);cum[label]+=z;near(r['neutralized_'+label+'_index'],100*math.exp(cum[label]/100))
   near(r['matched_provider_index'],100*math.exp(cum['mp']/100));near(r['matched_key_index'],100*math.exp(cum['mk']/100));u=v
# Recompute all fits with a different solver and calendar kernel.
P={D(r['week_ending']):r for r in read('data/collection_24/weekly_exposure_panel.csv.gz')}
m24=json.loads((ROOT/'data/collection_24/manifest.json').read_text());sp={x['name']:x for x in m24['specifications']}
def q(d):return f'{d.year}-Q{(d.month-1)//3+1}'
def outcome(h,d,o):
 r=lookup[h,.75,d]
 if o=='matched_provider':return float(r['matched_provider_log_pp'])
 if o=='dynamic_provider':return float(r['dynamic_provider_log_pp'])
 if h=='legacy_path':return float(P[d][o+'_return_log_pp'])
 suffix={'matched_neutralized_explicit':'explicit','matched_neutralized_broad':'broader','matched_neutralized_novita':'novita','matched_neutralized_combined':'combined'}[o]
 return float(r['neutralized_'+suffix+'_log_pp'])
def calculate(h,sample,spec,o):
 limits=m24['sample_ranges'][sample];dates=[d for d in ds if D(limits[0])<=d<=D(limits[1])]
 if spec['exclude_tariff']:dates=[d for d in dates if not any(int(P[d-i*W]['known_tariff_record_count']) for i in range(5))]
 qs=sorted({q(d) for d in dates});names=['intercept']+(['time'] if spec['time']=='linear' else ['q_'+x for x in qs[1:]])
 for c in ('open','closed'):names += [f'{c}_lag{i}' for i in spec['lags']]+[f'{c}_lead{i}' for i in spec['leads']]
 names+=['aux_current','aux_prior4']+(['lagged_outcome'] if spec['ar1'] else [])
 xx=[];yy=[]
 for d in dates:
  def count(d,k):
   v=int(P[d][spec['exposure']+'_'+k+'_org_days']);return int(v>0) if spec['binary'] else v
  row=[1.,(d-ds[0]).days/365.25] if spec['time']=='linear' else [1.]+[int(q(d)==x) for x in qs[1:]]
  for c in ('open','closed'):row += [count(d-i*W,c) for i in spec['lags']]+[count(d+i*W,c) for i in spec['leads']]
  row += [count(d,'aux'),sum(count(d-i*W,'aux') for i in range(1,5))]
  if spec['ar1']:row+=[outcome(h,d-W,o)]
  xx.append(row);yy.append(outcome(h,d,o))
 X=np.asarray(xx,float);y=np.asarray(yy,float);n,k=X.shape
 U,R=np.linalg.qr(X,mode='reduced');beta=np.linalg.solve(R,U.T@y);e=y-X@beta;Ri=np.linalg.solve(R,np.eye(k));bread=Ri@Ri.T;z=X*e[:,None]
 t=np.array([int((d-dates[0]).days//7) for d in dates]);dist=abs(t[:,None]-t[None,:]);cov={}
 for lag in (4,8):
  kern=np.maximum(0,1-dist/(lag+1));cov[lag]=n/(n-k)*bread@z.T@kern@z@bread
 a=np.array([x in [f'open_lag{i}' for i in spec['lags']] for x in names],float);b=np.array([x in [f'closed_lag{i}' for i in spec['lags']] for x in names],float);v=a-b
 return n,float(a@beta),float(b@beta),float(v@beta),math.sqrt(max(0,float(v@cov[4]@v))),math.sqrt(max(0,float(v@cov[8]@v)))
fits=loc('lag_history_sensitivity.csv');assert len(fits)==80
for r in fits:
 for h in ('legacy_path','first_parent'):
  p='legacy' if h=='legacy_path' else h;n,a,b,c,d,e=calculate(h,r['sample'],sp[r['specification']],r['outcome'])
  assert int(r['n_weeks'])==n
  for k,v in [('open_log_pp',a),('closed_log_pp',b),('open_minus_closed_log_pp',c),('difference_hac4_se',d),('difference_hac8_se',e)]:near(r[p+'_'+k],v)
for r in loc('lag_novita_sensitivity.csv'):
 n,a,b,c,d,e=calculate('first_parent',r['sample'],sp[r['specification']],r['outcome']);assert int(r['n_weeks'])==n
 for k,v in [('open_log_pp',a),('closed_log_pp',b),('open_minus_closed_log_pp',c),('difference_hac4_se',d),('difference_hac8_se',e)]:near(r[k],v)
assert len(loc('lag_novita_sensitivity.csv'))==40
print('PASS: 131 first-parent snapshot hashes and cutoff boundaries; 535 exact differences; 53 inherited and 77 new fix pairs; 1048 index rows; 80 paired and 40 additional lag fits (QR/HAC4/8)')
if args.cache:print('PASS: full 20546-row first-parent graph and all raw snapshot/selected commit hashes')
