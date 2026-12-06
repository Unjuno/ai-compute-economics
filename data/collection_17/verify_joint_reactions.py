"""Independent checks of frozen baseline windows, summaries and date coverage."""
from pathlib import Path
import csv,gzip,io,json,hashlib,math,statistics,collections,datetime as dt
p=Path(__file__).resolve().parent;root=p.parents[1];m=json.loads((p/'manifest.json').read_text())
def read(f):
 q=root/f;b=q.read_bytes()
 if q.suffix=='.gz':b=gzip.decompress(b)
 return list(csv.DictReader(io.StringIO(b.decode())))
for f,h in m['input_hashes'].items():assert hashlib.sha256((root/f).read_bytes()).hexdigest()==h
for f in m['outputs']:
 q=p/f['file'];b=q.read_bytes();assert hashlib.sha256(b).hexdigest()==f['sha256']
 if q.suffix=='.gz':b=gzip.decompress(b)
 assert len(list(csv.DictReader(io.StringIO(b.decode()))))==f['rows']
D=dt.date.fromisoformat;delta=dt.timedelta
close=lambda a,b:math.isclose(float(a),float(b),rel_tol=1e-10,abs_tol=1e-9)
e=read('data/collection_17/updated_event_register.csv');assert len(e)==137==len({r['event_id'] for r in e})
assert collections.Counter(r['cohort'] for r in e)=={'open_weight':106,'api_hosted':30,'by_date_only':1}
w=collections.defaultdict(list);months=collections.defaultdict(list)
for r in e:
 d=D(r['event_date']);assert D(r['week_ending'])==d+delta(days=6-d.weekday())
 if r['cohort']=='by_date_only':continue
 w[r['week_ending']].append(r);months[str(d.replace(day=1))].append(r)
t={r['asof_date']:float(r['provider_balanced_index']) for r in read('data/collection_14/weekly_token_index.csv') if r['input_share']=='0.75'}
tm={r['asof_date']:float(r['provider_balanced_index']) for r in read('data/collection_14/month_start_token_index.csv') if r['input_share']=='0.75'}
g=collections.defaultdict(dict)
for r in read('analysis/full_results/gpu_h100_series.csv'):
 if r['vintage'] in ('historical','final'):g['gpu_economy_h100_'+r['source']][str(D(r['week_start'])+delta(days=6))]=float(r['index_base100'])
for r in read('data/collection_03/gpu_getdeploying_weekly.csv.gz'):
 key='getdeploying_'+r['gpu_slug']
 if key not in m['weekly_gpu_series'] or r['billing_type']!='ON_DEMAND' or r['reservation_months'] or r['date']>='2026-11-30':continue
 if int(r['provider_count'])>=3 and float(r['provider_median_price'])>0:g[key][str(D(r['date'])+delta(days=6))]=float(r['provider_median_price'])
for r in read('data/collection_04/mittal_gpu_index_202406_202609.csv.gz'):
 key='mittal_h100_sxm_'+r['segment']
 if key in m['monthly_gpu_series'] and r['gpu']=='H100' and r['form_factor']=='SXM' and r['chain_link'] in ('matched','base'):
  g[key][r['month']+'-01']=float(r['chain_index_first_month_eq_100'])
b=read('data/collection_17/baseline_joint_windows.csv.gz')
assert len(b)==m['baseline_window_rows_saved']
def mshift(d,k):
 y,mo=divmod(d.year*12+d.month-1+k,12);return dt.date(y,mo+1,1)
for x in b:
 a,z=x['baseline_date'],x['target_date'];s=x['gpu_source'];n=int(x['window_periods']);ed=x['event_period']
 weekly=x['frequency']=='weekly';tok=t if weekly else tm;calendar=w if weekly else months
 if weekly:
  assert D(z)-D(a)==delta(weeks=n) and D(ed)==D(a)+delta(weeks=1)
  dates=[str(D(a)+delta(weeks=i)) for i in range(n+1)]
  pre=[str(D(a)-delta(weeks=i)) for i in range(n,-1,-1)]
  after=[str(D(ed)+delta(weeks=i)) for i in range(1,n)]
 else:
  assert ed==a and D(z)==mshift(D(a),n)
  dates=[str(mshift(D(a),i)) for i in range(n+1)]
  pre=[str(mshift(D(a),-i)) for i in range(n,-1,-1)]
  after=dates[1:-1]
 assert all(d in tok and d in g[s] for d in dates)
 assert int(x['open_records'])==sum(r['cohort']=='open_weight' for r in calendar[ed])
 assert int(x['api_hosted_records'])==sum(r['cohort']=='api_hosted' for r in calendar[ed])
 assert int(x['later_event_records'])==sum(len(calendar[d]) for d in after)
 assert (x['no_registered_events_full_post_window']=='True')==(not calendar[ed] and not any(calendar[d] for d in after))
 gp=100*(g[s][z]-g[s][a])/g[s][a];tp=100*(tok[z]-tok[a])/tok[a]
 assert close(gp,x['gpu_return_pct']) and close(tp,x['token_return_pct'])
 pgood=all(d in tok and d in g[s] for d in pre)
 assert (x['pre_available']=='True')==pgood
 if pgood:
  assert close(x['gpu_post_minus_pre_log_points'],100*(math.log(g[s][z]/g[s][a])-math.log(g[s][a]/g[s][pre[0]])))
  assert close(x['token_post_minus_pre_log_points'],100*(math.log(tok[z]/tok[a])-math.log(tok[a]/tok[pre[0]])))
 else:assert not x['gpu_post_minus_pre_log_points'] and not x['token_post_minus_pre_log_points']
def sign(v,eps):return 1 if v>eps else -1 if v< -eps else 0
for x in b:
 for k,eps in [('joint_direction',1e-9),('joint_direction_0p5pct',.5)]:
  a,z=(sign(float(x[f]),eps) for f in ('gpu_return_pct','token_return_pct'))
  expected='flat_either' if a*z==0 else 'both_up' if a==z==1 else 'both_down' if a==z==-1 else 'opposite'
  assert x[k]==expected
summ=read('data/collection_17/reaction_summary.csv.gz')
assert len(summ)==1960
for x in summ:
 n=int(x['complete_joint_windows']);assert sum(int(x[k]) for k in ('both_up','both_down','opposite','flat_either'))==n
 assert sum(int(x[k+'_0p5pct']) for k in ('both_up','both_down','opposite','flat_either'))==n
 if not n:assert not x['median_gpu_return_pct'] and not x['median_token_return_pct']
 if x['scenario']!='reported_dates' or x['input_share']!='0.75':continue
 rr=[r for r in b if (r['frequency'],r['gpu_source'],r['window_periods'])==(x['frequency'],x['gpu_source'],x['window_periods'])]
 pred={'all_open_start':lambda r:int(r['open_records'])>0,'open_only_start':lambda r:r['start_group']=='open_only','api_hosted_only_start':lambda r:r['start_group']=='api_hosted_only','mixed_start':lambda r:r['start_group']=='mixed','open_only_no_later_registered':lambda r:r['start_group']=='open_only' and r['later_event_records']=='0','no_registered_start':lambda r:r['start_group']=='no_registered_start','no_registered_full_post_window':lambda r:r['no_registered_events_full_post_window']=='True'}[x['group']]
 rr=[r for r in rr if pred(r)];assert len(rr)==n
 if rr:
  assert close(x['median_gpu_return_pct'],statistics.median(float(r['gpu_return_pct']) for r in rr))
  assert close(x['median_token_return_pct'],statistics.median(float(r['token_return_pct']) for r in rr))
  assert int(x['overlapping_later_event_windows'])==sum(int(r['later_event_records'])>0 for r in rr)
  assert int(x['pre_complete_windows'])==sum(r['pre_available']=='True' for r in rr)
for x in read('data/collection_17/reference_contrasts.csv'):
 ok=int(x['open_start_n'])>=10 and int(x['no_registered_full_window_n'])>=10
 assert (x['reporting_guard_10_each']=='True')==ok
 if not ok:assert not x['gpu_median_difference_percentage_points'] and not x['token_median_difference_percentage_points']
print('PASS: input/output hashes, 137 events, all baseline endpoint and pre-period arithmetic, baseline summary medians/direction bins, reference guard')
