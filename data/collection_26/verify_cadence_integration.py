"""Independent CP26 arithmetic, exact source joins and aggregate checks.
Optional --cache-root validates captured graph, raw source bytes, and TPI cache.
"""
from pathlib import Path
import argparse,csv,gzip,io,json,hashlib,math,statistics as st,collections,datetime as dt
ROOT=Path(__file__).resolve().parents[2];OUT=Path(__file__).resolve().parent
ap=argparse.ArgumentParser();ap.add_argument('--cache-root',type=Path);args=ap.parse_args()
D=dt.date.fromisoformat;DAY=dt.timedelta(days=1);W=7*DAY
def sha(b):return hashlib.sha256(b).hexdigest()
def read(n):
 b=(ROOT/n).read_bytes()
 if n.endswith('.gz'):b=gzip.decompress(b)
 return list(csv.DictReader(io.StringIO(b.decode('utf-8-sig'))))
def loc(n):return read('data/collection_26/'+n)
def j(n):return json.loads((OUT/n).read_text())
def near(a,b,tol=4e-7):assert math.isclose(float(a),float(b),abs_tol=tol,rel_tol=1e-9),(a,b)
for n in ('acquisition_manifest.json','integration_manifest.json'):
 m=j(n)
 for f,h in m.get('input_hashes',{}).items():assert sha((ROOT/f).read_bytes())==h,f
 for x in m['outputs']:
  b=(OUT/x['file']).read_bytes();assert len(b)==x['bytes'] and sha(b)==x['sha256']
  assert (len(json.loads(gzip.decompress(b))) if x['file'].endswith('.json.gz') else len(loc(x['file'])))==x['rows']
am=j('acquisition_manifest.json');im=j('integration_manifest.json')
meta=json.loads(gzip.decompress((OUT/'other_cadence_snapshot_manifest.json.gz').read_bytes()))
assert len(meta)==59
oldm=json.loads((ROOT/'data/collection_03/litellm_monthly_manifest.json').read_text())
oldf=json.loads(gzip.decompress((ROOT/'data/collection_23/friday_snapshot_manifest.json.gz').read_bytes()))
old={('monthly_end',x['cutoff_utc']):x for x in oldm}|{('weekly_friday',x['cutoff_utc']):x for x in oldf}
weekmeta=json.loads(gzip.decompress((ROOT/'data/collection_25/first_parent_snapshot_manifest.json.gz').read_bytes()))
samecut={x['cutoff_utc']:x for x in weekmeta}
graph=None
if args.cache_root:
 cache=args.cache_root/'upstream_first_parent_cache'
 b=(cache/'first_parent_graph.txt').read_bytes();assert sha(b)==am['graph_sha256']
 graph=[x.split() for x in b.decode().splitlines()];assert len(graph)==20546 and graph[0][0]==am['pinned_head']
for x in meta:
 f=x['frequency'];a=old[f,x['cutoff_utc']]
 assert x['legacy_commit']==(a['commit'] if f=='monthly_end' else a['source_commit']) and x['legacy_raw_sha256']==a['raw_sha256']
 t=dt.datetime.fromisoformat(x['cutoff_utc'].replace('Z','+00:00')).timestamp()
 assert int(x['selected_epoch_utc'])<=t<int(x['next_newer_epoch_utc'])
 assert dt.datetime.fromisoformat(x['catalog_commit_at'].replace('Z','+00:00')).timestamp()==int(x['selected_epoch_utc'])
 if x['cutoff_utc'] in samecut:
  y=samecut[x['cutoff_utc']];assert x['source_commit']==y['source_commit'] and x['normalized_payload_sha256']==y['normalized_payload_sha256']
 samecut[x['cutoff_utc']]=x
 if graph:
  i=int(x['selected_graph_row'])-1;assert graph[i][0]==x['source_commit'] and graph[i-1][0]==x['next_newer_first_parent_commit']
  assert next(y for y in graph if int(y[1])<=t)[0]==x['source_commit']
  assert sha(gzip.decompress((cache/'raw'/(x['source_commit']+'.json.gz')).read_bytes()))==x['raw_sha256']
  assert sha((cache/'raw'/(x['source_commit']+'.LICENSE')).read_bytes())==x['license_sha256']
 assert sha((ROOT/'data/collection_05'/('litellm_license_'+x['license_sha256']+'.txt')).read_bytes())==x['license_sha256']
fields=['model_key','provider','mode','input_usd_per_million_tokens','output_usd_per_million_tokens','price_status']
def expand(rows,dates,lo,hi):
 pos={d:i for i,d in enumerate(dates)};p={d:{} for d in dates}
 for r in rows:
  a,b=pos[r[lo]],pos[r[hi]];assert a<=b
  for d in dates[a:b+1]:
   assert r['model_key'] not in p[d];p[d][r['model_key']]={k:r[k] for k in fields}
 return p
dts={f:[x['week_ending_utc'] for x in meta if x['frequency']==f] for f in ('monthly_end','weekly_friday')}
P={}
for f,ds in dts.items():
 p=expand(loc(f+'_first_parent_runs.csv.gz'),ds,'first_date','last_date');P['first_parent',f]=p
 for x in (r for r in meta if r['frequency']==f):
  r=p[x['week_ending_utc']];s=io.StringIO(newline='');w=csv.DictWriter(s,fields,lineterminator='\n');w.writeheader();w.writerows(r[k] for k in sorted(r))
  assert len(r)==x['rows'] and sha(s.getvalue().encode())==x['normalized_payload_sha256']
P['legacy_path','weekly_friday']=expand(read('data/collection_23/friday_price_runs.csv.gz'),dts['weekly_friday'],'first_friday','last_friday')
P['legacy_path','monthly_end']={d:{} for d in dts['monthly_end']}
for y in ('2024','2025','2026_H1','2026_H2'):
 for r in read(f'data/collection_03/litellm_monthly_prices_{y}.csv.gz'):
  d=next(d for d in dts['monthly_end'] if d[:7]==r['month']);assert r['model_key'] not in P['legacy_path','monthly_end'][d]
  P['legacy_path','monthly_end'][d][r['model_key']]={k:r[k] for k in fields}
for x in loc('other_cadence_comparison.csv'):
 f,d=x['frequency'],x['date'];a,b=P['legacy_path',f][d],P['first_parent',f][d]
 assert (a==b)==(x['same_normalized_content']=='True')
 for k,v in [('legacy_rows',len(a)),('first_parent_rows',len(b)),('legacy_only_keys',len(a.keys()-b.keys())),('first_parent_only_keys',len(b.keys()-a.keys())),('common_different_keys',sum(a[k]!=b[k] for k in a.keys()&b.keys()))]:assert int(x[k])==v
def vals(p,mix):
 return {(k,x['provider'],x['mode']):math.log(mix*float(x['input_usd_per_million_tokens'])+(1-mix)*float(x['output_usd_per_million_tokens'])) for k,x in p.items() if x['price_status']=='positive_listed' and float(x['input_usd_per_million_tokens'])>0 and float(x['output_usd_per_million_tokens'])>0}
def bal(v,ks):
 den=collections.Counter(k[1] for k in ks);return sum(v[k]/den[k[1]] for k in ks)/len(den)
R=loc('other_cadence_indices.csv.gz');assert len(R)==416
ix={(x['history'],x['frequency'],float(x['input_share']),x['catalog_date']):x for x in R};assert len(ix)==416
for (h,f),p in P.items():
 for mix in ((0.,.5,.7,.75,1.) if f=='monthly_end' else (.7,.75)):
  ds=dts[f];v0=vals(p[ds[0]],mix);bp=bal(v0,set(v0));bk=st.fmean(v0.values());u=v0;mp=mk=0.
  for i,d in enumerate(ds):
   v=vals(p[d],mix);J,K=set(u),set(v);C=J&K;x=ix[h,f,mix,d]
   near(x['dynamic_provider_index'],100*math.exp(bal(v,K)-bp));near(x['dynamic_key_index'],100*math.exp(st.fmean(v.values())-bk))
   assert int(x['positive_keys'])==len(K)
   if i:
    den=collections.Counter(k[1] for k in C);delta={k:v[k]-u[k] for k in C}
    a=st.fmean(delta.values());b=sum(delta[k]/den[k[1]] for k in C)/len(den);mk+=a;mp+=b
    near(x['matched_key_log_pp'],100*a);near(x['matched_provider_log_pp'],100*b)
    near(x['dynamic_provider_log_pp'],100*(bal(v,K)-bal(u,J)))
    near(x['dynamic_key_log_pp'],100*(st.fmean(v.values())-st.fmean(u.values())))
    near(x['dynamic_provider_log_pp'],sum(float(x[k]) for k in ('matched_provider_log_pp','entry_within_provider_log_pp','exit_within_provider_log_pp','provider_composition_log_pp')))
    assert int(x['matched_keys'])==len(C) and int(x['matched_provider_labels'])==len(den)
   near(x['matched_key_index'],100*math.exp(mk));near(x['matched_provider_index'],100*math.exp(mp));u=v
W25={(r['history'],r['week_ending']):r for r in read('data/collection_25/history_price_indices.csv.gz') if float(r['input_share'])==.75}
def token(h,f,d):return W25[h,d] if f=='weekly' else ix[h,'monthly_end',.75,d]
def shift(d,k,f):
 if f=='weekly':return d+k*W
 y,m=divmod(d.year*12+d.month-1+k,12);return dt.date(y,m+1,1)
def end(d,f):return d+6*DAY if f=='weekly' else shift(d,1,f)-DAY
old=read('data/collection_23/outside_event_period_windows.csv.gz');new=loc('updated_event_windows.csv.gz')
assert len(old)==len(new)==1391
keys=('frequency','gpu_source','gpu_regime','event_period_start','horizon_periods_after_event_period','baseline_period_start','target_period_start')
for a,b in zip(old,new):
 assert all(a[k]==b[k] for k in keys)
 assert a['group']==b['group'] and a['later_registered_records']==b['later_registered_records'];near(a['gpu_change_pct'],b['gpu_change_pct'])
 f=a['frequency'];s,t=D(a['baseline_period_start']),D(a['target_period_start'])
 n=int(a['returns_spanned']);path=[str(end(shift(s,i,f),f)) for i in range(n+1)]
 assert path[0]==a['token_baseline_catalog_date'] and path[-1]==a['token_target_catalog_date']
 for h in ('legacy_path','first_parent'):
  v=[token(h,f,d) for d in path]
  for c,k in [('matched_pct','matched_provider_index'),('dynamic_pct','dynamic_provider_index')]:near(b[h+'_'+c],100*(float(v[-1][k])/float(v[0][k])-1))
  for c,k in [('matched_log_pp','matched_provider_log_pp'),('dynamic_log_pp','dynamic_provider_log_pp'),('entry_log_pp','entry_within_provider_log_pp'),('exit_log_pp','exit_within_provider_log_pp'),('provider_composition_log_pp','provider_composition_log_pp')]:near(b[h+'_'+c],sum(float(x[k]) for x in v[1:]))
  if h=='first_parent':
   if f=='weekly':near(b['first_parent_combined_neutralized_pct'],100*(float(v[-1]['neutralized_combined_index'])/float(v[0]['neutralized_combined_index'])-1))
   else:assert not b['first_parent_combined_neutralized_pct']
# Rebuild every specification's group and median using frozen event IDs; no
# reliance on updated summaries for group assignment.
E=read('data/collection_21/harmonized_event_register.csv.gz');groups=collections.defaultdict(list)
for spec,role,off in [('broad_75','broad_role',0),('core_75','core_role',0),('broad_minus1','broad_role',-1),('broad_plus1','broad_role',1)]:
 cal=collections.defaultdict(list)
 for e in E:
  if e[role]=='out_of_scope':continue
  d=D(e['event_date'])+off*DAY
  cal['weekly',d-d.weekday()*DAY].append(e[role]);cal['monthly',d.replace(day=1)].append(e[role])
 for x in new:
  f=x['frequency'];d=D(x['event_period_start']);h=int(x['horizon_periods_after_event_period']);c=cal[f,d];o='open_weight_release' in c;cl='closed_service_candidate' in c
  g='mixed_open_closed' if o and cl else 'open_only_weight_class' if o else 'closed_only_weight_class' if cl else 'other_registered' if c else 'none_registered'
  later=sum(len(cal[f,shift(d,i,f)]) for i in range(1,h+1))
  groups[spec,f,x['gpu_source'],x['gpu_regime'],str(h),g].append((x,later))
S=loc('updated_event_summary.csv.gz');assert sum(len(v) for v in groups.values())==5564
seen=set()
for x in S:
 k=tuple(x[q] for q in ('specification','frequency','gpu_source','gpu_regime','horizon_periods_after_event_period','group'));a=groups[k];seen.add(k)
 assert len(a)==int(x['n']) and sum(v>0 for r,v in a)==int(x['n_later_registered'])
 for c,k in [('median_gpu_pct','gpu_change_pct'),('median_legacy_matched_pct','legacy_path_matched_pct'),('median_first_parent_matched_pct','first_parent_matched_pct'),('median_legacy_dynamic_pct','legacy_path_dynamic_pct'),('median_first_parent_dynamic_pct','first_parent_dynamic_pct'),('median_first_parent_combined_neutralized_pct','first_parent_combined_neutralized_pct')]:
  vals0=[float(r[k]) for r,v in a if r[k]!='']
  if vals0:near(x[c],st.median(vals0))
  else:assert not x[c]
assert seen==set(groups)
old=read('data/collection_23/source_period_panel.csv.gz');newp=loc('updated_source_period_panel.csv.gz');assert len(old)==len(newp)==595
for a,b in zip(old,newp):
 assert all(b[k]==v for k,v in a.items())
 r=token('first_parent',a['frequency'],a['token_catalog_date'])
 for x,y in [('token_first_parent_matched_provider_index','matched_provider_index'),('token_first_parent_dynamic_provider_index','dynamic_provider_index'),('token_first_parent_matched_keys','matched_keys')]:near(b[x],r[y])
old=read('data/collection_23/monthly_quality_gpu_panel.csv.gz');newq=loc('updated_monthly_quality_gpu.csv.gz');assert len(old)==len(newq)==165
base=ix['first_parent','monthly_end',.75,'2025-01-31']
for a,b in zip(old,newq):
 assert all(b[k]==v for k,v in a.items())
 r=ix['first_parent','monthly_end',.75,a['token_catalog_date']]
 near(b['litellm_first_parent_matched_rebased_75'],100*float(r['matched_provider_index'])/float(base['matched_provider_index']))
 near(b['litellm_first_parent_dynamic_rebased_75'],100*float(r['dynamic_provider_index'])/float(base['dynamic_provider_index']))
# Verify the three official pairs from first-parent runs.
ds=sorted({r['week_ending_utc'] for r in weekmeta})
raw=expand([r for y in (2024,2025,2026) for r in read(f'data/collection_25/first_parent_price_runs_{y}.csv.gz')],ds,'first_week_ending','last_week_ending')
tar={x['tariff_event_id']:x for x in read('data/collection_23/official_tariff_event_register.csv')}
rr=loc('official_tariff_transfer.csv');assert len(rr)==3
for x in rr:
 e=tar[x['tariff_event_id']]
 for d,side in [(x['catalog_interval_start_exclusive'],'prior'),(x['catalog_interval_end_inclusive'],'current')]:
  v=raw[d][x['model_key']];assert v['provider']==e['provider']
  for f in ('input','output'):near(v[f+'_usd_per_million_tokens'],e[side+'_'+f+'_usd_mtok'])
 assert x['first_parent_both_tariff_pairs_equal']=='True'
# Validate derived TPI statistics without storing external source rows.
t=j('tpi_history_comparison.json');assert t['index_source_sha256']==sha((OUT/'other_cadence_indices.csv.gz').read_bytes())
assert len(t['results'])==8
if args.cache_root:
 raw=(args.cache_root/'token_final_probe_20261206/TPISnapshot.json').read_bytes();assert sha(raw)==t['tpi_cache_sha256']
 ext={x['week_ending']:float(x['tpi_value']) for x in json.loads(raw) if t['first']<=x['week_ending']<=t['last']}
 ds=sorted(ext);assert len(ds)==29
 er=[100*math.log(ext[b]/ext[a]) for a,b in zip(ds,ds[1:])]
 for r in t['results']:
  v=[float(ix[r['history'],'weekly_friday',.7,d][r['series']]) for d in ds];lr=[100*math.log(b/a) for a,b in zip(v,v[1:])]
  near(r['difference_litellm_minus_tpi_cumulative_pp'],100*(v[-1]/v[0]-ext[ds[-1]]/ext[ds[0]]));near(r['pearson_log_return_descriptive'],st.correlation(lr,er));near(r['mean_abs_return_difference_log_pp'],st.fmean(abs(a-b) for a,b in zip(lr,er)))
  sign=lambda x:1 if x>1e-9 else -1 if x< -1e-9 else 0
  assert r['same_sign_including_both_zero']==sum(sign(a)==sign(b) for a,b in zip(lr,er))
  assert r['opposite_nonzero_sign']==sum(sign(a)*sign(b)==-1 for a,b in zip(lr,er))
  assert r['one_zero_one_nonzero']==sum((sign(a)==0)!=(sign(b)==0) for a,b in zip(lr,er))
print('PASS: 59 cadence snapshots and cutoff boundaries; same-cutoff cross-cadence consistency; 416 indices; 1391 windows and 5564 scenario groupings; 595 source periods; 165 quality joins; 3 official pairs')
if args.cache_root:print('PASS: raw snapshot/graph hashes and 8 aggregate TPI diagnostics')
