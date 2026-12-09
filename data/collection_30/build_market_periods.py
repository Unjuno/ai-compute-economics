"""Build source-aligned rental-state count and offer-price proxy aggregates.
Raw data are public-dashboard aggregate source responses, retained locally.
All derived periods label actual UTC day support; no fill, zero-imputation or splice.
Usage: python build_market_periods.py CACHE_ROOT
"""
from pathlib import Path
import csv,gzip,io,json,hashlib,datetime as dt,collections,statistics as st,math,sys
ROOT=Path(__file__).resolve().parents[2];OUT=Path(__file__).resolve().parent
CACHE=Path(sys.argv[1]);D=dt.date.fromisoformat;DAY=dt.timedelta(days=1);W=7*DAY
START,END=D('2024-06-01'),D('2026-11-29')
MODELS=('A100 SXM4','H100 SXM','RTX 3090','RTX 4090','RTX 5090')
TWO={'A100 SXM4','H100 SXM'}
sha=lambda b:hashlib.sha256(b).hexdigest()
def write(n,rs):
 s=io.StringIO(newline='');w=csv.DictWriter(s,list(rs[0]),lineterminator='\n');w.writeheader();w.writerows(rs);b=s.getvalue().encode()
 if n.endswith('.gz'):b=gzip.compress(b,mtime=0)
 (OUT/n).write_bytes(b);return {'file':n,'rows':len(rs),'bytes':len(b),'sha256':sha(b)}
def fmt(x):return round(x,10) if isinstance(x,float) else x
def clean(r):return {k:fmt(v) for k,v in r.items()}
receipts=[];counts={};strata={};prices={};series_labels=collections.Counter();day_instances=collections.defaultdict(set)
def load(folder,istrata):
 p=CACHE/folder
 for f in sorted(p.glob('*.receipt.json')):
  r=json.loads(f.read_text());receipts.append({'cache_folder':folder,'receipt_name':f.name,**r})
  assert r['status']=='success'
  b=gzip.decompress((p/f.name.replace('.receipt.json','.json.gz')).read_bytes())
  assert len(b)==r['bytes'] and sha(b)==r['sha256']
  j=json.loads(b);assert j['status']=='success' and j['data']['resultType']=='matrix'
  R=j['data']['result'];assert len(R)==r['series'] and sum(len(s['values']) for s in R)==r['points']
  for s in R:
   m=s['metric'];g,state=m['gpu_name'],m['rented'];assert g in MODELS and state in ('yes','no')
   if istrata:
    assert g in TWO and m['verified']=='yes' and m['datacenter'] in ('yes','no') and m['gpu_count_range'] in ('1-3','4-7','8+')
    series_labels[r['kind'],m.get('instance',''),m.get('job','')]+=1
   for ts,val in s['values']:
    d=(dt.datetime.fromtimestamp(ts,dt.timezone.utc)-DAY).date()
    assert ts%86400==0 and D(r['first_day'])<=d<=D(r['last_day']) and START<=d<=END
    x=float(val);assert math.isfinite(x) and x>=0
    k=(g,d,state)
    if istrata:
     day_instances[g,d,r['kind']].add(m.get('instance',''))
     k+= (m['datacenter'],m['gpu_count_range'])
     z=strata if r['kind']=='count' else prices
    else:z=counts
    assert k not in z,('duplicate daily stratum',k)
    z[k]=x
load('market_counts30_cache',False);load('market_strata30_cache',True)
assert len(receipts)==69 and len(counts)==8524 and len(strata)+len(prices)==33531
# Reconcile server aggregate to separate stratum response. Never sum 'any'.
by=collections.defaultdict(dict);pr=collections.defaultdict(dict)
for k,v in strata.items():by[k[:3]][k[3:]]=v
for k,v in prices.items():pr[k[:3]][k[3:]]=v
assert set(by)=={k for k in counts if k[0] in TWO}
max_diff=max(abs(sum(v.values())-counts[k]) for k,v in by.items())
assert max_diff<1e-8
days=[START+i*DAY for i in range((END-START).days+1)]
daily={};bad=collections.Counter();availability=[]
for g in MODELS:
 missing=[];first=None;last=None
 for d in days:
  keys=[(g,d,state) for state in ('yes','no')]
  if not all(k in counts for k in keys):
   assert not any(k in counts for k in keys),'one-state gap'
   missing.append(str(d));continue
  first=first or d;last=d
  r,a=[counts[k] for k in keys];assert r+a>0
  x={'rented':r,'available':a,'total':r+a,'share':r/(r+a)}
  if g in TWO:
   for k,label in zip(keys,('rented','available')):
    c=by[k];q=pr.get(k,{})
    # Daily means of stratum p50s weighted by daily mean counted GPUs;
    # all positive-count strata must have positive non-sentinel price.
    ks={j for j,v in c.items() if v>0 and j in q and 0<q[j] and q[j]!=128.}
    n=sum(c.values());assert n>0
    cov=sum(c[j] for j in ks)/n
    x[label+'_covered_count_share']=cov
    if cov>=1-1e-10:x[label+'_offer']=sum(c[j]*q[j] for j in ks)/sum(c[j] for j in ks)
    else:bad[label+'_incomplete_price_count_coverage']+=1
    bad['positive_count_strata_missing_valid_price']+=sum(v>0 and j not in ks for j,v in c.items())
    bad['price_strata_without_count_row']+=len(q.keys()-c.keys())
    bad['zero_count_strata']+=sum(v==0 for v in c.values())
  daily[g,d]=x
 observed=[d for d in days if (g,d) in daily]
 gap=[s for s in missing if D(s)>=first]
 availability.append({'gpu_name':g,'requested_days':len(days),'paired_state_observed_days':len(observed),'first_observed_day':str(first),'last_observed_day':str(last),'pre_first_observation_days':sum(D(s)<first for s in missing),'missing_after_first_observation_days':len(gap),'missing_after_first_observation_dates':';'.join(gap)})
assert len(daily)==4262
instance_dates=collections.defaultdict(list)
for g,d in daily:
 if g not in TWO:continue
 c=day_instances[g,d,'count'];p0=day_instances[g,d,'p50']
 assert len(c)==len(p0)==1 and c==p0
 instance=next(iter(c))
 daily[g,d]['instance']=instance
 instance_dates[g,instance].append(d)
ranges=[{'gpu_name':g,'source_instance':i,'observed_days':len(v),'first_day':str(min(v)),'last_day':str(max(v))} for (g,i),v in sorted(instance_dates.items())]
assert len(ranges)==4
# Only complete weeks are used in primary weekly analysis; retain partial
# rows with missing dates for >=5-day coverage sensitivity and audit.
def shiftmonth(d,n):
 y,m=divmod(d.year*12+d.month-1+n,12);return dt.date(y,m+1,1)
periods=[]
for frequency in ('weekly','monthly'):
 starts=[];d=D('2024-06-03') if frequency=='weekly' else START.replace(day=1)
 while d<=END:
  b=d+6*DAY if frequency=='weekly' else shiftmonth(d,1)-DAY
  starts.append((d,b));d=b+DAY
 for g in MODELS:
  for a,b in starts:
   ds=[a+i*DAY for i in range((b-a).days+1)]
   obs=[daily[g,d] for d in ds if (g,d) in daily]
   misses=[str(d) for d in ds if (g,d) not in daily]
   r={'frequency':frequency,'gpu_name':g,'period_start':str(a),'period_end':str(b),'calendar_days':len(ds),'observed_count_days':len(obs),'complete_calendar_count':len(obs)==len(ds),'missing_dates':';'.join(misses),'mean_rented_state_count':st.fmean(x['rented'] for x in obs) if obs else '', 'mean_available_state_count':st.fmean(x['available'] for x in obs) if obs else '', 'mean_total_observed_count':st.fmean(x['total'] for x in obs) if obs else '', 'mean_daily_rented_share':st.fmean(x['share'] for x in obs) if obs else '', 'ratio_mean_rented_to_mean_total':sum(x['rented'] for x in obs)/sum(x['total'] for x in obs) if obs else '', 'min_daily_total_observed_count':min(x['total'] for x in obs) if obs else ''}
   for state in ('rented','available'):
    v=[x[state+'_offer'] for x in obs if state+'_offer' in x]
    r[state+'_price_observed_days']=len(v)
    r[state+'_offer_usd_per_gpu_hour']=st.fmean(v) if v else ''
   r['stratum_source_instances']=';'.join(sorted({x['instance'] for x in obs if 'instance' in x}))
   r['price_scope']='weighted mean of stratum daily p50 offers; not invoice' if g in TWO else 'count only'
   periods.append(clean(r))
assert len(periods)==5*(130+30)
# Reconcile original Huang v1.6.1 derived monthly price/share; compare only
# month labels and observed daily support, not independent market evidence.
hfile=ROOT/'data/collection_19/realized_gpu_monthly.csv'
h=list(csv.DictReader(hfile.open()));P={(r['gpu_name'],r['period_start'][:7]):r for r in periods if r['frequency']=='monthly'}
comparisons=[]
for r in h:
 if r['partial_month_possible']=='True':continue
 z=P[r['gpu_name'],r['calendar_month']]
 if not z['observed_count_days']:continue
 q=float(r['utilization_share']);u=z['mean_daily_rented_share']
 price=float(r['rental_usd_per_gpu_hour'])
 comparisons.append(clean({'gpu_name':r['gpu_name'],'month':r['calendar_month'],'observed_count_days':z['observed_count_days'],'calendar_days':z['calendar_days'],'huang_rental_state_share':q,'reacquired_mean_daily_rented_share':u,'difference_share_pp':100*(u-q),'huang_rented_offer_proxy_usd_per_gpu_hour':price,'reacquired_rented_offer_proxy_usd_per_gpu_hour':z['rented_offer_usd_per_gpu_hour'],'price_difference_pct':100*(z['rented_offer_usd_per_gpu_hour']/price-1) if z['rented_offer_usd_per_gpu_hour']!='' else '', 'same_upstream_not_independent':True}))
outputs=[write('market_periods.csv.gz',periods),write('daily_count_coverage.csv',availability),write('huang_reconciliation.csv',comparisons),write('source_instance_ranges.csv',ranges)]
m={'source_url':'https://500.farm/vastai/charts.v2/','source_method_reference':'https://doi.org/10.5281/zenodo.22053861','source_code_commit_from_cp22':'6490c87843089edb5ecb80b60afd73e2169ade35','source_receipts':receipts,'requested_utc_days':len(days),'aggregate_count_points':len(counts),'stratum_count_points':len(strata),'stratum_price_points':len(prices),'paired_gpu_days':len(daily),'aggregate_strata_max_abs_difference_gpu_count':max_diff,'strata_quality_counts':dict(bad),'series_source_labels':[{'metric_kind':k,'instance':i,'job':j,'series_receipts':n} for (k,i,j),n in sorted(series_labels.items())],'source_instance_ranges':ranges,'period_rows':len(periods),'huang_comparison_rows':len(comparisons),'input_hashes':{'data/collection_19/realized_gpu_monthly.csv':sha(hfile.read_bytes())},'outputs':outputs,'limits':'Public 500.farm dashboard-derived aggregate metrics for verified labelled marketplace machines only, not market-wide capacity, GPU shipments, contracted demand, active compute utilization or paid price. Daily averages of count gauges, not unique physical GPUs over day; no total across different data source populations. Price is count-weighted mean of daily stratum p50s, not transaction median. No price for other GPU models in this acquisition; no missing data fill. Raw source bytes retained locally; derived weekly/monthly aggregates and factual receipts published with attribution; no explicit raw-redistribution license established. Same-source Huang comparison not independent validation.'}
(OUT/'market_acquisition_manifest.json').write_text(json.dumps(m,indent=2)+'\n')
print('periods',len(periods),'count days',len(daily),'stratum counts/prices',len(strata),len(prices),'max aggregate error',max_diff,'quality',dict(bad),'Huang rows',len(comparisons))
for z in availability:print(z)
for g in MODELS:
 a=[r for r in periods if r['gpu_name']==g and r['frequency']=='weekly' and r['complete_calendar_count']]
 print(g,'complete weeks',len(a),'first',a[0],'last',a[-1])
