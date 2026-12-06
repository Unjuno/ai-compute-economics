"""Verify CP28 frozen input/outputs and timing regressions independently.
Optional --cache-root checks retrieved source bytes and actual graph ancestry.
"""
import csv,gzip,io,json,hashlib,math,statistics as st,datetime as dt,collections,argparse,subprocess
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
def loc(n):return read('data/collection_28/'+n)
def j(n):return json.loads((OUT/n).read_text())
def near(a,b,tol=4e-7):assert math.isclose(float(a),float(b),abs_tol=tol,rel_tol=1e-9),(a,b)
def yes(x):return x=='True'
def key(r):return r['week_ending'],r['model_key']
def pair(r):return float(r['input_per_million_tokens']),float(r['output_per_million_tokens'])
def rel(r,x):
 if not x:return ''
 for s,label in [('prior','prior_pair'),('current','current_pair')]:
  if all(math.isclose(v,float(r[s+'_'+f+'_usd_mtok']),abs_tol=1e-9,rel_tol=1e-9) for v,f in zip(pair(x),('input','output'))):return label
 return 'neither_pair'
c,a,m=[j(x) for x in ('commit_audit.json','archive_audit.json','timing_analysis_manifest.json')]
for z in (c,a,m):
 for n,h in z.get('inputs',z.get('input_hashes',{})).items():assert sha((ROOT/n).read_bytes())==h,n
 for f in z['outputs']:
  b=(OUT/f['file']).read_bytes();assert sha(b)==f['sha256'] and len(b)==f['bytes'] and len(loc(f['file']))==f['rows']
old={key(x):x for x in read('data/collection_27/first_parent_repricing_ledger.csv.gz')}
new={key(x):x for x in loc('extended_repricing_ledger.csv.gz')};ar={key(x):x for x in loc('archive_reconciliation.csv.gz')}
assert len(old)==len(new)==len(ar)==712 and set(old)==set(new)==set(ar)
for k,r in old.items():assert all(new[k][f]==v for f,v in r.items())
selected={x['commit']:x for x in c['selected_commits']};assert len(selected)==33
receipts={r['commit']:r for r in c['raw_receipts']};assert len(receipts)==62 and all(r['status']=='valid_json' for r in receipts.values())
C=loc('additional_commit_matches.csv');assert len(C)==126
sources=collections.defaultdict(set);ids=collections.defaultdict(set)
for r in C:
 s=selected[r['commit']];k=key(r);assert k in old and old[k]['review_state']=='unreviewed'
 assert r['parent']==s['parent'] and r['provider']==old[k]['provider'] and r['provider'] in s['provider_scope'].split(';') and r['review_class']==s['review_class']
 assert yes(r['reachable_current_not_prior'])==s['reachable_current_not_prior']
 if yes(r['reachable_current_not_prior']):sources[k].add(r['review_class']);ids[k].add(r['commit'])
assert len(sources)==120
if args.cache_root:
 cache=args.cache_root/'repricing_audit28_cache';fp=args.cache_root/'upstream_first_parent_cache'
 raw={}
 for id,r in receipts.items():
  b=gzip.decompress((cache/(id+'.json.gz')).read_bytes());assert sha(b)==r['raw_sha256'] and len(b)==r['bytes'];raw[id]=json.loads(b)
 meta={r['week_ending_utc']:r for r in json.loads(gzip.decompress((ROOT/'data/collection_25/first_parent_snapshot_manifest.json.gz').read_bytes()))}
 def anc(a,b):
  rc=subprocess.run(['git','--git-dir='+str(fp/'graph.git'),'merge-base','--is-ancestor',a,b],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL).returncode
  assert rc in (0,1);return rc==0
 for id,s in selected.items():
  d=s['week_ending'];pr=str(D(d)-W)
  assert s['reachable_current_not_prior']==(anc(id,meta[d]['source_commit']) and not anc(id,meta[pr]['source_commit']))
 for r in C:
  t=old[key(r)]
  for side,id in [('prior',r['parent']),('current',r['commit'])]:
   v=raw[id][r['model_key']];assert v['litellm_provider']==t['provider'] and v['mode']==t['mode']
   for f in ('input','output'):near(float(v[f+'_cost_per_token'])*1e6,t[side+'_'+f+'_usd_mtok'],1e-8)
B=read('data/broadrouter/observations.csv');assert len(B)==3337
B=[r for r in B if r['eligible_paid_standard_usd']=='true' and r['currency']=='USD' and r['promo']=='false' and r['anomaly']=='false' and min(pair(r))>0]
assert len(B)==3315
by=collections.defaultdict(list)
for r in B:by[r['provider'],r['series']].append(r)
refs={r['id']:r for r in loc('archive_reference_rows.csv.gz')};assert len(refs)==133
Bids={r['id']:r for r in B}
for id,r in refs.items():assert all(Bids[id][k]==v for k,v in r.items())
used=set();fix=set();delay=set();oldmask=set()
for k,r in ar.items():
 t=old[k];z=new[k];d=D(k[0]);prior=d-W
 obs=[x for x in by[r['archive_provider'],r['archive_series']] if prior-dt.timedelta(days=90)<=D(x['observation_date'])<=d+dt.timedelta(days=90)] if r['archive_series'] else []
 assert len(obs)==int(r['nearby_archive_rows'])
 pre=[x for x in obs if D(x['observation_date'])<=prior];post=[x for x in obs if D(x['observation_date'])>=d]
 def edge(x,latest):
  if not x:return None,False
  ds=sorted({v['observation_date'] for v in x});s=ds[-1] if latest else ds[0]
  a=[v for v in x if v['observation_date']==s]
  if len({pair(v) for v in a})>1:return None,True
  return sorted(a,key=lambda v:v['snapshot_timestamp'],reverse=latest)[0],False
 x,amb0=edge(pre,True);y,amb1=edge(post,False);xr,yr=rel(t,x),rel(t,y)
 for prefix,v,pairrel in [('prior',x,xr),('post',y,yr)]:
  assert r[prefix+'_capture_id']==(v['id'] if v else '') and r[prefix+'_capture_date']==(v['observation_date'] if v else '') and r[prefix+'_capture_pair_relation']==pairrel
  if v:used.add(v['id'])
 for f,v in [('before_baseline_new_pair_capture_count',sum(rel(t,x)=='current_pair' for x in pre)),('before_baseline_old_pair_capture_count',sum(rel(t,x)=='prior_pair' for x in pre)),('after_target_new_pair_capture_count',sum(rel(t,x)=='current_pair' for x in post))]:assert int(r[f])==v
 stale=xr==yr=='current_pair';bracket=xr=='prior_pair' and yr=='current_pair'
 state='no_candidate' if not r['archive_series'] else 'no_nearby_capture' if not obs else 'conflicting_capture' if amb0 or amb1 else 'new_pair_already_observed' if stale else 'old_to_new_capture_bracket' if bracket else 'prior_capture_current_pair_only' if xr=='current_pair' else 'post_capture_prior_pair' if yr=='prior_pair' else 'nearby_price_context'
 if r['official_context_id']=='gemini-flash-20240812':
  state='official_effective_before_catalog_interval';assert r['official_reported_date']=='2024-08-12' and int(r['catalog_interval_days_from_official_date_min'])==28 and int(r['catalog_interval_days_from_official_date_max'])==34
 elif r['official_context_id'].startswith('mistral-'):state='version_context_only'
 assert state==r['archive_context_state']==z['archive_context_state']
 ev=r['official_context_id'];context=bool(sources[k]) or state not in ('no_candidate','no_nearby_capture','conflicting_capture') or bool(ev)
 assert yes(z['new_context'])==(t['review_state']=='unreviewed' and context)
 assert yes(z['has_any_context'])==(t['review_state']!='unreviewed' or context)
 assert set(filter(None,z['additional_commit_classes'].split(';')))==sources[k]
 assert set(filter(None,z['additional_commit_ids'].split(';')))==ids[k]
 existing=yes(t['combined_fix_neutralization'])
 f=bool(sources[k]&{'explicit_unit_error_label','maintainer_fix_label'}) and not ev and not stale and not bracket and t['provider']!='groq' and not existing
 l=state in ('new_pair_already_observed','official_effective_before_catalog_interval') and not existing
 assert yes(z['additional_fix_sensitivity'])==f and yes(z['delayed_listing_sensitivity'])==l
 if f:fix.add(k)
 if l:delay.add(k)
 if existing:oldmask.add(k)
assert used==set(refs)
pending=collections.defaultdict(list)
for r in new.values():
 if not yes(r['has_any_context']):pending[r['week_ending'],r['provider']].append(r)
priority=loc('remaining_priority.csv')
assert len(priority)==len(pending)==115
assert sum(int(r['unreviewed_keys']) for r in priority)==353
assert len({(r['week_ending'],r['provider']) for r in priority})==115
for r in priority:
 a0=pending[r['week_ending'],r['provider']]
 assert len(a0)==int(r['unreviewed_keys'])
 near(r['gross_abs_log_pp'],sum(abs(float(x['weighted_contribution_log_pp'])) for x in a0))
assert [float(r['gross_abs_log_pp']) for r in priority]==sorted([float(r['gross_abs_log_pp']) for r in priority],reverse=True)
assert len(oldmask)==141 and len(fix)==5 and len(delay)==42 and not(oldmask&fix or oldmask&delay or fix&delay)
assert sum(yes(r['new_context']) for r in new.values())==143 and sum(yes(r['has_any_context']) for r in new.values())==359
total=sum(abs(float(r['weighted_contribution_log_pp'])) for r in new.values());near(a['gross_abs_context_share'],sum(abs(float(r['weighted_contribution_log_pp'])) for r in new.values() if yes(r['has_any_context']))/total)
cases={'raw':set(),'cp27_fixes':oldmask,'expanded_146_fixes':oldmask|fix,'delay_only':delay,'fix_and_delay':oldmask|fix|delay}
# Independently recover raw links from full changed-key contribution ledger.
Y=collections.defaultdict(dict);cum=collections.defaultdict(float)
move=sum(float(r['weighted_contribution_log_pp']) for r in new.values() if r['official_context_id']=='gemini-flash-20240812')
near(move,m['gemini_contribution_relocation']['weighted_log_pp_relocated'])
byweek=collections.defaultdict(list)
for k,r in new.items():byweek[k[0]].append((k,float(r['weighted_contribution_log_pp'])))
for r in loc('record_timing_weekly_sensitivity.csv'):
 d=r['week_ending']
 for mode,mask in cases.items():
  val=sum(v for k,v in byweek[d] if k not in mask);Y[mode][D(d)]=val;cum[mode]+=val
  near(r[mode+'_log_pp'],val);near(r[mode+'_index'],100*math.exp(cum[mode]/100))
 mode='fix_and_gemini_relocation';val=Y['expanded_146_fixes'][D(d)]+(move if d=='2024-08-18' else -move if d=='2024-09-15' else 0.)
 Y[mode][D(d)]=val;cum[mode]+=val;near(r[mode+'_log_pp'],val);near(r[mode+'_index'],100*math.exp(cum[mode]/100))
assert all(len(v)==130 for v in Y.values());near(cum['expanded_146_fixes'],cum['fix_and_gemini_relocation'])
P={D(x['week_ending']):x for x in read('data/collection_24/weekly_exposure_panel.csv.gz')}
m24=json.loads((ROOT/'data/collection_24/manifest.json').read_text());spec={r['name']:r for r in m24['specifications']}
def q(d):return f'{d.year}-Q{(d.month-1)//3+1}'
fits=loc('record_timing_lag_sensitivity.csv');assert len(fits)==120
for r in fits:
 s=spec[r['specification']];y0=Y[r['scenario']];lo,hi=map(D,m24['sample_ranges'][r['sample']]);ds=[d for d in sorted(P) if lo<=d<=hi]
 if s['exclude_tariff']:ds=[d for d in ds if not any(int(P[d-i*W]['known_tariff_record_count']) for i in range(5))]
 qs=sorted({q(d) for d in ds});names=['intercept']+(['time'] if s['time']=='linear' else ['quarter_'+v for v in qs[1:]])
 for c0 in ('open','closed'):names += [f'{c0}_lag{i}' for i in s['lags']]+[f'{c0}_lead{i}' for i in s['leads']]
 names+=['aux_current','aux_prior4']+(['lagged_outcome'] if s['ar1'] else [])
 xx=[]
 for d in ds:
  def count(t,k):
   v=int(P[t][s['exposure']+'_'+k+'_org_days']);return int(v>0) if s['binary'] else v
  v=[1.,(d-D('2024-06-02')).days/365.25] if s['time']=='linear' else [1.]+[int(q(d)==z) for z in qs[1:]]
  for cc in ('open','closed'):v += [count(d-i*W,cc) for i in s['lags']]+[count(d+i*W,cc) for i in s['leads']]
  v += [count(d,'aux'),sum(count(d-i*W,'aux') for i in range(1,5))]
  if s['ar1']:v.append(y0[d-W])
  xx.append(v)
 X=np.array(xx,float);y=np.array([y0[d] for d in ds]);n,k=X.shape;assert n==int(r['n_weeks']) and k==int(r['parameters'])
 Q,R=np.linalg.qr(X,mode='reduced');b=np.linalg.solve(R,Q.T@y);e=y-X@b;ri=np.linalg.solve(R,np.eye(k));bread=ri@ri.T;z=X*e[:,None];t=np.array([(d-ds[0]).days//7 for d in ds]);dist=abs(t[:,None]-t[None,:])
 av=np.array([v in [f'open_lag{i}' for i in s['lags']] for v in names],float);bv=np.array([v in [f'closed_lag{i}' for i in s['lags']] for v in names],float);v=av-bv
 near(r['open_log_pp'],av@b);near(r['closed_log_pp'],bv@b);near(r['open_minus_closed_log_pp'],v@b)
 for L in (4,8):
  kernel=np.maximum(0,1-dist/(L+1));V=n/(n-k)*bread@z.T@kernel@z@bread
  near(r[f'difference_hac{L}_se'],math.sqrt(max(0,float(v@V@v))))
print('PASS: 712 inherited rows, 126 source pairs/120 reachable key changes, 133 archive reference rows, 359 contextual rows, 146 fix + 42 timing masks, 130 weekly links, 120 QR/HAC4/8 fits')
if args.cache_root:print('PASS: 62 captured original files and pinned-graph ancestry; archive provider HTML not independently retrieved')
