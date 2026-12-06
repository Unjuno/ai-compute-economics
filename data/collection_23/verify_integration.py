"""Independent baseline and complete-enumeration checks; no network.
For quality source validation also pass the verified Zhu archive with --quality-zip.
"""
from pathlib import Path
import csv,gzip,io,json,hashlib,math,statistics as st,datetime as dt,collections,argparse
ROOT=Path(__file__).resolve().parents[2];OUT=Path(__file__).resolve().parent
pa=argparse.ArgumentParser();pa.add_argument('--quality-zip',type=Path);pa.add_argument('--weekly-cache',type=Path);args=pa.parse_args()
D=dt.date.fromisoformat;day=dt.timedelta(days=1);week=7*day
sha=lambda b:hashlib.sha256(b).hexdigest()
def read(n):
 b=(ROOT/n).read_bytes()
 if n.endswith('.gz'):b=gzip.decompress(b)
 return list(csv.DictReader(io.StringIO(b.decode('utf-8-sig'))))
def local(n):return read('data/collection_23/'+n)
def j(n):return json.loads((OUT/n).read_text())
def near(a,b,tol=2e-7):
 assert math.isclose(float(a),float(b),abs_tol=tol,rel_tol=1e-10),(a,b)
def shift(d,k,f):
 if f=='weekly':return d+k*week
 y,m=divmod(d.year*12+d.month-1+k,12);return dt.date(y,m+1,1)
for f in ['friday_manifest.json','decomposition_manifest.json','timing_manifest.json','quality_integration_manifest.json','tariff_integration_manifest.json']:
 m=j(f)
 for n,h in m.get('input_hashes',{}).items():assert sha((ROOT/n).read_bytes())==h,n
 for x in m['outputs']:
  p=OUT/x['file'];assert sha(p.read_bytes())==x['sha256'] and p.stat().st_size==x['bytes']
  if 'rows' in x:assert len(local(x['file']))==x['rows']
fr=j('friday_manifest.json')
history=read('data/collection_05/file_commit_history.csv.gz')
assert sha((ROOT/'data/collection_05/file_commit_history.csv.gz').read_bytes())==fr['history_sha256']
meta=json.loads(gzip.decompress((OUT/'friday_snapshot_manifest.json.gz').read_bytes()))
assert len(meta)==29
fields=['model_key','provider','mode','input_usd_per_million_tokens','output_usd_per_million_tokens','price_status']
def runs(rows,lo,hi):
 panel=collections.defaultdict(dict)
 for x in rows:
  a,b=D(x[lo]),D(x[hi])
  while a<=b:
   assert x['model_key'] not in panel[a];panel[a][x['model_key']]={k:x[k] for k in fields};a+=week
 return dict(sorted(panel.items()))
F=runs(local('friday_price_runs.csv.gz'),'first_friday','last_friday')
assert sum(map(len,F.values()))==77183
for d,x in zip(F,meta):
 assert str(d)==x['week_ending_utc'] and d.weekday()==4 and len(F[d])==x['rows']
 c=next(r for r in history if r['committer_at']<=x['cutoff_utc'])
 assert (c['sha'],c['committer_at'])==(x['source_commit'],x['catalog_commit_at'])
 s=io.StringIO(newline='');w=csv.DictWriter(s,fields,lineterminator='\n');w.writeheader();w.writerows(F[d][k] for k in sorted(F[d]));assert sha(s.getvalue().encode())==x['normalized_payload_sha256']
 lic=ROOT/'data/collection_05'/('litellm_license_'+x['license_sha256']+'.txt')
 assert sha(lic.read_bytes())==x['license_sha256']
 if args.weekly_cache:
  raw=gzip.decompress((args.weekly_cache/'raw'/(x['source_commit']+'.json.gz')).read_bytes())
  assert sha(raw)==x['raw_sha256']
W=runs([r for y in (2024,2025,2026) for r in read(f'data/collection_05/weekly_price_runs_{y}.csv.gz')],'first_week_ending','last_week_ending')
M=collections.defaultdict(dict)
for label in ('2024','2025','2026_H1','2026_H2'):
 for r in read(f'data/collection_03/litellm_monthly_prices_{label}.csv.gz'):
  d=shift(D(r['month']+'-01'),1,'monthly')-day
  assert r['model_key'] not in M[d];M[d][r['model_key']]={k:r[k] for k in fields}
assert [(len(p),sum(map(len,p.values()))) for p in (W,M,F)]==[(131,177805),(30,42712),(29,77183)]
panels={'weekly_sunday':W,'monthly_end':M,'weekly_friday':F}
def logvals(raw,a):
 return {(r['model_key'],r['provider'],r['mode']):math.log(a*float(r['input_usd_per_million_tokens'])+(1-a)*float(r['output_usd_per_million_tokens'])) for r in raw.values() if r['price_status']=='positive_listed' and float(r['input_usd_per_million_tokens'])>0 and float(r['output_usd_per_million_tokens'])>0}
def pb(vals,ks):
 b=collections.defaultdict(list)
 for k in ks:b[k[1]].append(vals[k])
 return st.fmean(st.fmean(v) for v in b.values())
rows=local('catalog_decomposition.csv.gz');assert len(rows)==863
by=collections.defaultdict(list)
for x in rows:by[x['frequency'],float(x['input_share'])].append(x)
for (freq,a),rr in by.items():
 p=panels[freq];ds=sorted(p);assert [D(x['catalog_date']) for x in rr]==ds
 chainp=chaink=100.
 v0=logvals(p[ds[0]],a);prev=v0
 for i,(d,x) in enumerate(zip(ds,rr)):
  v=logvals(p[d],a);K=set(v);J=set(prev);C=J&K
  near(x['all_key_geomean_usd_per_million'],math.exp(st.fmean(v.values())))
  near(x['all_provider_geomean_usd_per_million'],math.exp(pb(v,K)))
  near(x['all_key_index'],100*math.exp(st.fmean(v.values())-st.fmean(v0.values())))
  near(x['all_provider_index'],100*math.exp(pb(v,K)-pb(v0,set(v0))))
  assert int(x['positive_keys'])==len(K)
  if i:
   mp=pb({k:v[k]-prev[k] for k in C},C);mk=st.fmean(v[k]-prev[k] for k in C)
   chainp*=math.exp(mp);chaink*=math.exp(mk)
   assert int(x['matched_keys'])==len(C) and int(x['matched_provider_labels'])==len({k[1] for k in C})
   near(x['matched_key_log_pp'],100*mk);near(x['matched_provider_log_pp'],100*mp)
   near(x['log_change_all_key_pp'],100*(st.fmean(v.values())-st.fmean(prev.values())))
   near(x['log_change_all_provider_pp'],100*(pb(v,K)-pb(prev,J)))
   cv=st.fmean(v[c] for c in C);cu=st.fmean(prev[c] for c in C)
   ent=100*sum(v[k]-cv for k in K-J)/len(K)
   ext=100*sum(cu-prev[k] for k in J-K)/len(J)
   near(x['entry_key_log_pp'],ent);near(x['exit_key_log_pp'],ext)
   near(x['log_change_all_key_pp'],sum(float(x[k]) for k in ('matched_key_log_pp','entry_key_log_pp','exit_key_log_pp')))
   near(x['log_change_all_provider_pp'],sum(float(x[k]) for k in ('matched_provider_log_pp','entry_within_provider_log_pp','exit_within_provider_log_pp','provider_current_composition_log_pp','provider_prior_composition_log_pp')))
   assert sum(int(x[k]) for k in ('first_seen','reappeared','eligibility_in','metadata_in'))==len(K-C)
   assert sum(int(x[k]) for k in ('last_seen','temporary_absence','eligibility_out','metadata_out'))==len(J-C)
   near(x['entry_key_log_pp'],sum(float(x[k+'_key_log_pp']) for k in ('first_seen','reappeared','eligibility_in','metadata_in')))
   near(x['exit_key_log_pp'],sum(float(x[k+'_key_log_pp']) for k in ('last_seen','temporary_absence','eligibility_out','metadata_out')))
  near(x['matched_provider_index'],chainp);near(x['matched_key_index'],chaink);prev=v
# Verify change ledger exhaustively from exact source records, not just count.
L=local('weekly_key_transitions.csv.gz');assert len(L)==7804
lk={(x['interval_end_inclusive_catalog_date'],x['model_key']):x for x in L};assert len(lk)==len(L)
last={k:d for d,p in W.items() for k in p};seen=set(W[min(W)]);num=0
for a,b in zip(sorted(W),sorted(W)[1:]):
 for k in W[a].keys()|W[b].keys():
  u,v=W[a].get(k),W[b].get(k)
  def payload(r):return None if r is None else (r['provider'],r['mode'],float(r['input_usd_per_million_tokens']),float(r['output_usd_per_million_tokens']),r['price_status'])
  A,B=payload(u),payload(v)
  if A==B:continue
  num+=1;x=lk[str(b),k];assert x['interval_start_exclusive_catalog_date']==str(a)
  kind='catalog_first_seen' if u is None and k not in seen else 'catalog_reappeared' if u is None else 'catalog_last_seen_in_window' if v is None and last[k]<=a else 'catalog_temporary_absence' if v is None else 'provider_or_mode_metadata_changed' if A[:2]!=B[:2] else 'price_status_changed' if A[-1]!=B[-1] else 'same_key_tariff_changed'
  assert x['change_type']==kind
  for prefix,t in [('prior',A),('current',B)]:
   for key,pos in [('provider',0),('mode',1),('status',4)]:
    assert x[prefix+'_'+key]==(t[pos] if t else '')
   for key,pos in [('input_usd_mtok',2),('output_usd_mtok',3)]:
    if t:near(x[prefix+'_'+key],t[pos])
    else:assert not x[prefix+'_'+key]
 seen.update(W[b])
assert num==7804 and sum(x['positive_stable_key_repricing']=='True' for x in L)==670
# Source-level timing/price checks from frozen originals.
rawgpu={}
for x in read('analysis/full_results/gpu_h100_series.csv'):
 if x['vintage'] in ('historical','final'):rawgpu['gpu_economy_h100_'+x['source'],D(x['week_start'])]=float(x['index_base100'])
for x in read('data/collection_03/gpu_getdeploying_weekly.csv.gz'):
 if x['gpu_slug'] not in {'nvidia-a100','nvidia-h100','nvidia-h200','nvidia-b200','amd-mi300x'} or x['billing_type']!='ON_DEMAND' or x['reservation_months'] or not x['date']<'2026-11-30' or x['date']=='2026-07-27' or int(x['provider_count'])<3 or float(x['provider_median_price'])<=0:continue
 rawgpu['getdeploying_'+x['gpu_slug'],D(x['date'])]=float(x['provider_median_price'])
for x in read('data/collection_04/mittal_gpu_index_202406_202609.csv.gz'):
 if x['gpu']=='H100' and x['form_factor']=='SXM' and x['segment']!='community' and x['chain_link'] in ('base','matched'):rawgpu['mittal_h100_sxm_'+x['segment'],D(x['month']+'-01')]=float(x['chain_index_first_month_eq_100'])
for x in read('data/collection_19/realized_gpu_monthly.csv'):
 if x['partial_month_possible']=='False':rawgpu['huang_rented_offer_'+x['gpu_name'].lower().replace(' ','_'),D(x['calendar_month']+'-01')]=float(x['rental_usd_per_gpu_hour'])
P=local('source_period_panel.csv.gz');assert len(P)==595==len(rawgpu)
pg=collections.defaultdict(dict)
T={}
for x in rows:
 if float(x['input_share'])!=.75 or x['frequency']=='weekly_friday':continue
 d=D(x['catalog_date']);f='weekly' if x['frequency']=='weekly_sunday' else 'monthly';s=d-d.weekday()*day if f=='weekly' else d.replace(day=1)
 T[f,s]=x
for x in P:
 s,reg,d,f=x['gpu_source'],x['gpu_regime'],D(x['period_start']),x['frequency']
 assert d not in pg[s,reg];pg[s,reg][d]=x
 near(x['gpu_value'],rawgpu[s,d])
 assert x['token_catalog_date']==T[f,d]['catalog_date']
 if s.startswith('getdeploying'):
  assert d!=D('2026-07-27') and x['gpu_support_start_date']==str(d)
  if reg=='monday_single_capture':assert d<D('2026-07-27') and x['gpu_support_end_date']==x['gpu_nominal_date']==str(d)
  else:assert d>D('2026-07-27') and not x['gpu_nominal_date'] and x['gpu_support_end_date']==str(d+6*day)
assert len(pg)==21
E=read('data/collection_21/harmonized_event_register.csv.gz')
cal={f:collections.defaultdict(list) for f in ('weekly','monthly')}
for e in E:
 if e['broad_role']=='out_of_scope':continue
 d=D(e['event_date']);cal['weekly'][d-d.weekday()*day].append(e);cal['monthly'][d.replace(day=1)].append(e)
V=local('outside_event_period_windows.csv.gz');assert len(V)==1391
vs=set()
for x in V:
 s,reg,f=x['gpu_source'],x['gpu_regime'],x['frequency'];p=D(x['event_period_start']);h=int(x['horizon_periods_after_event_period'])
 a,b=shift(p,-1,f),shift(p,h,f);v=pg[s,reg]
 key=(s,reg,p,h);assert key not in vs;vs.add(key)
 assert str(a)==x['baseline_period_start'] and str(b)==x['target_period_start']
 path=[shift(a,i,f) for i in range(h+2)]
 assert all(d in v and (f,d) in T for d in path)
 assert D(x['token_baseline_catalog_date'])<p and D(x['token_target_catalog_date'])>=shift(p,1,f)
 es=cal[f][p];c=collections.Counter(e['broad_role'] for e in es)
 for col,role in [('open_records','open_weight_release'),('closed_records','closed_service_candidate'),('open_family_api_records','open_family_service'),('other_market_records','other_market')]:assert int(x[col])==c[role]
 o,cl=c['open_weight_release'],c['closed_service_candidate']
 group='mixed_open_closed' if o and cl else 'open_only_weight_class' if o else 'closed_only_weight_class' if cl else 'other_registered' if es else 'none_registered'
 assert group==x['group'] and set(filter(None,x['event_ids'].split(';')))=={e['event_id'] for e in es}
 assert int(x['later_registered_records'])==sum(len(cal[f][d]) for d in path[2:])
 near(x['gpu_change_pct'],100*(float(v[b]['gpu_value'])/float(v[a]['gpu_value'])-1))
 near(x['token_matched_change_pct'],100*(float(T[f,b]['matched_provider_index'])/float(T[f,a]['matched_provider_index'])-1))
 near(x['token_all_provider_change_pct'],100*(float(T[f,b]['all_provider_index'])/float(T[f,a]['all_provider_index'])-1))
 for col,source in [('token_matched_log_pp','matched_provider_log_pp'),('token_entry_within_provider_log_pp','entry_within_provider_log_pp'),('token_exit_within_provider_log_pp','exit_within_provider_log_pp')]:near(x[col],sum(float(T[f,d][source]) for d in path[1:]))
 near(x['token_provider_composition_log_pp'],sum(float(T[f,d]['provider_current_composition_log_pp'])+float(T[f,d]['provider_prior_composition_log_pp']) for d in path[1:]))
 near(x['token_all_provider_log_pp'],sum(float(x[k]) for k in ('token_matched_log_pp','token_entry_within_provider_log_pp','token_exit_within_provider_log_pp','token_provider_composition_log_pp')))
expected=set()
for (s,reg),v in pg.items():
 f=next(iter(v.values()))['frequency']
 for h in ((1,2,4) if f=='weekly' else (1,2)):
  for p in v:
   if all(d in v and (f,d) in T for d in [shift(p,i,f) for i in range(-1,h+1)]):expected.add((s,reg,p,h))
assert vs==expected
S=local('timing_comparison_summary.csv.gz')
for x in S:
 if x['specification']!='broad_75':continue
 a=[r for r in V if all(r[k]==x[k] for k in ('frequency','gpu_source','gpu_regime','horizon_periods_after_event_period','group'))]
 assert len(a)==int(x['n'])
 assert sum(int(r['later_registered_records'])>0 for r in a)==int(x['n_later_registered'])
 for c,k in [('median_gpu_change_pct','gpu_change_pct'),('median_token_matched_change_pct','token_matched_change_pct'),('median_token_all_provider_change_pct','token_all_provider_change_pct')]:
  if a:near(x[c],st.median(float(r[k]) for r in a))
  else:assert not x[c]
# Verify exact official matched pairs and timing; no proof of invoices.
tar=local('official_tariff_event_register.csv');assert len(tar)==6
for x in local('verified_tariff_catalog_matches.csv'):
 t=next(r for r in tar if r['tariff_event_id']==x['tariff_event_id'])
 r=lk[x['catalog_interval_end_inclusive'],x['model_key']]
 assert x['catalog_interval_start_exclusive']<t['effective_date']<=x['catalog_interval_end_inclusive']
 for k in ('prior_input_usd_mtok','current_input_usd_mtok','prior_output_usd_mtok','current_output_usd_mtok'):near(r[k],t[k])
assert len(local('verified_tariff_catalog_matches.csv'))==3
assert len(local('known_tariff_overlap_windows.csv.gz'))==224
q=j('quality_integration_manifest.json');Q=local('quality_index_monthly.csv.gz');qb={r['month']:r for r in Q if r['specification']=='strict_theta_3'}
assert len(qb)==19 and sum(int(x['n_canonical_observations']) for x in qb.values())==461
assert len(local('monthly_quality_gpu_panel.csv.gz'))==165
for x in local('monthly_quality_gpu_panel.csv.gz'):
 z=qb[x['month']]
 near(x['zhu_source_own_hedonic_index'],z['quality_adjusted_index_base100'])
 assert x['quality_sample_n']==z['n_canonical_observations']
 assert x['token_catalog_date']==T['monthly',D(x['month']+'-01')]['catalog_date']
bridge=local('quality_event_context_crosswalk.csv');assert len(bridge)==42 and len({x['event_id'] for x in bridge})==32
assert not any(x['event_month_in_quality_price_sample']=='True' for x in bridge)
candidates=local('quality_price_namespace_candidates.csv.gz');assert len(candidates)==134 and sum(x['same_two_sided_tariff']=='True' for x in candidates)==121
if args.quality_zip:
 import numpy as np,pyarrow.parquet as pq,zipfile
 z=zipfile.ZipFile(args.quality_zip);assert sha(args.quality_zip.read_bytes())==q['source_zip_sha256']
 for n,h in q['source_member_hashes'].items():assert sha(z.read('bundle/'+n))==h
 C=list(csv.DictReader(io.StringIO(z.read('bundle/data/panel/model_crosswalk.csv').decode())))
 pp=pq.read_table(io.BytesIO(z.read('bundle/data/panel/panel.parquet'))).to_pylist()
 mp=collections.defaultdict(set)
 for r in C:
  if r['tier']=='1' and r['method']=='exact_normalised' and r['panel_priced']=='True' and r['effort_variant_corrected']=='False' and not r['flags'] and all(r[k] for k in ('theta_model_id','panel_model_id','theta','se_theta','n_benchmarks_scored')):
   mp[r['panel_model_id'],r['panel_reasoning_effort']].add((r['theta_model_id'],float(r['theta']),float(r['se_theta']),int(r['n_benchmarks_scored'])))
 X0={}
 for r in pp:
  if not ('2025-01'<=r['month']<='2026-07' and r['price_flag']=='observed' and r['channel_role']=='primary' and r['channel']=='first_party' and r['reasoning_effort']=='default' and r['deprecated'] is not True and r['free_tier'] is not True and r['provider']!='artificial_analysis' and all(r[k] is not None and math.isfinite(r[k]) and r[k]>0 for k in ('price_input_per_mtok','price_output_per_mtok'))):continue
  a=mp.get((r['model_id'],r['reasoning_effort']),set())
  if len(a)!=1:continue
  mid,th,se,n=next(iter(a))
  if n<3:continue
  key=(r['month'],r['provider'],mid);assert key not in X0
  X0[key]=(th,r['price_input_per_mtok'],r['price_output_per_mtok'])
 assert len(X0)==461
 mo=sorted({k[0] for k in X0});providers=sorted({k[1] for k in X0})
 X=np.array([[1.,v[0]]+[int(k[0]==m) for m in mo[1:]]+[int(k[1]==p) for p in providers[1:]] for k,v in sorted(X0.items())]);Y=np.array([math.log(.75*v[1]+.25*v[2]) for k,v in sorted(X0.items())])
 # Independent normal-equations solve, well-conditioned baseline; compare all months.
 beta=np.linalg.solve(X.T@X,X.T@Y)
 near(beta[1],q['fit_results'][0]['theta_or_score_coefficient'])
 for i,m in enumerate(mo):near(qb[m]['quality_adjusted_index_base100'],100*math.exp(0 if i==0 else beta[i+1]))
 print('PASS: quality archive, exact strict selection and independent 19-month OLS recomputation')
print('PASS: manifests, 29 Friday normalized hashes, 863 decompositions, 7804 key transitions, 595 source periods, 1391 complete baseline windows, summaries, tariff and quality joins')
