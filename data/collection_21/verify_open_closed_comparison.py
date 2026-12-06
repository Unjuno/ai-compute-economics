"""Independent checks of all baseline return windows, cohort assignments, summaries and common support."""
from pathlib import Path
import csv,gzip,io,json,hashlib,collections,datetime as dt,math,statistics as st
p=Path(__file__).resolve().parent;root=p.parents[1];m=json.loads((p/'manifest.json').read_text())
D=dt.date.fromisoformat;day=dt.timedelta(days=1);week=7*day
def read(name):
 b=(root/name).read_bytes()
 if name.endswith('.gz'):b=gzip.decompress(b)
 return list(csv.DictReader(io.StringIO(b.decode('utf-8-sig'))))
def close(a,b):return math.isclose(float(a),float(b),rel_tol=1e-10,abs_tol=1e-9)
def check(a,b):assert (a=='' and b=='') or (a!='' and b!='' and close(a,b)),(a,b)
def shift(d,i):
 y,mo=divmod(d.year*12+d.month-1+i,12);return dt.date(y,mo+1,1)
for n,h in m['input_hashes'].items():assert hashlib.sha256((root/n).read_bytes()).hexdigest()==h
for f in m['outputs']:
 n='data/collection_21/'+f['file'];assert hashlib.sha256((root/n).read_bytes()).hexdigest()==f['sha256'];assert len(read(n))==f['rows']
E=read('data/collection_21/harmonized_event_register.csv.gz')
assert len(E)==289==len({x['event_id'] for x in E})
assert dict(collections.Counter(x['broad_role'] for x in E))==m['broad_role_counts']
assert dict(collections.Counter(x['core_role'] for x in E))==m['core_role_counts']
legacy=read('data/collection_17/updated_event_register.csv');s18=read('data/collection_18/reviewed_service_events.csv');s20=read('data/collection_20/additional_service_review.csv')
assert {x['event_id'] for x in E}=={x['event_id'] for x in legacy+s18+s20}
assert all(x['broad_role']!='closed_service_candidate' or x['weight_status'] in ('closed_candidate','proprietary_explicit') for x in E)
assert all(x['core_role'] not in ('open_weight_release','closed_service_candidate') or x['core_role']==x['broad_role'] for x in E)
cal={'weekly':collections.defaultdict(list),'monthly_start':collections.defaultdict(list),'monthly_realized':collections.defaultdict(list)}
for e in E:
 if e['broad_role']=='out_of_scope':continue
 d=D(e['event_date']);w=d+day*(6-d.weekday());mo=d.replace(day=1)
 cal['weekly'][w].append(e)
 for f in ('monthly_start','monthly_realized'):cal[f][mo].append(e)
tw={D(x['asof_date']):float(x['provider_balanced_index']) for x in read('data/collection_14/weekly_token_index.csv') if x['input_share']=='0.75'}
tm={D(x['asof_date']):float(x['provider_balanced_index']) for x in read('data/collection_14/month_start_token_index.csv') if x['input_share']=='0.75'}
ta={(d-day).replace(day=1):v for d,v in tm.items()}
g=collections.defaultdict(dict);u=collections.defaultdict(dict)
for x in read('analysis/full_results/gpu_h100_series.csv'):
 if x['vintage'] in ('historical','final'):g['gpu_economy_h100_'+x['source']][D(x['week_start'])+6*day]=float(x['index_base100'])
for x in read('data/collection_03/gpu_getdeploying_weekly.csv.gz'):
 k='getdeploying_'+x['gpu_slug']
 if k not in m['source_points'] or x['billing_type']!='ON_DEMAND' or x['reservation_months'] or x['date']>='2026-11-30' or int(x['provider_count'])<3 or float(x['provider_median_price'])<=0:continue
 g[k][D(x['date'])+6*day]=float(x['provider_median_price'])
for x in read('data/collection_04/mittal_gpu_index_202406_202609.csv.gz'):
 k='mittal_h100_sxm_'+x['segment']
 if k in m['source_points'] and x['gpu']=='H100' and x['form_factor']=='SXM' and x['chain_link'] in ('base','matched'):g[k][D(x['month']+'-01')]=float(x['chain_index_first_month_eq_100'])
for x in read('data/collection_19/realized_gpu_monthly.csv'):
 if x['partial_month_possible']=='True':continue
 k='huang_realized_'+x['gpu_name'].lower().replace(' ','_');d=D(x['calendar_month']+'-01');g[k][d]=float(x['rental_usd_per_gpu_hour']);u[k][d]=float(x['utilization_share'])
assert {k:len(v) for k,v in g.items()}==m['source_points']
B=read('data/collection_21/baseline_windows.csv.gz');assert len(B)==2028
seen=set()
for x in B:
 key=(x['frequency'],x['gpu_source'],x['window_periods'],x['event_period']);assert key not in seen;seen.add(key)
 f,s,n,p0=x['frequency'],x['gpu_source'],int(x['window_periods']),D(x['event_period']);a,b=D(x['baseline_date']),D(x['target_date'])
 step=lambda d,k:d+k*week if f=='weekly' else shift(d,k)
 t={'weekly':tw,'monthly_start':tm,'monthly_realized':ta}[f]
 assert a==(step(p0,-1) if f!='monthly_start' else p0) and b==step(a,n)
 assert all(step(a,i) in g[s] and step(a,i) in t for i in range(n+1))
 c=collections.Counter(e['broad_role'] for e in cal[f][p0])
 for field,role in [('open_weight_records','open_weight_release'),('closed_candidate_records','closed_service_candidate'),('open_family_service_records','open_family_service'),('other_market_records','other_market')]:assert int(x[field])==c[role]
 o,cl,os,other=(c[k] for k in ('open_weight_release','closed_service_candidate','open_family_service','other_market'))
 exp='mixed_open_closed' if o and cl else 'open_only_weight_class' if o else 'closed_only_weight_class' if cl else 'open_family_service_only' if os and not other else 'other_registered' if c else 'none_registered'
 strict='mixed_open_closed' if o and cl else 'open_only_strict' if o and not other else 'closed_only_strict' if cl and not(os or other) else 'other_or_ambiguous' if c else 'none_registered'
 assert x['group']==exp and x['strict_start_group']==strict
 assert set(filter(None,x['event_ids'].split(';')))=={e['event_id'] for e in cal[f][p0]}
 assert int(x['org_day_groups'])==len({e['org_day_cluster'] for e in cal[f][p0]})
 later=sum(len(cal[f][step(p0,i)]) for i in range(1,n));assert later==int(x['later_registered_records']) and (x['no_later_registered_events']=='True')==(later==0)
 gp=100*(g[s][b]-g[s][a])/g[s][a];tp=100*(t[b]-t[a])/t[a];assert close(x['gpu_return_pct'],gp) and close(x['token_return_pct'],tp)
 if f=='monthly_realized':assert close(x['utilization_change_pp'],100*(u[s][b]-u[s][a]))
 else:assert not x['utilization_change_pp']
 c0=step(a,-n);pgood=all(step(c0,i) in g[s] and step(c0,i) in t for i in range(n+1))
 assert (x['pre_complete']=='True')==pgood
 if pgood:
  for col,v in [('gpu_post_minus_pre_log_points',g[s]),('token_post_minus_pre_log_points',t)]:
   assert close(x[col],100*math.log(v[b]*v[c0]/v[a]**2))
 else:assert not x['gpu_post_minus_pre_log_points'] and not x['token_post_minus_pre_log_points']
 for col,eps in [('direction',1e-9),('direction_0p5pct',.5)]:
  sign=lambda v:1 if v>eps else -1 if v< -eps else 0
  v,w=sign(gp),sign(tp);a0='flat_either' if not v or not w else 'both_up' if v==w==1 else 'both_down' if v==w==-1 else 'opposite';assert x[col]==a0
# Check complete enumeration: every valid common endpoint/intermediate path exists.
expected=set()
for s,v in g.items():
 f='weekly' if s.startswith(('gpu_economy','getdeploying')) else 'monthly_start' if s.startswith('mittal') else 'monthly_realized'
 t={'weekly':tw,'monthly_start':tm,'monthly_realized':ta}[f];step=lambda d,k:d+k*week if f=='weekly' else shift(d,k)
 for n in ((1,2,3,5) if f=='weekly' else (1,2,3)):
  for d in t:
   a=step(d,-1) if f!='monthly_start' else d
   if all(step(a,i) in v and step(a,i) in t for i in range(n+1)):expected.add((f,s,str(n),str(d)))
assert expected==seen
groups=collections.defaultdict(list)
for x in B:groups[(x['frequency'],x['gpu_source'],x['window_periods'])].append(x)
def pred(x,group):
 if group in ('open_only_weight_class','closed_only_weight_class','mixed_open_closed'):return x['group']==group
 if group in ('open_only_strict','closed_only_strict'):return x['strict_start_group']==group
 if group.endswith('_strict_isolated'):return x['strict_start_group']==group.removesuffix('_isolated') and x['no_later_registered_events']=='True'
 assert group=='none_registered_full_window';return x['group']=='none_registered' and x['no_later_registered_events']=='True'
def med(a,k):
 v=[float(r[k]) for r in a if r[k]!=''];return st.median(v) if v else ''
S=read('data/collection_21/comparison_summary.csv.gz')
for x in S:
 n=int(x['n'])
 for suffix in ('','_0p5'):assert sum(int(x[k+suffix]) for k in ('both_up','both_down','opposite','flat_either'))==n
 if x['specification']!='broad_75':continue
 a=[r for r in groups[(x['frequency'],x['gpu_source'],x['window_periods'])] if pred(r,x['group'])]
 assert len(a)==n and int(x['later_event_overlap_n'])==sum(r['no_later_registered_events']=='False' for r in a)
 assert int(x['pre_complete_n'])==sum(r['pre_complete']=='True' for r in a)
 for k,v in [('median_gpu_pct','gpu_return_pct'),('median_token_pct','token_return_pct'),('median_utilization_pp','utilization_change_pp'),('median_gpu_post_minus_pre_log_points','gpu_post_minus_pre_log_points'),('median_token_post_minus_pre_log_points','token_post_minus_pre_log_points')]:check(x[k],med(a,v))
for x in read('data/collection_21/common_support_contrasts.csv.gz'):
 guard=int(x['open_on_common_support'])>=10 and int(x['closed_on_common_support'])>=10 and int(x['common_quarters'])>=3
 assert (x['guard_10_each_3_quarters']=='True')==guard
 if not guard:assert x['equal_quarter_gpu_median_diff_pp']==x['equal_quarter_token_median_diff_pp']==''
 if x['specification']!='broad_75':continue
 a=groups[(x['frequency'],x['gpu_source'],x['window_periods'])];mode=x['comparison_mode']
 names={'weight_class':('open_only_weight_class','closed_only_weight_class'),'strict':('open_only_strict','closed_only_strict'),'strict_isolated':('open_only_strict_isolated','closed_only_strict_isolated')}[mode]
 o=[r for r in a if pred(r,names[0])];c=[r for r in a if pred(r,names[1])]
 q={r['quarter'] for r in o}&{r['quarter'] for r in c}
 assert (len(o),len(c),len(q),sum(r['quarter'] in q for r in o),sum(r['quarter'] in q for r in c))==tuple(int(x[k]) for k in ('open_windows','closed_windows','common_quarters','open_on_common_support','closed_on_common_support'))
 if guard:
  for name,target in [('gpu_return_pct','equal_quarter_gpu_median_diff_pp'),('token_return_pct','equal_quarter_token_median_diff_pp')]:
   v=st.fmean(med([r for r in o if r['quarter']==k],name)-med([r for r in c if r['quarter']==k],name) for k in q)
   assert close(x[target],v)
print('PASS: 289 event IDs, 16 source series, 2028 baseline windows complete enumeration, return arithmetic, classification, baseline medians and quarter contrasts')
