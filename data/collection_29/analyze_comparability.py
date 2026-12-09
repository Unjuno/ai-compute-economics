"""Scope, source-fix and timing sensitivity; official-case sample support.
No new market price reconstruction; no causal effect. NumPy 2.2.6.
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
def write(n,rows):
 s=io.StringIO(newline='');w=csv.DictWriter(s,list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows);b=s.getvalue().encode()
 (OUT/n).write_bytes(b);return {'file':n,'rows':len(rows),'bytes':len(b),'sha256':sha(b)}
def clean(r):return {k:round(float(v),10) if isinstance(v,(float,np.floating)) else v for k,v in r.items()}
L=read('data/collection_29/repricing_evidence_29.csv.gz')
fix28={(r['week_ending'],r['model_key']) for r in L if r['combined_fix_neutralization']=='True' or r['additional_fix_sensitivity']=='True'}
add={(r['week_ending'],r['model_key']) for r in L if r['cp29_additional_fix_sensitivity']=='True'}
delay={(r['week_ending'],r['model_key']) for r in L if r['delayed_listing_sensitivity']=='True'}
assert len(fix28)==146 and len(add)==3 and len(delay)==42 and not(fix28&add or fix28&delay or add&delay)
fix=fix28|add
# Source flags on each original positive key/date. Unknown output metadata
# is NOT proof of text capability; this diagnostic removes confirmed mismatches
# only. Separately exclude character family and explicit nontext/realtime lists.
flags=collections.defaultdict(set)
for r in read('data/collection_29/comparability_flags.csv.gz'):
 k=(r['model_key'],r['provider'],r['mode']);d=D(r['catalog_date'])
 for name,col in [('char','vertex_legacy_character_family'),('nontext','explicit_nontext_output_only'),('realtime','realtime_only_endpoint_list')]:
  if r[col]=='True':flags[d,k].add(name)
p=collections.defaultdict(dict)
for y in (2024,2025,2026):
 for r in read(f'data/collection_25/first_parent_price_runs_{y}.csv.gz'):
  if r['price_status']!='positive_listed':continue
  d,b=D(r['first_week_ending']),D(r['last_week_ending']);k=(r['model_key'],r['provider'],r['mode'])
  v=.75*float(r['input_usd_per_million_tokens'])+.25*float(r['output_usd_per_million_tokens'])
  while d<=b:p[d][k]=v;d+=W
assert len(p)==131
modes={
 'raw':(set(),set()),
 'fix28':(fix28,set()),
 'fix29':(fix,set()),
 'fix29_delay':(fix|delay,set()),
 'exclude_legacy_character':(set(),{'char'}),
 'exclude_nontext_realtime':(set(),{'nontext','realtime'}),
 'exclude_all_flagged':(set(),{'char','nontext','realtime'}),
 'fix29_exclude_all':(fix,{'char','nontext','realtime'}),
 'fix29_delay_exclude_all':(fix|delay,{'char','nontext','realtime'})
}
Y=collections.defaultdict(dict);cum=collections.defaultdict(float);weekly=[];exclusion_by_date={};per={}
for a,b in zip(sorted(p),sorted(p)[1:]):
 A,B=p[a],p[b];C=A.keys()&B.keys();vals={k:100*math.log(B[k]/A[k]) for k in C}
 f={k:flags.get((a,k),set())|flags.get((b,k),set()) for k in C}
 def link(ks,mask):
  by=collections.defaultdict(list)
  for k in sorted(ks):by[k[1]].append(0. if (str(b),k[0]) in mask else vals[k])
  assert len(by)>=3 and len(ks)>=20
  return st.fmean(st.fmean(x) for x in by.values()),len(by)
 r={'week_ending':str(b),'matched_keys':len(C),'excluded_character_keys':sum('char' in v for v in f.values()),'excluded_nontext_or_realtime_keys':sum(bool(v&{'nontext','realtime'}) for v in f.values()),'excluded_all_keys':sum(bool(v) for v in f.values())}
 for name,(mask,excluded) in modes.items():
  K={k for k in C if not f[k]&excluded}
  v,n=link(K,mask);Y[name][b]=v;cum[name]+=v
  r[name+'_log_pp']=v;r[name+'_index']=100*math.exp(cum[name]/100);r[name+'_remaining_keys']=len(K);r[name+'_remaining_provider_labels']=n
 # For official case co-movement comparisons, leave out the same serving
 # label, recompute denominator. No ownership mapping beyond exact label.
 for pr in ('openai','anthropic','gemini'):
  K={k for k in C if k[1]!=pr}
  per[pr,b]=link(K,set())[0]
 weekly.append(clean(r))
assert len(weekly)==130
ref={D(r['week_ending']):r for r in read('data/collection_28/record_timing_weekly_sensitivity.csv')}
for d in Y['raw']:
 for a,b in [('raw','raw'),('fix28','expanded_146_fixes')]:assert abs(Y[a][d]-float(ref[d][b+'_log_pp']))<1e-7
# Fixed broad-count design (not new statistically independent observations).
D0=read('data/collection_24/baseline_design.csv.gz')
fits=[]
for sample in ('common_h100','all_token'):
 rr=[r for r in D0 if r['sample']==sample and r['outcome']=='matched_provider']
 names=[k for k in rr[0] if k not in ('sample','outcome','week_ending','outcome_log_pp')]
 X=np.asarray([[float(r[k]) for k in names] for r in rr]);ds=[D(r['week_ending']) for r in rr];n,k=X.shape
 assert n==(92 if sample=='common_h100' else 124) and k==14
 for mode,y0 in Y.items():
  y=np.array([y0[d] for d in ds]);b,_,rank,sv=np.linalg.lstsq(X,y,rcond=None);assert rank==k and sv[0]/sv[-1]<1e8
  e=y-X@b;z=X*e[:,None];bread=np.linalg.inv(X.T@X);t=np.array([(d-ds[0]).days//7 for d in ds]);dist=abs(t[:,None]-t[None,:])
  a=np.array([v.startswith('open_lag') for v in names],float);c=np.array([v.startswith('closed_lag') for v in names],float);v=a-c
  cv={}
  for lag in (4,8):
   kernel=np.maximum(0,1-dist/(lag+1));V=n/(n-k)*bread@z.T@kernel@z@bread;cv[lag]=math.sqrt(max(0,float(v@V@v)))
  fits.append(clean({'sample':sample,'scenario':mode,'n_weeks':n,'parameters':k,'end_index':100*math.exp(cum[mode]/100),'open_log_pp':a@b,'closed_log_pp':c@b,'open_minus_closed_log_pp':v@b,'difference_hac4_se':cv[4],'difference_hac8_se':cv[8]}))
assert len(fits)==18
# Official case sample support: A strict fixed revision, B named product,
# C dated context with secondary/alias qualification. Group by provider/day
# to avoid treating two July30 rates as independent. D not included.
cases=read('data/collection_29/official_tariff_cases.csv');links=read('data/collection_29/official_case_key_links.csv')
E=read('data/collection_21/harmonized_event_register.csv.gz')
G={D(r['period_end']):float(r['gpu_value']) for r in read('data/collection_23/source_period_panel.csv.gz') if r['gpu_source']=='gpu_economy_h100_reconstructed'}
assert len(G)==99
case_rows=[];clusters=collections.defaultdict(list)
for r in cases:
 if not r['evidence_grade'].startswith(('A_','B_','C_')):continue
 d=D(r['reported_date']);we=d+(6-d.weekday())*DAY
 ks=[x for x in links if x['case_id']==r['case_id']];assert len({x['week_ending'] for x in ks})==1
 observed=D(ks[0]['week_ending'])
 old=.75*float(r['catalogue_prior_input_usd_mtok'])+.25*float(r['catalogue_prior_output_usd_mtok'])
 new=.75*float(r['catalogue_current_input_usd_mtok'])+.25*float(r['catalogue_current_output_usd_mtok'])
 case_rows.append(clean({'case_id':r['case_id'],'provider':r['serving_provider_label'],'model_identity':r['model_identity'],'evidence_grade':r['evidence_grade'],'date_basis':r['date_basis'],'reported_date':str(d),'reported_week_ending':str(we),'catalogue_observed_week_ending':str(observed),'catalogue_day_interval_min':(observed-d).days-6,'catalogue_day_interval_max':(observed-d).days,'pair_blend75_change_pct':100*(new/old-1),'catalogue_keys':len(ks),'strict_fixed_revision_eligible':r['evidence_grade'].startswith('A_'),'named_standard_rate_eligible':r['evidence_grade'].startswith(('A_','B_'))}))
 clusters[r['serving_provider_label'],d].append(r['case_id'])
# Unique provider/day context windows; not a regression. Use event reported
# date or observed week separately. Date-by not equal actual effect date.
wins=[]
def exposure(a,b):
 e=[x for x in E if str(a)<=x['event_date']<=str(b) and x['broad_role']!='out_of_scope']
 return len({x['org_day_cluster'] for x in e if x['broad_role']=='open_weight_release'}),len({x['org_day_cluster'] for x in e if x['broad_role']=='closed_service_candidate'}),len(e)
for (provider,d),ids in sorted(clusters.items()):
 q=[r for r in case_rows if r['case_id'] in ids]
 assert len({r['catalogue_observed_week_ending'] for r in q})==1
 for basis,e in [('reported_date_week',d+(6-d.weekday())*DAY),('catalogue_recorded_week',D(q[0]['catalogue_observed_week_ending']))]:
  for h in (1,5):
   a=e-W;b=e+(h-1)*W;dates=[a+i*W for i in range(1,h+1)]
   if not all(t in Y['raw'] for t in dates):continue
   o,c,n=exposure(e-6*DAY,b)
   wins.append(clean({'provider':provider,'reported_date':str(d),'case_ids':';'.join(ids),'grade_set':';'.join(sorted({r['evidence_grade'] for r in q})),'anchor_basis':basis,'anchor_week_ending':str(e),'horizon_week_links':h,'baseline_week_ending':str(a),'target_week_ending':str(b),'token_raw_pct':100*math.expm1(sum(Y['raw'][t] for t in dates)/100),'token_other_provider_label_pct':100*math.expm1(sum(per[provider,t] for t in dates)/100),'token_scope_fix_sensitivity_pct':100*math.expm1(sum(Y['fix29_delay_exclude_all'][t] for t in dates)/100),'gpu_reconstructed_h100_pct':100*(G[b]/G[a]-1) if all(t in G for t in [a,*dates]) else '', 'open_registered_org_days':o,'closed_candidate_registered_org_days':c,'all_registered_event_records':n,'interpretation':'descriptive price-rate context; reported date may be by-date; other registered events not causal controls'}))
outputs=[write('comparability_weekly_sensitivity.csv',weekly),write('comparability_lag_sensitivity.csv',fits),write('dated_rate_sample.csv',case_rows),write('dated_rate_context_windows.csv',wins)]
m={'scope':'Scope screening and official tariff case sample readiness','index_scenarios':list(modes),'end_indices':{k:100*math.exp(v/100) for k,v in cum.items()},'fix_sensitivity_keys':len(fix),'timing_sensitivity_keys':len(delay),'weekly_links':len(weekly),'fit_rows':len(fits),'dated_rate_case_rows':len(case_rows),'unique_provider_reported_days':len(clusters),'strict_fixed_revision_count':sum(r['strict_fixed_revision_eligible'] for r in case_rows),'named_standard_rate_count':sum(r['named_standard_rate_eligible'] for r in case_rows),'named_standard_rate_provider_days':len({(r['provider'],r['reported_date']) for r in case_rows if r['named_standard_rate_eligible']}),'dated_context_windows':len(wins),'runtime':{'python':sys.version.split()[0],'numpy':np.__version__,'dtype':'float64'},'input_hashes':inputs,'outputs':outputs,'limits':'Scope exclusion uses raw metadata and legacy character family; unknown output lists retained, not certified text. Neutralization is fixed-weight within link after eligibility exclusion; not actual corrected price. Named product tiers not immutable versions. A one case and B two tiers one provider/day cannot support market-wide or open-vs-closed comparison. C old price or actual date weaker. Context windows overlap, omit GPU when unavailable, no inference; exclude serving label only, not all corporate products. No causal or precise lag interpretation; monthly/Friday and GPU inputs unchanged.'}
(OUT/'analysis_manifest.json').write_text(json.dumps(m,indent=2)+'\n')
print(json.dumps({k:v for k,v in m.items() if k not in ('input_hashes','outputs')},indent=2))
for r in fits:
 if r['sample']=='common_h100':print(r['scenario'],r['end_index'],r['open_minus_closed_log_pp'],r['difference_hac4_se'])
for r in case_rows:print(r)
