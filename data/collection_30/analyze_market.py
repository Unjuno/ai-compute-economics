"""Source-aligned GPU price/count diagnostics on unique calendar weeks.
No supply/demand curve identification or causal event claim. NumPy 2.2.6.
All slopes are descriptive, based on registered org/day counts and observed
marketplace state gauges, with explicit complete-week and source timing guards.
"""
from pathlib import Path
import csv,gzip,io,json,hashlib,math,statistics as st,datetime as dt,collections,sys
import numpy as np
ROOT=Path(__file__).resolve().parents[2];OUT=Path(__file__).resolve().parent
D=dt.date.fromisoformat;W=dt.timedelta(days=7);DAY=dt.timedelta(days=1)
inputs={}
def sha(b):return hashlib.sha256(b).hexdigest()
def read(n):
 b=(ROOT/n).read_bytes();inputs[n]=sha(b)
 if n.endswith('.gz'):b=gzip.decompress(b)
 return list(csv.DictReader(io.StringIO(b.decode())))
def write(n,rs):
 assert rs
 s=io.StringIO(newline='');w=csv.DictWriter(s,list(rs[0]),lineterminator='\n');w.writeheader();w.writerows(rs);b=s.getvalue().encode()
 if n.endswith('.gz'):b=gzip.compress(b,mtime=0)
 (OUT/n).write_bytes(b);return {'file':n,'rows':len(rs),'bytes':len(b),'sha256':sha(b)}
def clean(r):return {k:round(float(v),10) if isinstance(v,(float,np.floating)) else int(v) if isinstance(v,np.integer) else v for k,v in r.items()}
periods=read('data/collection_30/market_periods.csv.gz');assert len(periods)==800
P={(r['gpu_name'],D(r['period_end'])):r for r in periods if r['frequency']=='weekly'}
MODELS=('H100 SXM','A100 SXM4','RTX 3090','RTX 4090','RTX 5090')
TWO=MODELS[:2]
dates=sorted({d for g,d in P});assert len(dates)==130
def val(g,d,k):return float(P[g,d][k])
def good(g,d,min_days=7,min_count=0,price=False):
 r=P.get((g,d))
 if not r or int(r['observed_count_days'])<min_days or float(r['min_daily_total_observed_count'])<min_count:return False
 if price and any(int(r[s+'_price_observed_days'])!=int(r['observed_count_days']) for s in ('rented','available')):return False
 return True
def delta(g,d,k):return 100*math.log(val(g,d,k)/val(g,d-W,k))
def returns(g,d):
 r={'total_count':delta(g,d,'mean_total_observed_count'),'rented_count':delta(g,d,'mean_rented_state_count'),'available_count':delta(g,d,'mean_available_state_count'),'rented_share_log':delta(g,d,'ratio_mean_rented_to_mean_total'),'rented_share_pp':100*(val(g,d,'mean_daily_rented_share')-val(g,d-W,'mean_daily_rented_share'))}
 assert abs(r['rented_count']-r['total_count']-r['rented_share_log'])<2e-7
 if g in TWO:
  for s in ('rented','available'):r[s+'_offer']=delta(g,d,s+'_offer_usd_per_gpu_hour')
  r['rented_minus_available_offer']=r['rented_offer']-r['available_offer']
 return r
# Keep strict and partial-week series independent, never bridge missing dates.
series={}
for policy,nd in [('complete7',7),('partial5',5)]:
 y={}
 for d in dates[1:]:
  for g in MODELS:
   if all(good(g,t,nd,price=g in TWO) for t in (d-W,d)):
    y[g,d]=returns(g,d)
 series[policy]=y
# Weekly per-model returns, exact observed-count identity, plus token and external GPU levels.
weekly=[]
for g in MODELS:
 for d in dates[1:]:
  if (g,d) not in series['complete7']:continue
  z=series['complete7'][g,d]
  weekly.append(clean({'gpu_name':g,'week_ending':str(d),'prior_week_ending':str(d-W),'total_count_log_pp':z['total_count'],'rented_count_log_pp':z['rented_count'],'available_count_log_pp':z['available_count'],'ratio_share_log_pp':z['rented_share_log'],'mean_daily_share_change_pp':z['rented_share_pp'],'rented_offer_log_pp':z.get('rented_offer',''),'available_offer_log_pp':z.get('available_offer',''),'rented_minus_available_offer_log_pp':z.get('rented_minus_available_offer','')}))
# GetDeploying offering/provider counts are NOT capacity. Include separate
# same-regime paired price/count diagnostic and cross-source H100 comparison.
get=read('data/collection_03/gpu_getdeploying_weekly.csv.gz')
G=collections.defaultdict(dict)
slugs={'nvidia-a100','nvidia-h100','nvidia-h200','nvidia-b200','amd-mi300x'}
for r in get:
 if r['gpu_slug'] not in slugs or r['billing_type']!='ON_DEMAND' or r['reservation_months'] or not r['date']<'2026-11-30' or r['date']=='2026-07-27' or int(r['provider_count'])<3 or float(r['provider_median_price'])<=0:continue
 d=D(r['date'])+6*DAY
 regime='monday_single_capture' if r['date']<'2026-07-27' else 'within_week_daily_aggregate'
 assert d not in G[r['gpu_slug'],regime]
 G[r['gpu_slug'],regime][d]=r
gpu=read('data/collection_26/updated_source_period_panel.csv.gz')
GE={D(r['period_end']):float(r['gpu_value']) for r in gpu if r['gpu_source']=='gpu_economy_h100_reconstructed'}
assert len(GE)==99
ger={d:100*math.log(GE[d]/GE[d-W]) for d in GE if d-W in GE}
token={D(r['week_ending']):{'token_raw':float(r['raw_log_pp']),'token_scope_fix_timing':float(r['fix29_delay_exclude_all_log_pp'])} for r in read('data/collection_29/comparability_weekly_sensitivity.csv')}
assert len(token)==130
cross=[]
def corr(v,w):return st.correlation(v,w) if len(v)>=3 and st.pstdev(v)>0 and st.pstdev(w)>0 else ''
def describe(label,paired,xname,yname,scope):
 ds=sorted(paired);a=[paired[d][0] for d in ds];b=[paired[d][1] for d in ds]
 sign=lambda x:1 if x>1e-9 else -1 if x< -1e-9 else 0
 cross.append(clean({'comparison':label,'scope':scope,'x':xname,'y':yname,'n_intervals':len(ds),'first_period_label':str(ds[0]) if ds else '','last_period_label':str(ds[-1]) if ds else '','pearson_descriptive':corr(a,b),'same_nonzero_sign':sum(sign(u)==sign(v)!=0 for u,v in zip(a,b)),'opposite_nonzero_sign':sum(sign(u)*sign(v)==-1 for u,v in zip(a,b)),'either_zero':sum(not(sign(u) and sign(v)) for u,v in zip(a,b))}))
s=series['complete7']
for g in TWO:
 ds=sorted(d for m,d in s if m==g)
 for o in ('total_count','rented_count','rented_share_pp','available_count'):
  describe(g+'_rented_offer_vs_'+o,{d:(s[g,d]['rented_offer'],s[g,d][o]) for d in ds},'rented_offer_log_pp',o if o=='rented_share_pp' else o+'_log_pp','same 500.farm market, complete adjacent weeks')
 describe(g+'_rented_vs_available_offer',{d:(s[g,d]['rented_offer'],s[g,d]['available_offer']) for d in ds},'rented_offer_log_pp','available_offer_log_pp','same 500.farm market, complete adjacent weeks')
# The public source's internal backfill/live labels change at March gap.
# Cross-source comparability is not assumed. Within-era correlations only.
for g in TWO:
 for instance in ('backfill','vastai-exporter:8622'):
  dd=[d for m,d in s if m==g and all(P[g,t]['stratum_source_instances']==instance for t in (d-W,d))]
  for o in ('total_count','rented_share_pp'):
   describe(g+'_'+instance+'_rented_offer_vs_'+o,{d:(s[g,d]['rented_offer'],s[g,d][o]) for d in dd},'rented_offer_log_pp',o if o=='rented_share_pp' else o+'_log_pp','same source instance label, complete adjacent weeks')
for (g,reg),v in sorted(G.items()):
 pairs={}
 for d,r in v.items():
  if d-W not in v:continue
  p=v[d-W]
  z=lambda k:100*math.log(float(r[k])/float(p[k]))
  pairs[d]=(z('provider_median_price'),z('provider_count'),z('offering_count'))
 for i,name in [(1,'provider_count'),(2,'offering_count')]:
  describe(g+'_'+reg+'_price_vs_'+name,{d:(v[0],v[i]) for d,v in pairs.items()},'provider_median_price_log_pp',name+'_log_pp','GetDeploying advertised listing composition, same regime')
 if g=='nvidia-h100':
  describe('h100_getdeploying_'+reg+'_vs_500farm',{d:(z[0],s['H100 SXM',d]['rented_offer']) for d,z in pairs.items() if ('H100 SXM',d) in s},'getdeploying_quote_log_pp','500farm_rented_offer_log_pp','same calendar label only; different markets/form factors/capture times')
  describe('h100_getdeploying_'+reg+'_vs_economy',{d:(z[0],ger[d]) for d,z in pairs.items() if d in ger},'getdeploying_quote_log_pp','gpu_economy_reconstructed_log_pp','same calendar label only; not synchronized')
describe('h100_economy_vs_500farm',{d:(v,s['H100 SXM',d]['rented_offer']) for d,v in ger.items() if ('H100 SXM',d) in s},'gpu_economy_reconstructed_log_pp','500farm_rented_offer_log_pp','same calendar label only; different marketplace populations and sampling')
describe('h100_vs_a100_500farm',{d:(s['H100 SXM',d]['rented_offer'],s['A100 SXM4',d]['rented_offer']) for d in dates if all((g,d) in s for g in TWO)},'h100_rented_offer_log_pp','a100_rented_offer_log_pp','same 500.farm market and calendar weeks')
for o in ('token_raw','token_scope_fix_timing'):
 describe('h100_500farm_vs_'+o,{d:(s['H100 SXM',d]['rented_offer'],t[o]) for d,t in token.items() if ('H100 SXM',d) in s},'h100_rented_offer_log_pp',o+'_log_pp','calendar label only; token catalogue observation/price-fix sensitivity')
# Same monthly source compare price and counts for all 5 GPUs using original
# Huang rented offer proxy; only complete months from both, no July partial
# and no gap bridge. Derived count from current source not independent.
H={(r['gpu_name'],r['calendar_month']):r for r in read('data/collection_19/realized_gpu_monthly.csv') if r['partial_month_possible']=='False'}
M={(r['gpu_name'],r['period_start'][:7]):r for r in periods if r['frequency']=='monthly' and r['complete_calendar_count']=='True'}
for g in MODELS:
 mm=sorted(m for x,m in M if x==g and (g,m) in H)
 pairs={}
 for m in mm:
  y,mo=map(int,m.split('-'));q=f'{y-(mo==1):04d}-{12 if mo==1 else mo-1:02d}'
  if q not in mm:continue
  a,b=M[g,q],M[g,m]
  pa,pb=float(H[g,q]['rental_usd_per_gpu_hour']),float(H[g,m]['rental_usd_per_gpu_hour'])
  pairs[D(m+'-01')]=(100*math.log(pb/pa),100*math.log(float(b['mean_total_observed_count'])/float(a['mean_total_observed_count'])),100*(float(b['mean_daily_rented_share'])-float(a['mean_daily_rented_share'])))
 for i,n in [(1,'total_count_log_pp'),(2,'rented_share_pp')]:
  describe(g+'_monthly_huang_price_vs_'+n,{d:(v[0],v[i]) for d,v in pairs.items()},'huang_monthly_rented_offer_log_pp',n,'same underlying 500.farm, complete calendar months; dates are month starts')
# Same unique calendar support; lagged stock controls use t-1 return and
# can be affected by prior events, so not causal adjustment.
E={D(r['week_ending']):r for r in read('data/collection_24/weekly_exposure_panel.csv.gz')}
cm=json.loads((ROOT/'data/collection_24/manifest.json').read_text())
inputs['data/collection_24/manifest.json']=sha((ROOT/'data/collection_24/manifest.json').read_bytes())
outcomes=[g+'_'+k for g in ('h100','a100') for k in ('rented_offer','available_offer','total_count','rented_count','rented_share_log','rented_share_pp')]+['h100_minus_a100_rented_offer','h100_minus_a100_total_count','h100_minus_a100_rented_count','h100_minus_a100_rented_share_log','token_raw','token_scope_fix_timing']
specs=[
 ('broad_count','broad',False,False),
 ('core_count','core',False,False),
 ('broad_presence','broad',True,False),
 ('broad_lagged_market','broad',False,True)]
sample_specs=[
 ('long_vast_complete','all_token','complete7',0,''),
 ('h100_common_complete','common_h100','complete7',0,''),
 ('h100_common_partial5','common_h100','partial5',0,''),
 ('h100_common_min50','common_h100','complete7',50,''),
 ('long_backfill_only','all_token','complete7',0,'backfill'),
 ('long_live_only','all_token','complete7',0,'vastai-exporter:8622')]
fits=[];design=[];supports=[];diag={}
def obs(y,d,o):
 if o in ('token_raw','token_scope_fix_timing'):return token[d][o]
 if o=='h100_economy':return ger[d]
 if o.startswith('h100_minus_a100_'):
  k=o.removeprefix('h100_minus_a100_');return y['H100 SXM',d][k]-y['A100 SXM4',d][k]
 g='H100 SXM' if o.startswith('h100_') else 'A100 SXM4';k=o.split('_',1)[1];return y[g,d][k]
def summary_fit(X,y,ds,names):
 n,k=X.shape
 if n<max(60,4*k):return None,'insufficient_support_guard'
 b,_,rank,sv=np.linalg.lstsq(X,y,rcond=None)
 if rank!=k or sv[0]/sv[-1]>1e8:return None,'rank_or_condition_guard'
 e=y-X@b;z=X*e[:,None];bread=np.linalg.inv(X.T@X);t=np.array([(d-ds[0]).days//7 for d in ds]);dist=abs(t[:,None]-t[None,:]);cov={}
 for lag in (4,8):
  kernel=np.maximum(0,1-dist/(lag+1));cov[lag]=n/(n-k)*bread@z.T@kernel@z@bread
 v0=np.array([x.startswith('open_lag') for x in names],float);v1=np.array([x.startswith('closed_lag') for x in names],float);v=v0-v1
 return {'open_cumulative':v0@b,'closed_cumulative':v1@b,'open_minus_closed':v@b,'difference_hac4_se':math.sqrt(max(0,float(v@cov[4]@v))),'difference_hac8_se':math.sqrt(max(0,float(v@cov[8]@v))),'r_squared':1-float(e@e)/float((y-y.mean())@(y-y.mean())) if np.var(y)>0 else '', 'condition_number':float(sv[0]/sv[-1])},'estimated_descriptive'
for sample,base,policy,min_count,instance in sample_specs:
 lo,hi=map(D,cm['sample_ranges'][base]);y=series[policy];nd=7 if policy=='complete7' else 5
 candidates=[d for d in sorted(E) if lo<=d<=hi]
 ds=[d for d in candidates if all(good(g,t,nd,min_count,True) for g in TWO for t in (d,d-W,d-2*W)) and (not instance or all(P[g,t]['stratum_source_instances']==instance for g in TWO for t in (d,d-W,d-2*W))) and d in token and (base!='common_h100' or d in ger)]
 supports.append({'sample':sample,'base_cp24_sample':base,'coverage_policy':policy,'minimum_daily_total_count':min_count,'source_instance_filter':instance,'candidate_weeks':len(candidates),'included_weeks':len(ds),'excluded_weeks':len(candidates)-len(ds),'first':str(ds[0]),'last':str(ds[-1]),'included_week_endings':';'.join(map(str,ds)),'excluded_week_endings':';'.join(str(d) for d in candidates if d not in ds)})
 oo=outcomes+(['h100_economy'] if base=='common_h100' else [])
 for name,ex,binary,controls in specs:
  # A common price/count design. Secondary coverage variants use broad only.
  if sample not in ('long_vast_complete','h100_common_complete') and name!='broad_count':continue
  # Restrict auxiliary controlled specification to price outcomes and tokens.
  use=oo if not controls else [o for o in oo if 'offer' in o or o.startswith('token') or o=='h100_economy']
  names=['intercept','calendar_years_since_2024_06_02']+[f'{c}_lag{i}' for c in ('open','closed') for i in range(5)]+['aux_current','aux_prior4']
  if controls:names+=['h100_prior_total_count_log_pp','h100_prior_share_log_pp','a100_prior_total_count_log_pp','a100_prior_share_log_pp']
  XX=[]
  for d in ds:
   def count(t,c):
    v=int(E[t][ex+'_'+c+'_org_days']);return float(bool(v)) if binary else float(v)
   v=[1.,(d-D('2024-06-02')).days/365.25]+[count(d-i*W,c) for c in ('open','closed') for i in range(5)]+[count(d,'aux'),sum(count(d-i*W,'aux') for i in range(1,5))]
   if controls:
    v.extend(y[g,d-W][k] for g in TWO for k in ('total_count','rented_share_log'))
   XX.append(v)
  X=np.asarray(XX,float)
  for o in use:
   yy=np.array([obs(y,d,o) for d in ds],float)
   result,status=summary_fit(X,yy,ds,names)
   unit='share_percentage_points_per_presence' if o.endswith('rented_share_pp') and binary else 'share_percentage_points_per_org_day' if o.endswith('rented_share_pp') else 'log_points_per_presence' if binary else 'log_points_per_org_day'
   row={'sample':sample,'specification':name,'outcome':o,'unit':unit,'n_weeks':len(ds),'parameters':X.shape[1],'status':status}
   row.update(result or {k:'' for k in ('open_cumulative','closed_cumulative','open_minus_closed','difference_hac4_se','difference_hac8_se','r_squared','condition_number')})
   fits.append(clean(row))
   if status=='estimated_descriptive' and name=='broad_count' and o==use[0]:
    for d,v in zip(ds,X):design.append(clean({'sample':sample,'week_ending':str(d),**dict(zip(names,v))}))
 # Linear decomposition on same-X, same sample, no rounding beyond display.
 a={r['outcome']:r for r in fits if r['sample']==sample and r['specification']=='broad_count' and r['status']=='estimated_descriptive'}
 for g in ('h100','a100','h100_minus_a100'):
  if g+'_rented_count' not in a:continue
  for k in ('open_cumulative','closed_cumulative','open_minus_closed'):
   v=float(a[g+'_rented_count'][k])-float(a[g+'_total_count'][k])-float(a[g+'_rented_share_log'][k])
   assert abs(v)<1e-7
   diag[sample+'_'+g+'_'+k]=v
# First/last complete period summary, not growth of market universe.
endpoints=[]
for g in MODELS:
 ds=[d for d in dates if good(g,d,7,price=g in TWO)];a,b=ds[0],ds[-1]
 z={'gpu_name':g,'first_week_ending':str(a),'last_week_ending':str(b),'complete_weeks':len(ds),'complete_adjacent_links':sum((g,d) in s for d in dates)}
 for k in ('mean_total_observed_count','mean_rented_state_count','mean_available_state_count','mean_daily_rented_share','rented_offer_usd_per_gpu_hour','available_offer_usd_per_gpu_hour'):
  z['first_'+k]=P[g,a][k];z['last_'+k]=P[g,b][k]
  if P[g,a][k] and P[g,b][k]:
   z['change_'+k]=100*(val(g,b,k)-val(g,a,k)) if k=='mean_daily_rented_share' else 100*(val(g,b,k)/val(g,a,k)-1)
  else:z['change_'+k]=''
 endpoints.append(clean(z))
outputs=[write('complete_weekly_changes.csv.gz',weekly),write('market_endpoints.csv',endpoints),write('market_comovement.csv',cross),write('market_sample_support.csv',supports),write('market_lag_associations.csv',fits),write('market_baseline_design.csv.gz',design)]
m={'scope':'Observed marketplace state counts and offer-price association diagnostics','input_hashes':inputs,'outputs':outputs,'complete_weekly_changes':len(weekly),'cross_source_and_within_source_comparisons':len(cross),'fit_status_counts':dict(collections.Counter(r['status'] for r in fits)),'fit_rows':len(fits),'baseline_design_unique_rows':len(design),'samples':[{k:v for k,v in r.items() if not k.endswith('week_endings')} for r in supports],'decomposition_regression_max_abs_residual':max(map(abs,diag.values())) if diag else None,'runtime':{'python':sys.version.split()[0],'numpy':np.__version__,'dtype':'float64'},'limits':'Quantity is observed verified labelled GPU stock/rental state, not market supply curve or compute demand; price daily count-weighted stratum p50, not contract rate. Complete adjacent weeks only, partial5/min50 and source-instance sensitivity; missing days not zero. Backfill-only and live-only samples separate; live-only guard can withhold estimates. CP24 calendar exposures fixed. No independent observations across outcomes/specs. Lagged stock/share controls descriptive, may themselves be affected by prior events. H100-A100 not a causal control group. GetDeploying counts listing composition, not capacity; source comparisons same calendar labels not synchrony. HAC4/8 calendar-distance conditional SE, not causal CI. No market causal effect or exact lag.'}
(OUT/'market_analysis_manifest.json').write_text(json.dumps(m,indent=2)+'\n')
print('rows',len(weekly),'corr',len(cross),'fits',len(fits),m['fit_status_counts'])
for r in supports:print('support',{k:v for k,v in r.items() if not k.endswith('week_endings')})
for r in cross:
 if r['comparison'] in ('h100_economy_vs_500farm','h100_vs_a100_500farm','h100_500farm_vs_token_raw','h100_500farm_vs_token_scope_fix_timing') or ('H100 SXM' in r['comparison'] and 'monthly' not in r['comparison']):print('corr',r)
for r in fits:
 if r['sample']=='h100_common_complete' and r['specification'] in ('broad_count','core_count','broad_lagged_market') and r['outcome'] in ('h100_rented_offer','a100_rented_offer','h100_total_count','h100_rented_count','h100_rented_share_log','h100_minus_a100_rented_offer','h100_economy','token_raw','token_scope_fix_timing'):print(r)
