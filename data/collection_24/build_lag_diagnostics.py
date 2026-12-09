"""Distributed-lag associations on unique weekly calendar observations.
No causal effects, event independence, or exact tariff-effective lag inferred.
Requires NumPy 2.2.6 (tested CPython 3.12.3/x86_64, CPU float64).
"""
from pathlib import Path
import csv,gzip,io,json,hashlib,math,datetime as dt,collections,statistics as st,sys
import numpy as np
ROOT=Path(__file__).resolve().parents[2];OUT=Path(__file__).resolve().parent
D=dt.date.fromisoformat;DAY=dt.timedelta(days=1);W=7*DAY
def sha(b):return hashlib.sha256(b).hexdigest()
inputs={}
def read(n):
 b=(ROOT/n).read_bytes();inputs[n]=sha(b)
 if n.endswith('.gz'):b=gzip.decompress(b)
 return list(csv.DictReader(io.StringIO(b.decode('utf-8-sig'))))
def write(n,rs):
 assert rs,n
 s=io.StringIO(newline='');w=csv.DictWriter(s,list(rs[0]),lineterminator='\n');w.writeheader();w.writerows(rs);b=s.getvalue().encode()
 if n.endswith('.gz'):b=gzip.compress(b,mtime=0)
 (OUT/n).write_bytes(b);return {'file':n,'rows':len(rs),'bytes':len(b),'sha256':sha(b)}
def fmt(v):
 if isinstance(v,(float,np.floating)):return round(float(v),10)
 if isinstance(v,np.integer):return int(v)
 return v
def clean(r):return {k:fmt(v) for k,v in r.items()}
def weekend(d):return d+(6-d.weekday())*DAY
def quarter(d):return f'{d.year}-Q{(d.month-1)//3+1}'
E=read('data/collection_21/harmonized_event_register.csv.gz');assert len(E)==289
T=read('data/collection_23/catalog_decomposition.csv.gz')
T0={D(x['catalog_date']):x for x in T if x['frequency']=='weekly_sunday' and float(x['input_share'])==.75}
assert len(T0)==131
dates=sorted(T0);assert dates==[dates[0]+i*W for i in range(131)]
GPU=read('data/collection_23/source_period_panel.csv.gz')
G={D(x['period_end']):float(x['gpu_value']) for x in GPU if x['gpu_source']=='gpu_economy_h100_reconstructed'}
assert len(G)==99
gr={d:100*math.log(G[d]/G[d-W]) for d in G if d-W in G};assert len(gr)==98
tar=read('data/collection_23/official_tariff_event_register.csv')
tarweek=collections.Counter(weekend(D(x['effective_date'])) for x in tar)
# Count unique developer/date groups. If the same group has both main roles, it
# contributes to both counts but mixed-cluster count is explicitly preserved.
# Auxiliary groups do not also include groups already counted in open/closed.
def exposure(role,offset):
 cal=collections.defaultdict(lambda:collections.defaultdict(set))
 for x in E:
  r=x[role]
  if r=='out_of_scope':continue
  d=D(x['event_date'])+offset*DAY
  cal[weekend(d)][x['organization'],str(d)].add(r)
 out={}
 for d in dates:
  g=list(cal[d].values());op='open_weight_release';cl='closed_service_candidate'
  out[d]={'open':sum(op in x for x in g),'closed':sum(cl in x for x in g),'aux':sum(op not in x and cl not in x for x in g),'mixed':sum(op in x and cl in x for x in g),'unique_org_days':len(g)}
  assert out[d]['open']+out[d]['closed']+out[d]['aux']-out[d]['mixed']==len(g)
 return out
ex={s:exposure(role,off) for s,role,off in [('broad','broad_role',0),('core','core_role',0),('minus1','broad_role',-1),('plus1','broad_role',1)]}
# Same time series, not one duplicated token outcome per GPU source.
Y={}
for d in dates[1:]:
 x=T0[d];r={'matched_provider':float(x['matched_provider_log_pp']),'dynamic_provider':float(x['log_change_all_provider_pp']),'entry_within_provider':float(x['entry_within_provider_log_pp']),'exit_within_provider':float(x['exit_within_provider_log_pp']),'provider_composition':float(x['provider_current_composition_log_pp'])+float(x['provider_prior_composition_log_pp']),'matched_key':float(x['matched_key_log_pp']),'dynamic_key':float(x['log_change_all_key_pp'])}
 assert abs(r['dynamic_provider']-sum(r[k] for k in ('matched_provider','entry_within_provider','exit_within_provider','provider_composition')))<1e-7
 if d in gr:r['h100_catalogue']=gr[d]
 Y[d]=r
for a in (0.,1.):
 for x in T:
  if x['frequency']=='weekly_sunday' and float(x['input_share'])==a and x['prior_catalog_date']:
   d=D(x['catalog_date'])
   for k,col in [('matched_provider','matched_provider_log_pp'),('dynamic_provider','log_change_all_provider_pp')]:
    Y[d][k+'_input'+str(int(a*100))]=float(x[col])
correction=read('data/collection_24/correction_sensitivity_weekly.csv')
assert len(correction)==130
for x in correction:
 d=D(x['week_ending']);assert abs(float(x['baseline_log_pp'])-Y[d]['matched_provider'])<1e-7
 Y[d]['matched_neutralized_explicit']=float(x['explicit_incorrect_only_log_pp'])
 Y[d]['matched_neutralized_broad']=float(x['broader_fix_labels_log_pp'])
panel=[]
for d in dates:
 x=T0[d]
 row={'week_ending':str(d),'week_start':str(d-6*DAY),'quarter':quarter(d),'known_tariff_record_count':tarweek[d],'positive_catalog_keys':x['positive_keys'],'matched_keys':x['matched_keys'],'provider_labels':x['provider_labels'],'h100_catalogue_index':G.get(d,''),'token_matched_provider_index':x['matched_provider_index'],'token_dynamic_provider_index':x['all_provider_index']}
 for s,v in ex.items():
  for k,n in v[d].items():row[s+'_'+k+'_org_days']=n
 for k in ['matched_provider','dynamic_provider','entry_within_provider','exit_within_provider','provider_composition','matched_key','dynamic_key','h100_catalogue','matched_provider_input0','dynamic_provider_input0','matched_provider_input100','dynamic_provider_input100','matched_neutralized_explicit','matched_neutralized_broad']:row[k+'_return_log_pp']=Y.get(d,{}).get(k,'')
 panel.append(clean(row))
# Fixed support for baseline/sensitivity/lead comparisons: 4 prior price returns
# and 2 subsequent price returns available. This restricts sample edges only; no
# future prices enter baseline features. Lagged outcomes are used only in AR1.
samples={}
for s,dd in [('common_h100',sorted(gr)),('all_token',sorted(Y))]:
 good=set(dd);samples[s]=[d for d in dd if all(d+i*W in good for i in range(-4,3))]
assert len(samples['common_h100'])==92 and len(samples['all_token'])==124
specs=[
 {'name':'broad_count','exposure':'broad','lags':[0,1,2,3,4],'leads':[],'time':'linear','binary':False,'ar1':False,'exclude_tariff':False},
 {'name':'core_count','exposure':'core','lags':[0,1,2,3,4],'leads':[],'time':'linear','binary':False,'ar1':False,'exclude_tariff':False},
 {'name':'date_minus1','exposure':'minus1','lags':[0,1,2,3,4],'leads':[],'time':'linear','binary':False,'ar1':False,'exclude_tariff':False},
 {'name':'date_plus1','exposure':'plus1','lags':[0,1,2,3,4],'leads':[],'time':'linear','binary':False,'ar1':False,'exclude_tariff':False},
 {'name':'presence','exposure':'broad','lags':[0,1,2,3,4],'leads':[],'time':'linear','binary':True,'ar1':False,'exclude_tariff':False},
 {'name':'quarter_fe','exposure':'broad','lags':[0,1,2,3,4],'leads':[],'time':'quarter','binary':False,'ar1':False,'exclude_tariff':False},
 {'name':'lead_placebo','exposure':'broad','lags':[0,1,2,3,4],'leads':[1,2],'time':'linear','binary':False,'ar1':False,'exclude_tariff':False},
 {'name':'prior_lags_only','exposure':'broad','lags':[1,2,3,4],'leads':[],'time':'linear','binary':False,'ar1':False,'exclude_tariff':False},
 {'name':'ar1','exposure':'broad','lags':[0,1,2,3,4],'leads':[],'time':'linear','binary':False,'ar1':True,'exclude_tariff':False},
 {'name':'exclude_known_tariff_windows','exposure':'broad','lags':[0,1,2,3,4],'leads':[],'time':'linear','binary':False,'ar1':False,'exclude_tariff':True}
]
# These are exploratory specifications; guard is an explicit reporting policy,
# not a power calculation. No significance filtering or selection of best model.
def design(dd,outcome,spec):
 if spec['exclude_tariff']:dd=[d for d in dd if not any(tarweek[d-i*W] for i in range(5))]
 exposure=ex[spec['exposure']]
 names=['intercept']
 if spec['time']=='linear':names+=['calendar_years_since_2024_06_02']
 else:
  qs=sorted({quarter(d) for d in dd});names+=['quarter_'+q for q in qs[1:]]
 for c in ('open','closed'):
  names += [f'{c}_lag{i}' for i in spec['lags']]+[f'{c}_lead{i}' for i in spec['leads']]
 names+=['aux_current','aux_prior4']
 if spec['ar1']:names+=['lagged_outcome']
 rows=[];ys=[]
 for d in dd:
  v=[1.]
  if spec['time']=='linear':v.append((d-dates[0]).days/365.25)
  else:v.extend(float(quarter(d)==q) for q in qs[1:])
  def count(t,c):
   x=exposure[t][c];return float(bool(x)) if spec['binary'] else float(x)
  for c in ('open','closed'):
   v.extend(count(d-i*W,c) for i in spec['lags']);v.extend(count(d+i*W,c) for i in spec['leads'])
  v += [count(d,'aux'),sum(count(d-i*W,'aux') for i in range(1,5))]
  if spec['ar1']:v.append(Y[d-W][outcome])
  rows.append(v);ys.append(Y[d][outcome])
 return dd,names,np.array(rows,dtype=np.float64),np.array(ys,dtype=np.float64)
def estimate(dd,X,y,guard=True):
 n,k=X.shape
 if n<k or (guard and n<max(60,4*k)):return None,'insufficient_observations_guard'
 beta,_,rank,sv=np.linalg.lstsq(X,y,rcond=None)
 if rank!=k:return None,'rank_deficient'
 cond=float(sv[0]/sv[-1])
 if cond>1e8:return None,'ill_conditioned'
 e=y-X@beta;assert float(np.max(np.abs(X.T@e)))<1e-7*max(n,1)
 bread=np.linalg.inv(X.T@X);z=X*e[:,None]
 covs={}
 pos={d:i for i,d in enumerate(dd)}
 for lag in (4,8):
  meat=z.T@z
  # Actual date separation, not adjacency after dropping tariff windows or quarters.
  for j in range(1,lag+1):
   pairs=[(i,pos[d-j*W]) for i,d in enumerate(dd) if d-j*W in pos]
   if pairs:
    u,v=zip(*pairs);s=z[list(u)].T@z[list(v)]
    meat+=(1-j/(lag+1))*(s+s.T)
  V=(n/(n-k))*bread@meat@bread;V=(V+V.T)/2
  assert np.min(np.linalg.eigvalsh(V))>=-1e-8*max(1.,np.linalg.norm(V,ord=2))
  covs[lag]=V
 return (beta,e,rank,cond,covs),'estimated_descriptive'
def lin(names,terms):
 return np.array([float(terms.get(k,0.)) for k in names],dtype=np.float64)
def contrast(beta,covs,v):
 return [float(v@beta),*(math.sqrt(max(0.,float(v@covs[L]@v))) for L in (4,8))]
def effects(names,beta,covs,lags):
 a={f'open_lag{i}':1 for i in lags};b={f'closed_lag{i}':1 for i in lags}
 av,bv=lin(names,a),lin(names,b)
 return contrast(beta,covs,av),contrast(beta,covs,bv),contrast(beta,covs,av-bv)
coefs=[];fits=[];deletions=[];des=[];baseline_fits={}
mainout=['matched_provider','dynamic_provider','entry_within_provider','exit_within_provider','provider_composition','matched_key','dynamic_key','matched_neutralized_explicit','matched_neutralized_broad']
for sample,dd0 in samples.items():
 outcomes=mainout+(['h100_catalogue'] if sample=='common_h100' else [])
 for spec in specs:
  use=outcomes if spec['name']=='broad_count' else ['matched_provider','dynamic_provider','matched_neutralized_explicit','matched_neutralized_broad']+(['h100_catalogue'] if sample=='common_h100' else [])
  # Composition identity assessed for common-design baseline only.
  for outcome in use:
   dd,names,X,y=design(dd0,outcome,spec)
   res,status=estimate(dd,X,y)
   n,k=X.shape
   row={'sample':sample,'specification':spec['name'],'outcome':outcome,'status':status,'n_weeks':n,'parameters':k,'first_week_ending':str(dd[0]) if dd else '','last_week_ending':str(dd[-1]) if dd else '','open_present_weeks':sum(ex[spec['exposure']][d]['open']>0 for d in dd),'closed_present_weeks':sum(ex[spec['exposure']][d]['closed']>0 for d in dd),'both_present_weeks':sum(ex[spec['exposure']][d]['open']>0 and ex[spec['exposure']][d]['closed']>0 for d in dd),'no_registered_weeks':sum(ex[spec['exposure']][d]['unique_org_days']==0 for d in dd),'zero_outcome_weeks':sum(abs(x)<1e-12 for x in y),'rank':'','condition_number':'','residual_rmse_log_pp':'','r_squared':'','open_cumulative_log_pp':'','open_hac4_se':'','open_hac8_se':'','closed_cumulative_log_pp':'','closed_hac4_se':'','closed_hac8_se':'','open_minus_closed_log_pp':'','difference_hac4_se':'','difference_hac8_se':'','open_lead_sum_log_pp':'','closed_lead_sum_log_pp':'','lag_set':';'.join(map(str,spec['lags'])),'lag_unit':'per presence in one week' if spec['binary'] else 'per additional unique org-day in one week'}
   if res:
    beta,e,rank,cond,covs=res
    oo,cc,df=effects(names,beta,covs,spec['lags'])
    row.update(rank=rank,condition_number=cond,residual_rmse_log_pp=float(np.sqrt(np.mean(e**2))),r_squared=1-float(e@e)/float(((y-y.mean())@(y-y.mean()))) if np.var(y)>0 else '',open_cumulative_log_pp=oo[0],open_hac4_se=oo[1],open_hac8_se=oo[2],closed_cumulative_log_pp=cc[0],closed_hac4_se=cc[1],closed_hac8_se=cc[2],open_minus_closed_log_pp=df[0],difference_hac4_se=df[1],difference_hac8_se=df[2])
    if spec['leads']:
     for c in ('open','closed'):
      row[c+'_lead_sum_log_pp']=float(lin(names,{f'{c}_lead{i}':1 for i in spec['leads']})@beta)
    for i,nm in enumerate(names):
     coefs.append(clean({'sample':sample,'specification':spec['name'],'outcome':outcome,'term':nm,'coefficient_log_pp':beta[i],'hac4_se':math.sqrt(max(0.,covs[4][i,i])),'hac8_se':math.sqrt(max(0.,covs[8][i,i]))}))
    if spec['name']=='broad_count':
     baseline_fits[sample,outcome]=(names,beta)
     # Delete one calendar quarter at a time (not a confidence interval or
     # bootstrap); preserve absolute time distances and original columns.
     for q in sorted({quarter(d) for d in dd}):
      ix=[i for i,d in enumerate(dd) if quarter(d)!=q];ds=[dd[i] for i in ix]
      z,stt=estimate(ds,X[ix],y[ix])
      rr={'sample':sample,'outcome':outcome,'omitted_quarter':q,'n_weeks':len(ix),'status':stt,'open_cumulative_log_pp':'','closed_cumulative_log_pp':'','open_minus_closed_log_pp':''}
      if z:
       b,_,_,_,cv=z;u,v,w=effects(names,b,cv,spec['lags']);rr.update(open_cumulative_log_pp=u[0],closed_cumulative_log_pp=v[0],open_minus_closed_log_pp=w[0])
      deletions.append(clean(rr))
     # Store complete baseline design and outcome once per row and outcome;
     # useful for independent verification. Names are identical in baseline.
     for d,x,yv in zip(dd,X,y):
      des.append(clean({'sample':sample,'outcome':outcome,'week_ending':str(d),'outcome_log_pp':yv,**dict(zip(names,x))}))
   fits.append(clean(row))
 # Input-share sensitivity uses same baseline design and sample, not a new
 # distinct event cohort or independent observation count.
 for outcome in ('matched_provider_input0','dynamic_provider_input0','matched_provider_input100','dynamic_provider_input100'):
  sp=specs[0];dd,names,X,y=design(dd0,outcome,sp);res,status=estimate(dd,X,y);assert res
  beta,e,rank,cond,covs=res;oo,cc,df=effects(names,beta,covs,sp['lags'])
  n,k=X.shape
  fits.append(clean({'sample':sample,'specification':'broad_count','outcome':outcome,'status':status,'n_weeks':n,'parameters':k,'first_week_ending':str(dd[0]),'last_week_ending':str(dd[-1]),'open_present_weeks':sum(ex['broad'][d]['open']>0 for d in dd),'closed_present_weeks':sum(ex['broad'][d]['closed']>0 for d in dd),'both_present_weeks':sum(ex['broad'][d]['open']>0 and ex['broad'][d]['closed']>0 for d in dd),'no_registered_weeks':sum(ex['broad'][d]['unique_org_days']==0 for d in dd),'zero_outcome_weeks':sum(abs(x)<1e-12 for x in y),'rank':rank,'condition_number':cond,'residual_rmse_log_pp':float(np.sqrt(np.mean(e**2))),'r_squared':1-float(e@e)/float((y-y.mean())@(y-y.mean())),'open_cumulative_log_pp':oo[0],'open_hac4_se':oo[1],'open_hac8_se':oo[2],'closed_cumulative_log_pp':cc[0],'closed_hac4_se':cc[1],'closed_hac8_se':cc[2],'open_minus_closed_log_pp':df[0],'difference_hac4_se':df[1],'difference_hac8_se':df[2],'open_lead_sum_log_pp':'','closed_lead_sum_log_pp':'','lag_set':'0;1;2;3;4','lag_unit':'per additional unique org-day in one week'}))
  for i,nm in enumerate(names):coefs.append(clean({'sample':sample,'specification':'broad_count','outcome':outcome,'term':nm,'coefficient_log_pp':beta[i],'hac4_se':math.sqrt(max(0.,covs[4][i,i])),'hac8_se':math.sqrt(max(0.,covs[8][i,i]))}))
# Exact accounting transfers to OLS coefficients when X is the same:
# beta(dynamic) = beta(matched)+beta(entry)+beta(exit)+beta(provider composition).
residuals={}
for s in samples:
 names,b=baseline_fits[s,'dynamic_provider']
 resid=b-sum(baseline_fits[s,k][1] for k in ('matched_provider','entry_within_provider','exit_within_provider','provider_composition'))
 assert all(baseline_fits[s,k][0]==names for k in ('matched_provider','entry_within_provider','exit_within_provider','provider_composition'))
 residuals[s]=float(np.max(np.abs(resid)));assert residuals[s]<1e-7
# Don't pool differently timed GPU series. Expose coverage and long-lag guard.
srcs=collections.defaultdict(list)
for x in GPU:srcs[x['gpu_source'],x['gpu_regime'],x['frequency']].append(D(x['period_start']))
feas=[]
for (s,r,f),ds in sorted(srcs.items()):
 ss=set(ds);step= (lambda d,i:d+i*W) if f=='weekly' else (lambda d,i:dt.date((d.year*12+d.month-1+i)//12,(d.year*12+d.month-1+i)%12+1,1))
 adj=sum(step(d,-1) in ss for d in ss)
 complete=sum(all(step(d,i) in ss for i in range(-5,3)) for d in ss)
 eligible=(s=='gpu_economy_h100_reconstructed' and r=='week_end_catalogue')
 feas.append({'gpu_source':s,'gpu_regime':r,'frequency':f,'levels':len(ss),'adjacent_change_intervals':adj,'complete_4_prior_return_2_future_return_support':complete,'used_in_weekly_long_lag_model':eligible,'reason':'supported week-end catalogue, 92 rows on common support' if eligible else 'monthly data are not weekly; separate descriptive CP23 comparison' if f=='monthly' else 'sampling regime not week-end catalogue and/or fewer than 60 complete periods; separate CP23 comparison'})
assert len(feas)==21
outputs=[write('weekly_exposure_panel.csv.gz',panel),write('lag_fit_summary.csv',fits),write('lag_coefficients.csv.gz',coefs),write('quarter_deletion_sensitivity.csv',deletions),write('baseline_design.csv.gz',des),write('source_feasibility.csv',feas)]
m={'scope':'exploratory distributed-lag associations; NO causal effect or independent event sample','parent':'5a0a1dec221baeea8efcef818a001b958826e917','event_records':len(E),'weekly_price_levels':len(dates),'h100_levels':len(G),'h100_adjacent_returns':len(gr),'common_sample_weeks':len(samples['common_h100']),'all_token_sample_weeks':len(samples['all_token']),'sample_ranges':{k:[str(v[0]),str(v[-1])] for k,v in samples.items()},'specifications':specs,'fit_attempts':len(fits),'fit_status_counts':dict(collections.Counter(x['status'] for x in fits)),'quarter_deletion_status_counts':dict(collections.Counter(x['status'] for x in deletions)),'ols_component_identity_max_abs_residual':residuals,'guard':'n >= max(60, 4*k), full column rank, condition number <= 1e8. Reporting guard only; not proof of adequate power.','hac':'Bartlett lag 4 and 8 actual calendar-week differences, score products, n/(n-k) scale. Conditional model-based descriptive SE; no p-values or causal CIs.','runtime':{'python':sys.version.split()[0],'numpy':np.__version__,'dtype':'float64','threads':'OPENBLAS_NUM_THREADS=1 recommended'},'input_hashes':inputs,'outputs':outputs,'limitations':'Counts by unique org/day within each role; mixed-role clusters count in both and not independent. Calendar data incomplete; no untreated counterfactual. Endogeneity, common shocks, selection, aliases, catalog correction, stage uncertainty and measurement error remain. Sum of distributed-lag coefficients is model-implied cumulative association of one count impulse holding regressors fixed, not an identified effect; AR1 sum is direct partial sum, not total propagated response. Prior-only and presence change estimand. Future-lead diagnostic can capture common trends and anticipation; it does not validate causality. Same-week observations not necessarily effective prices. Quarter deletion is deterministic sensitivity not a CI. Different token samples and outcomes not independent. All 16 GPU sources preserved separately; long-lag model only reconstructed H100. Known tariff exclusion is incomplete and may remove mediator, not causal adjustment. Neutralized correction outcomes are sensitivity-only; they hold matched weights fixed and remove selected maintainer-labelled changes, not true market price corrections.'}
(OUT/'manifest.json').write_text(json.dumps(m,indent=2)+'\n')
print('n',m['common_sample_weeks'],m['all_token_sample_weeks'],'fits',m['fit_attempts'],m['fit_status_counts'],'deletion',m['quarter_deletion_status_counts'])
for x in fits:
 if x['sample']=='common_h100' and x['outcome'] in ('matched_provider','dynamic_provider','h100_catalogue','matched_neutralized_explicit','matched_neutralized_broad'):
  print(x['specification'],x['outcome'],x['status'],'n',x['n_weeks'],'O',x['open_cumulative_log_pp'],'C',x['closed_cumulative_log_pp'],'O-C',x['open_minus_closed_log_pp'],'HAC4',x['difference_hac4_se'],'leads',x['open_lead_sum_log_pp'],x['closed_lead_sum_log_pp'])
