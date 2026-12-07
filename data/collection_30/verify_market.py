"""Independent CP30 verification: period aggregation (optional raw receipts),
all returns/support, descriptive co-movement and all reported fits via QR.
NumPy 2.2.6; no network, market accuracy or causal inference claim.
"""
from pathlib import Path
import argparse,csv,gzip,io,json,hashlib,math,datetime as dt,collections,statistics as st
import numpy as np
ROOT=Path(__file__).resolve().parents[2];OUT=Path(__file__).resolve().parent
ap=argparse.ArgumentParser();ap.add_argument('--cache-root',type=Path);args=ap.parse_args()
D=dt.date.fromisoformat;DAY=dt.timedelta(days=1);W=7*DAY
sha=lambda b:hashlib.sha256(b).hexdigest()
def read(n):
 b=(ROOT/n).read_bytes()
 if n.endswith('.gz'):b=gzip.decompress(b)
 return list(csv.DictReader(io.StringIO(b.decode())))
def loc(n):return read('data/collection_30/'+n)
def j(n):return json.loads((OUT/n).read_text())
def near(a,b,tol=5e-7):assert math.isclose(float(a),float(b),abs_tol=tol,rel_tol=1e-9),(a,b)
def yes(x):return x=='True'
a,m=j('market_acquisition_manifest.json'),j('market_analysis_manifest.json')
for z in (a,m):
 for n,h in z['input_hashes'].items():assert sha((ROOT/n).read_bytes())==h,n
 for x in z['outputs']:
  b=(OUT/x['file']).read_bytes();assert sha(b)==x['sha256'] and len(b)==x['bytes'] and len(loc(x['file']))==x['rows']
R=loc('market_periods.csv.gz');assert len(R)==800
P={(r['frequency'],r['gpu_name'],D(r['period_end'])):r for r in R};assert len(P)==800
MODELS=('H100 SXM','A100 SXM4','RTX 3090','RTX 4090','RTX 5090');TWO=MODELS[:2]
dates=sorted({d for f,g,d in P if f=='weekly'});assert len(dates)==130
assert dates==[D('2024-06-09')+i*W for i in range(130)]
for r in R:
 n=int(r['observed_count_days']);k=int(r['calendar_days'])
 assert yes(r['complete_calendar_count'])==(n==k) and n+len(list(filter(None,r['missing_dates'].split(';'))))==k
 if n:
  near(r['mean_rented_state_count'],float(r['mean_total_observed_count'])-float(r['mean_available_state_count']))
  near(r['ratio_mean_rented_to_mean_total'],float(r['mean_rented_state_count'])/float(r['mean_total_observed_count']))
  assert 0<=float(r['mean_daily_rented_share'])<=1
  assert float(r['min_daily_total_observed_count'])>0
 else:assert not r['mean_total_observed_count']
 if r['gpu_name'] in TWO:
  for s in ('rented','available'):
   assert int(r[s+'_price_observed_days'])==n
   if n:assert float(r[s+'_offer_usd_per_gpu_hour'])>0
   else:assert not r[s+'_offer_usd_per_gpu_hour']
 else:
  assert all(not r[s+'_offer_usd_per_gpu_hour'] and r[s+'_price_observed_days']=='0' for s in ('rented','available'))
# Independently aggregate from exact raw receipts, including source labels
# and explicit missing-date checks; no rerunning acquisition code.
if args.cache_root:
 C={};Q={};S={};I=collections.defaultdict(set)
 assert len(a['source_receipts'])==69
 for rec in a['source_receipts']:
  assert rec['status']=='success' and rec['http_status']==200
  p=args.cache_root/rec['cache_folder']
  b=gzip.decompress((p/rec['receipt_name'].replace('.receipt.json','.json.gz')).read_bytes())
  assert sha(b)==rec['sha256'] and len(b)==rec['bytes']
  z=json.loads(b)['data']['result'];assert sum(len(s['values']) for s in z)==rec['points'] and len(z)==rec['series']
  for s in z:
   f=s['metric'];g,state=f['gpu_name'],f['rented']
   for ts,x in s['values']:
    d=(dt.datetime.fromtimestamp(ts,dt.timezone.utc)-DAY).date();v=float(x)
    assert D(rec['first_day'])<=d<=D(rec['last_day']) and ts%86400==0 and math.isfinite(v) and v>=0
    key=(g,d,state)
    if rec['cache_folder']=='market_counts30_cache':z0=C
    else:
     assert f['verified']=='yes' and f['datacenter'] in ('yes','no') and f['gpu_count_range'] in ('1-3','4-7','8+')
     I[g,d,rec['kind']].add(f['instance'])
     key+=(f['datacenter'],f['gpu_count_range'])
     z0=S if rec['kind']=='count' else Q
    assert key not in z0;z0[key]=v
 assert len(C)==8524 and len(S)==16896 and len(Q)==16635
 by=collections.defaultdict(list)
 for k,v in S.items():by[k[:3]].append((k,v))
 assert set(by)=={k for k in C if k[0] in TWO}
 for k,v in by.items():near(math.fsum(x for _,x in v),C[k],1e-8)
 daily={}
 for g,d,state in C:
  if state!='yes':continue
  r=C[g,d,'yes'];u=C[g,d,'no'];assert r+u>0
  row={'r':r,'a':u,'total':r+u,'share':r/(r+u)}
  if g in TWO:
   assert len(I[g,d,'count'])==1 and I[g,d,'count']==I[g,d,'p50']
   row['instance']=next(iter(I[g,d,'count']))
   for state,label in [('yes','rented'),('no','available')]:
    c=[(k,x) for k,x in by[g,d,state] if x>0]
    assert all(k in Q and 0<Q[k] and Q[k]!=128 for k,x in c)
    row[label]=math.fsum(x*Q[k] for k,x in c)/math.fsum(x for k,x in c)
  daily[g,d]=row
 assert len(daily)==4262 and sum(g in TWO for g,d in daily)==1798
 for r in R:
  g=r['gpu_name'];start,end=map(D,(r['period_start'],r['period_end']))
  ds=[start+i*DAY for i in range((end-start).days+1)]
  v=[daily[g,d] for d in ds if (g,d) in daily]
  assert int(r['observed_count_days'])==len(v) and r['missing_dates']==';'.join(str(d) for d in ds if (g,d) not in daily)
  if not v:continue
  for x,k in [('mean_rented_state_count','r'),('mean_available_state_count','a'),('mean_total_observed_count','total'),('mean_daily_rented_share','share')]:near(r[x],math.fsum(z[k] for z in v)/len(v))
  near(r['min_daily_total_observed_count'],min(z['total'] for z in v))
  near(r['ratio_mean_rented_to_mean_total'],math.fsum(z['r'] for z in v)/math.fsum(z['total'] for z in v))
  if g in TWO:
   for s in ('rented','available'):near(r[s+'_offer_usd_per_gpu_hour'],math.fsum(z[s] for z in v)/len(v))
   assert r['stratum_source_instances']==';'.join(sorted({z['instance'] for z in v}))
 for r in loc('daily_count_coverage.csv'):
  g=r['gpu_name'];ds=sorted(d for m,d in daily if m==g)
  assert len(ds)==int(r['paired_state_observed_days']) and str(ds[0])==r['first_observed_day'] and str(ds[-1])==r['last_observed_day']
  miss=[ds[0]+i*DAY for i in range((ds[-1]-ds[0]).days+1) if (g,ds[0]+i*DAY) not in daily]
  assert ';'.join(map(str,miss))==r['missing_after_first_observation_dates']
 for r in loc('source_instance_ranges.csv'):
  ds=sorted(d for (g,d),v in daily.items() if g==r['gpu_name'] and v.get('instance')==r['source_instance'])
  assert len(ds)==int(r['observed_days']) and str(ds[0])==r['first_day'] and str(ds[-1])==r['last_day']
 print('PASS: 69 raw receipts; 8524 count points; 33531 stratum points; all 800 aggregate rows, missing dates and instance ranges independently reconstructed')
# Compare the frozen monthly Huang figures to the new aggregate columns.
H={(r['gpu_name'],r['calendar_month']):r for r in read('data/collection_19/realized_gpu_monthly.csv') if r['partial_month_possible']=='False'}
M={(r['gpu_name'],r['period_start'][:7]):r for r in R if r['frequency']=='monthly'}
hr=loc('huang_reconciliation.csv');assert len(hr)==117
for r in hr:
 k=r['gpu_name'],r['month'];z=M[k];x=H[k]
 near(r['difference_share_pp'],100*(float(z['mean_daily_rented_share'])-float(x['utilization_share'])))
 if k[0] in TWO:near(r['price_difference_pct'],100*(float(z['rented_offer_usd_per_gpu_hour'])/float(x['rental_usd_per_gpu_hour'])-1))
 else:assert not r['price_difference_pct']
def get(g,d):return P['weekly',g,d]
def good(g,d,days=7,minimum=0):
 if ('weekly',g,d) not in P:return False
 r=get(g,d)
 return int(r['observed_count_days'])>=days and float(r['min_daily_total_observed_count'])>=minimum and (g not in TWO or all(int(r[s+'_price_observed_days'])==int(r['observed_count_days']) for s in ('rented','available')))
def calc(g,d):
 a,b=get(g,d-W),get(g,d)
 def log(k):return 100*(math.log(float(b[k]))-math.log(float(a[k])))
 r={x:log(k) for x,k in [('total_count','mean_total_observed_count'),('rented_count','mean_rented_state_count'),('available_count','mean_available_state_count'),('rented_share_log','ratio_mean_rented_to_mean_total')]}
 r['rented_share_pp']=100*(float(b['mean_daily_rented_share'])-float(a['mean_daily_rented_share']))
 near(r['rented_count'],r['total_count']+r['rented_share_log'])
 if g in TWO:
  for x in ('rented','available'):r[x+'_offer']=log(x+'_offer_usd_per_gpu_hour')
  r['rented_minus_available_offer']=r['rented_offer']-r['available_offer']
 return r
Y={}
for policy,nd in [('complete7',7),('partial5',5)]:
 Y[policy]={(g,d):calc(g,d) for g in MODELS for d in dates[1:] if good(g,d,nd) and good(g,d-W,nd)}
c=Y['complete7'];weekly=loc('complete_weekly_changes.csv.gz');assert len(c)==len(weekly)==590
assert {(r['gpu_name'],D(r['week_ending'])) for r in weekly}==set(c)
for r in weekly:
 d=D(r['week_ending']);g=r['gpu_name'];assert str(d-W)==r['prior_week_ending'];v=c[g,d]
 for x,k in [('total_count_log_pp','total_count'),('rented_count_log_pp','rented_count'),('available_count_log_pp','available_count'),('ratio_share_log_pp','rented_share_log'),('mean_daily_share_change_pp','rented_share_pp'),('rented_offer_log_pp','rented_offer'),('available_offer_log_pp','available_offer'),('rented_minus_available_offer_log_pp','rented_minus_available_offer')]:
  if k in v:near(r[x],v[k])
  else:assert not r[x]
for r in loc('market_endpoints.csv'):
 g=r['gpu_name'];ds=[d for d in dates if good(g,d)]
 assert r['first_week_ending']==str(ds[0]) and r['last_week_ending']==str(ds[-1])
 assert int(r['complete_weeks'])==len(ds) and int(r['complete_adjacent_links'])==sum(m==g for m,d in c)
 for k in ('mean_total_observed_count','mean_rented_state_count','mean_available_state_count','mean_daily_rented_share','rented_offer_usd_per_gpu_hour','available_offer_usd_per_gpu_hour'):
  a,b=get(g,ds[0])[k],get(g,ds[-1])[k];assert r['first_'+k]==a and r['last_'+k]==b
  if a and b:near(r['change_'+k],100*(float(b)-float(a)) if k=='mean_daily_rented_share' else 100*(float(b)/float(a)-1))
  else:assert not r['change_'+k]
token={D(r['week_ending']):{'token_raw':float(r['raw_log_pp']),'token_scope_fix_timing':float(r['fix29_delay_exclude_all_log_pp'])} for r in read('data/collection_29/comparability_weekly_sensitivity.csv')}
GE={D(r['period_end']):float(r['gpu_value']) for r in read('data/collection_26/updated_source_period_panel.csv.gz') if r['gpu_source']=='gpu_economy_h100_reconstructed'}
ger={d:100*math.log(v/GE[d-W]) for d,v in GE.items() if d-W in GE}
E={D(r['week_ending']):r for r in read('data/collection_24/weekly_exposure_panel.csv.gz')}
cp24=json.loads((ROOT/'data/collection_24/manifest.json').read_text())
# Independent enumeration of all 56 co-movement comparisons.
pairs={}
def add(n,ds,fn):pairs[n]=[(d,*fn(d)) for d in sorted(ds)]
for g in TWO:
 ds=[d for x,d in c if x==g]
 for o in ('total_count','rented_count','rented_share_pp','available_count'):
  add(g+'_rented_offer_vs_'+o,ds,lambda d:(c[g,d]['rented_offer'],c[g,d][o]))
 add(g+'_rented_vs_available_offer',ds,lambda d:(c[g,d]['rented_offer'],c[g,d]['available_offer']))
 for i in ('backfill','vastai-exporter:8622'):
  dd=[d for d in ds if get(g,d)['stratum_source_instances']==get(g,d-W)['stratum_source_instances']==i]
  for o in ('total_count','rented_share_pp'):add(g+'_'+i+'_rented_offer_vs_'+o,dd,lambda d:(c[g,d]['rented_offer'],c[g,d][o]))
gp=collections.defaultdict(dict)
for r in read('data/collection_03/gpu_getdeploying_weekly.csv.gz'):
 g=r['gpu_slug'];s=r['date']
 if g in {'nvidia-a100','nvidia-h100','nvidia-h200','nvidia-b200','amd-mi300x'} and r['billing_type']=='ON_DEMAND' and not r['reservation_months'] and s<'2026-11-30' and s!='2026-07-27' and int(r['provider_count'])>=3 and float(r['provider_median_price'])>0:
  gp[g,'monday_single_capture' if s<'2026-07-27' else 'within_week_daily_aggregate'][D(s)+6*DAY]=r
for (g,reg),v in gp.items():
 ds=[d for d in v if d-W in v]
 def getlog(d,k):return 100*math.log(float(v[d][k])/float(v[d-W][k]))
 for k in ('provider_count','offering_count'):
  add(g+'_'+reg+'_price_vs_'+k,ds,lambda d:(getlog(d,'provider_median_price'),getlog(d,k)))
 if g=='nvidia-h100':
  add('h100_getdeploying_'+reg+'_vs_500farm',[d for d in ds if ('H100 SXM',d) in c],lambda d:(getlog(d,'provider_median_price'),c['H100 SXM',d]['rented_offer']))
  add('h100_getdeploying_'+reg+'_vs_economy',[d for d in ds if d in ger],lambda d:(getlog(d,'provider_median_price'),ger[d]))
add('h100_economy_vs_500farm',[d for d in ger if ('H100 SXM',d) in c],lambda d:(ger[d],c['H100 SXM',d]['rented_offer']))
add('h100_vs_a100_500farm',[d for d in dates if all((g,d) in c for g in TWO)],lambda d:(c['H100 SXM',d]['rented_offer'],c['A100 SXM4',d]['rented_offer']))
for k in ('token_raw','token_scope_fix_timing'):
 add('h100_500farm_vs_'+k,[d for d in token if ('H100 SXM',d) in c],lambda d:(c['H100 SXM',d]['rented_offer'],token[d][k]))
for g in MODELS:
 ds=[];prev={}
 for (gg,mo),v in M.items():
  if gg!=g or (g,mo) not in H or not yes(v['complete_calendar_count']):continue
  d=D(mo+'-01');p0=(d-DAY).strftime('%Y-%m')
  if (g,p0) in H and yes(M[g,p0]['complete_calendar_count']):ds.append(d);prev[d]=p0
 def monthly(d,k):
  a,b=M[g,prev[d]],M[g,d.strftime('%Y-%m')]
  price=100*math.log(float(H[g,d.strftime('%Y-%m')]['rental_usd_per_gpu_hour'])/float(H[g,prev[d]]['rental_usd_per_gpu_hour']))
  z=100*math.log(float(b['mean_total_observed_count'])/float(a['mean_total_observed_count'])) if k=='total_count_log_pp' else 100*(float(b['mean_daily_rented_share'])-float(a['mean_daily_rented_share']))
  return price,z
 for k in ('total_count_log_pp','rented_share_pp'):add(g+'_monthly_huang_price_vs_'+k,ds,lambda d:monthly(d,k))
cr=loc('market_comovement.csv');assert len(cr)==len(pairs)==56 and {r['comparison'] for r in cr}==set(pairs)
for r in cr:
 v=pairs[r['comparison']];assert len(v)==int(r['n_intervals'])
 assert r['first_period_label']==str(v[0][0]) and r['last_period_label']==str(v[-1][0])
 x=np.array([a for _,a,b in v]);y=np.array([b for _,a,b in v])
 if len(v)>=3 and np.std(x)>0 and np.std(y)>0:near(r['pearson_descriptive'],np.corrcoef(x,y)[0,1])
 else:assert not r['pearson_descriptive']
 a=np.where(abs(x)<=1e-9,0,np.sign(x));b=np.where(abs(y)<=1e-9,0,np.sign(y))
 assert int(r['same_nonzero_sign'])==int(np.sum(a*b==1)) and int(r['opposite_nonzero_sign'])==int(np.sum(a*b==-1)) and int(r['either_zero'])==int(np.sum(a*b==0))
# Rebuild support and design for every fit. No dependence on builder functions.
support={r['sample']:r for r in loc('market_sample_support.csv')};assert len(support)==6
dsmap={}
for name,r in support.items():
 lo,hi=map(D,cp24['sample_ranges'][r['base_cp24_sample']])
 ds0=[d for d in sorted(E) if lo<=d<=hi];nd=7 if r['coverage_policy']=='complete7' else 5;minimum=int(r['minimum_daily_total_count']);instance=r['source_instance_filter']
 ds=[d for d in ds0 if d in token and (r['base_cp24_sample']!='common_h100' or d in ger) and all(good(g,t,nd,minimum) and (not instance or get(g,t)['stratum_source_instances']==instance) for g in TWO for t in (d,d-W,d-2*W))]
 assert int(r['candidate_weeks'])==len(ds0) and int(r['included_weeks'])==len(ds) and r['included_week_endings']==';'.join(map(str,ds)) and r['excluded_week_endings']==';'.join(str(d) for d in ds0 if d not in ds)
 dsmap[name]=ds
assert {k:len(v) for k,v in dsmap.items()}=={'long_vast_complete':117,'h100_common_complete':85,'h100_common_partial5':86,'h100_common_min50':85,'long_backfill_only':88,'long_live_only':29}
assert dsmap['h100_common_complete']==dsmap['h100_common_min50']
des={(r['sample'],D(r['week_ending'])):r for r in loc('market_baseline_design.csv.gz')};assert len(des)==461
fits=loc('market_lag_associations.csv');assert len(fits)==200 and len({(r['sample'],r['specification'],r['outcome']) for r in fits})==200
for r in fits:
 s=r['sample'];sp=r['specification'];ds=dsmap[s];y0=Y[support[s]['coverage_policy']]
 ex='core' if sp=='core_count' else 'broad';binary=sp=='broad_presence';controls=sp=='broad_lagged_market';outcome=r['outcome']
 def count(d,k):
  v=int(E[d][ex+'_'+k+'_org_days']);return int(v>0) if binary else v
 names=['intercept','calendar_years_since_2024_06_02']+[f'{x}_lag{i}' for x in ('open','closed') for i in range(5)]+['aux_current','aux_prior4']
 if controls:names+=['h100_prior_total_count_log_pp','h100_prior_share_log_pp','a100_prior_total_count_log_pp','a100_prior_share_log_pp']
 xx=[];yy=[]
 for d in ds:
  x=[1,(d-D('2024-06-02')).days/365.25]+[count(d-i*W,k) for k in ('open','closed') for i in range(5)]+[count(d,'aux'),sum(count(d-i*W,'aux') for i in range(1,5))]
  if controls:x+=[y0[g,d-W][k] for g in TWO for k in ('total_count','rented_share_log')]
  if sp=='broad_count' and r['status']=='estimated_descriptive':
   for k,v in zip(names,x):near(des[s,d][k],v)
  xx.append(x)
  if outcome.startswith('token'):v=token[d][outcome]
  elif outcome=='h100_economy':v=ger[d]
  elif outcome.startswith('h100_minus_a100_'):
   k=outcome.removeprefix('h100_minus_a100_');v=y0['H100 SXM',d][k]-y0['A100 SXM4',d][k]
  else:
   g,k=outcome.split('_',1);v=y0['H100 SXM' if g=='h100' else 'A100 SXM4',d][k]
  yy.append(v)
 X=np.array(xx,float);y=np.array(yy,float);n,k=X.shape
 assert n==int(r['n_weeks']) and k==int(r['parameters'])
 if n<max(60,4*k):
  assert r['status']=='insufficient_support_guard' and not r['open_minus_closed'] and not r['difference_hac4_se'];continue
 assert r['status']=='estimated_descriptive'
 q,R0=np.linalg.qr(X,mode='reduced');b=np.linalg.solve(R0,q.T@y);e=y-X@b
 ri=np.linalg.solve(R0,np.eye(k));bread=ri@ri.T;z=X*e[:,None]
 v=np.array([i.startswith('open_lag') for i in names],float);w=np.array([i.startswith('closed_lag') for i in names],float);u=v-w
 near(r['open_cumulative'],v@b);near(r['closed_cumulative'],w@b);near(r['open_minus_closed'],u@b)
 near(r['r_squared'],1-float(e@e)/float((y-y.mean())@(y-y.mean())))
 t=np.array([(d-ds[0]).days//7 for d in ds]);dist=abs(t[:,None]-t[None,:])
 for L in (4,8):
  K=np.maximum(0,1-dist/(L+1));V=n/(n-k)*bread@z.T@K@z@bread;near(r[f'difference_hac{L}_se'],math.sqrt(max(0,float(u@V@u))))
assert collections.Counter(r['status'] for r in fits)=={'estimated_descriptive':182,'insufficient_support_guard':18}
print('PASS: 117 Huang reconciliation rows; 590 complete adjacent changes; 56 co-movement comparisons; 6 sample supports; 182 QR/HAC4/8 fits and 18 withheld fits')
