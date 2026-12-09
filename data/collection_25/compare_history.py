"""Compare path-filtered and pinned-main first-parent catalogue reconstruction.
No correction of provider-effective tariffs. Exact accounting and common-design
OLS sensitivity only. Requires NumPy 2.2.6, CPython 3.12 tested, CPU float64.
"""
import csv,gzip,io,json,hashlib,datetime as dt,math,collections,statistics as st,sys
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[2];OUT=Path(__file__).resolve().parent
D=dt.date.fromisoformat;W=dt.timedelta(days=7)
inputs={}
def sha(b):return hashlib.sha256(b).hexdigest()
def read(n):
 b=(ROOT/n).read_bytes();inputs[n]=sha(b)
 if n.endswith('.gz'):b=gzip.decompress(b)
 return list(csv.DictReader(io.StringIO(b.decode('utf-8-sig'))))
def j(n):
 b=(ROOT/n).read_bytes();inputs[n]=sha(b);return json.loads(b)
def write(n,rs):
 assert rs
 s=io.StringIO(newline='');w=csv.DictWriter(s,list(rs[0]),lineterminator='\n');w.writeheader();w.writerows(rs);b=s.getvalue().encode()
 if n.endswith('.gz'):b=gzip.compress(b,mtime=0)
 (OUT/n).write_bytes(b);return {'file':n,'rows':len(rs),'bytes':len(b),'sha256':sha(b)}
def fmt(x):return round(float(x),10) if isinstance(x,(float,np.floating)) else int(x) if isinstance(x,np.integer) else x
def clean(r):return {k:fmt(v) for k,v in r.items()}
fields=('provider','mode','input_usd_per_million_tokens','output_usd_per_million_tokens','price_status')
def panel(paths):
 p=collections.defaultdict(dict)
 for f in paths:
  for r in read(f):
   a,b=D(r['first_week_ending']),D(r['last_week_ending']);assert a<=b and (b-a).days%7==0
   while a<=b:
    assert r['model_key'] not in p[a];p[a][r['model_key']]=tuple(r[k] for k in fields);a+=W
 return dict(sorted(p.items()))
A=panel([f'data/collection_05/weekly_price_runs_{y}.csv.gz' for y in (2024,2025,2026)])
B=panel([f'data/collection_25/first_parent_price_runs_{y}.csv.gz' for y in (2024,2025,2026)])
dates=list(A);assert dates==list(B) and len(dates)==131 and sum(map(len,A.values()))==177805 and sum(map(len,B.values()))==177457
mf=j('data/collection_25/acquisition_manifest.json')
sn=json.loads(gzip.decompress((OUT/'first_parent_snapshot_manifest.json.gz').read_bytes()))
inputs['data/collection_25/first_parent_snapshot_manifest.json.gz']=sha((OUT/'first_parent_snapshot_manifest.json.gz').read_bytes())
diff=[];detail=[]
for d,m in zip(dates,sn):
 a,b=A[d],B[d]
 assert m['week_ending_utc']==str(d)
 changes=collections.Counter()
 for k in sorted(a.keys()|b.keys()):
  u,v=a.get(k),b.get(k)
  if u==v:continue
  kind='legacy_only' if v is None else 'first_parent_only' if u is None else 'metadata_different' if u[:2]!=v[:2] else 'status_different' if u[-1]!=v[-1] else 'tariffs_different'
  changes[kind]+=1
  detail.append({'week_ending':str(d),'model_key':k,'difference_kind':kind,**{'legacy_'+f:u[i] if u else '' for i,f in enumerate(fields)},**{'first_parent_'+f:v[i] if v else '' for i,f in enumerate(fields)}})
 diff.append({'week_ending':str(d),'legacy_commit':m['legacy_source_commit'],'first_parent_commit':m['source_commit'],'legacy_on_first_parent':m['legacy_commit_on_first_parent'],'same_commit':m['legacy_source_commit']==m['source_commit'],'same_payload':a==b,'legacy_rows':len(a),'first_parent_rows':len(b),**{k:changes[k] for k in ('legacy_only','first_parent_only','metadata_different','status_different','tariffs_different')}})
assert sum(r['same_payload'] for r in diff)==mf['same_normalized_payload']==117
# Exact CP24 key-pair correction masks transferred only when both old/new price
# pairs, provider/mode and exact week match on first-parent endpoints.
review=read('data/collection_24/upstream_fix_matches.csv')
def eligible(v):return v is not None and v[-1]=='positive_listed' and float(v[2])>0 and float(v[3])>0
def exact(v,r,side):
 return eligible(v) and v[:2]==(r['provider'],r['mode']) and all(math.isclose(float(v[i]),float(r[side+'_'+f+'_usd_mtok']),rel_tol=1e-10,abs_tol=1e-10) for i,f in [(2,'input'),(3,'output')])
classes=collections.defaultdict(set);transfer=[]
for r in review:
 d=D(r['week_ending']);k=r['model_key'];a,b=B[d-W].get(k),B[d].get(k)
 ok=exact(a,r,'prior') and exact(b,r,'current')
 if ok:classes[d,k].add(r['review_class'])
 transfer.append({'week_ending':str(d),'model_key':k,'provider':r['provider'],'upstream_commit':r['upstream_commit'],'review_class':r['review_class'],'both_weekly_endpoint_tariffs_match_first_parent':ok,'disposition':'retain_for_neutralization_sensitivity' if ok else 'not_transferable_on_exact_pairs'})
N={k for k,v in classes.items() if 'explicit_incorrect_pricing_fix' in v}
Q={k for k,v in classes.items() if v&{'explicit_incorrect_pricing_fix','maintainer_pricing_fix','registry_audit_fix','maintainer_list_price_correction'}}
assert N<=Q
# New first-parent-specific source-fix pairs; no historical tariff backdating.
nv=read('data/collection_25/novita_fix_pairs.csv')
assert len(nv)==77 and all(r['both_weekly_endpoint_pairs_exact']=='True' for r in nv)
V={(D(r['week_ending']),r['model_key']) for r in nv if r['both_weekly_endpoint_pairs_exact']=='True'}
assert len(V)==77 and not V&Q
for r in nv:
 d=D(r['week_ending']);k=r['model_key']
 assert exact(B[d-W].get(k),r,'prior') and exact(B[d].get(k),r,'current')
def logvals(a,mix):
 return {(k,v[0],v[1]):math.log(mix*float(v[2])+(1-mix)*float(v[3])) for k,v in a.items() if eligible(v)}
def pb(v,ks):
 by=collections.defaultdict(list)
 for k in sorted(ks):by[k[1]].append(v[k])
 return st.fmean(st.fmean(by[k]) for k in sorted(by))
def avg(v,ks):return st.fmean(v[k] for k in sorted(ks))
def dec(P,label,mix):
 out=[];level=levkey=levN=levQ=levV=levQV=100.
 init=logvals(P[dates[0]],mix);bp=pb(init,set(init));bk=avg(init,set(init))
 for i,d in enumerate(dates):
  v=logvals(P[d],mix);K=set(v)
  r={'history':label,'input_share':mix,'week_ending':str(d),'catalog_rows':len(P[d]),'positive_keys':len(K),'provider_labels':len({k[1] for k in K}),'matched_keys':0,'matched_provider_labels':0,'cut_keys':0,'rise_keys':0,'unchanged_keys':0,'matched_key_log_pp':'','matched_provider_log_pp':'','dynamic_key_log_pp':'','dynamic_provider_log_pp':'','entry_within_provider_log_pp':'','exit_within_provider_log_pp':'','provider_composition_log_pp':'','neutralized_explicit_log_pp':'','neutralized_broader_log_pp':'','neutralized_novita_log_pp':'','neutralized_combined_log_pp':'','matched_key_index':levkey,'matched_provider_index':level,'dynamic_key_index':100*math.exp(avg(v,K)-bk),'dynamic_provider_index':100*math.exp(pb(v,K)-bp),'neutralized_explicit_index':'','neutralized_broader_index':'','neutralized_novita_index':'','neutralized_combined_index':''}
  if i:
   u=logvals(P[dates[i-1]],mix);J=set(u);C=J&K;mp={k[1] for k in C}
   assert len(C)>=20 and len(mp)>=3
   x={k:v[k]-u[k] for k in C}
   matchk=avg(x,C);matchp=pb(x,C)
   cnew={k for k in K if k[1] in mp};cold={k for k in J if k[1] in mp}
   ent=pb(v,cnew)-pb(v,C);ex=pb(u,C)-pb(u,cold)
   comp=pb(v,K)-pb(v,cnew)+pb(u,cold)-pb(u,J)
   dyn=pb(v,K)-pb(u,J);assert abs(dyn-matchp-ent-ex-comp)<1e-10
   level*=math.exp(matchp);levkey*=math.exp(matchk)
   r.update(matched_keys=len(C),matched_provider_labels=len(mp),cut_keys=sum(z< -1e-12 for z in x.values()),rise_keys=sum(z>1e-12 for z in x.values()),unchanged_keys=sum(abs(z)<=1e-12 for z in x.values()),matched_key_log_pp=100*matchk,matched_provider_log_pp=100*matchp,dynamic_key_log_pp=100*(avg(v,K)-avg(u,J)),dynamic_provider_log_pp=100*dyn,entry_within_provider_log_pp=100*ent,exit_within_provider_log_pp=100*ex,provider_composition_log_pp=100*comp,matched_key_index=levkey,matched_provider_index=level)
   if label=='first_parent' and mix==.75:
    xx={k:0. if (d,k[0]) in N else z for k,z in x.items()};zz={k:0. if (d,k[0]) in Q else z for k,z in x.items()}
    ln,lq=pb(xx,C),pb(zz,C);levN*=math.exp(ln);levQ*=math.exp(lq)
    lv=pb({k:0. if (d,k[0]) in V else z for k,z in x.items()},C);lqv=pb({k:0. if (d,k[0]) in Q|V else z for k,z in x.items()},C);levV*=math.exp(lv);levQV*=math.exp(lqv)
    r.update(neutralized_explicit_log_pp=100*ln,neutralized_broader_log_pp=100*lq,neutralized_novita_log_pp=100*lv,neutralized_combined_log_pp=100*lqv,neutralized_explicit_index=levN,neutralized_broader_index=levQ,neutralized_novita_index=levV,neutralized_combined_index=levQV)
  elif label=='first_parent' and mix==.75:r.update(neutralized_explicit_index=100.,neutralized_broader_index=100.,neutralized_novita_index=100.,neutralized_combined_index=100.)
  out.append(clean(r))
 return out
rows=[]
for label,P in [('legacy_path',A),('first_parent',B)]:
 for mix in (0.,.5,.75,1.):rows+=dec(P,label,mix)
assert len(rows)==1048
lookup={(r['history'],r['input_share'],r['week_ending']):r for r in rows}
old=read('data/collection_23/catalog_decomposition.csv.gz')
for r in old:
 mix=float(r['input_share'])
 if r['frequency']!='weekly_sunday' or mix not in (0.,.5,.75,1.):continue
 z=lookup['legacy_path',mix,r['catalog_date']]
 for k,q in [('matched_provider_index','matched_provider_index'),('matched_key_index','matched_key_index'),('dynamic_provider_index','all_provider_index'),('dynamic_key_index','all_key_index')]:assert math.isclose(float(z[k]),float(r[q]),abs_tol=1e-7)
 assert int(r['matched_keys'])==z['matched_keys']
# Retest exactly the CP24 model definitions and sample dates; source history is
# the only new outcome difference. AR1 reuses the corresponding history outcome.
P={D(r['week_ending']):r for r in read('data/collection_24/weekly_exposure_panel.csv.gz')}
m24=j('data/collection_24/manifest.json');s24=read('data/collection_24/lag_fit_summary.csv')
ref={(r['sample'],r['specification'],r['outcome']):r for r in s24}
specs=m24['specifications']
Y={}
for h in ('legacy_path','first_parent'):
 for d in dates[1:]:
  r=lookup[h,.75,str(d)]
  for o,c in [('matched_provider','matched_provider_log_pp'),('dynamic_provider','dynamic_provider_log_pp')]:Y[h,d,o]=r[c]
  if h=='first_parent':
   Y[h,d,'matched_neutralized_explicit']=r['neutralized_explicit_log_pp'];Y[h,d,'matched_neutralized_broad']=r['neutralized_broader_log_pp'];Y[h,d,'matched_neutralized_novita']=r['neutralized_novita_log_pp'];Y[h,d,'matched_neutralized_combined']=r['neutralized_combined_log_pp']
  else:
   for o in ('matched_neutralized_explicit','matched_neutralized_broad'):Y[h,d,o]=float(P[d][o+'_return_log_pp'])
def quarter(d):return f'{d.year}-Q{(d.month-1)//3+1}'
def design(ds,spec,h,o):
 if spec['exclude_tariff']:ds=[d for d in ds if not any(int(P[d-i*W]['known_tariff_record_count']) for i in range(5))]
 qs=sorted({quarter(d) for d in ds});names=['intercept']+(['calendar_years_since_2024_06_02'] if spec['time']=='linear' else ['quarter_'+v for v in qs[1:]])
 for c in ('open','closed'):names += [f'{c}_lag{i}' for i in spec['lags']]+[f'{c}_lead{i}' for i in spec['leads']]
 names+=['aux_current','aux_prior4']+(['lagged_outcome'] if spec['ar1'] else [])
 X=[];y=[]
 for d in ds:
  def count(d,k):
   v=int(P[d][spec['exposure']+'_'+k+'_org_days']);return int(v>0) if spec['binary'] else v
  v=[1.,(d-dates[0]).days/365.25] if spec['time']=='linear' else [1.]+[int(quarter(d)==z) for z in qs[1:]]
  for c in ('open','closed'):v += [count(d-i*W,c) for i in spec['lags']]+[count(d+i*W,c) for i in spec['leads']]
  v += [count(d,'aux'),sum(count(d-i*W,'aux') for i in range(1,5))]
  if spec['ar1']:v+=[Y[h,d-W,o]]
  X.append(v);y.append(Y[h,d,o])
 return ds,names,np.asarray(X,dtype=float),np.asarray(y,dtype=float)
def fit(ds,X,y,names,spec):
 n,k=X.shape;assert n>=max(60,4*k)
 beta,_,rank,sv=np.linalg.lstsq(X,y,rcond=None);assert rank==k and sv[0]/sv[-1]<=1e8
 e=y-X@beta;z=X*e[:,None];bread=np.linalg.inv(X.T@X);pos={d:i for i,d in enumerate(ds)}
 cov={}
 for L in (4,8):
  meat=z.T@z
  for j in range(1,L+1):
   ps=[(i,pos[d-j*W]) for i,d in enumerate(ds) if d-j*W in pos]
   if ps:
    a,b=zip(*ps);s=z[list(a)].T@z[list(b)];meat+=(1-j/(L+1))*(s+s.T)
  cov[L]=n/(n-k)*(bread@meat@bread)
 a=np.array([nm in [f'open_lag{i}' for i in spec['lags']] for nm in names],float);b=np.array([nm in [f'closed_lag{i}' for i in spec['lags']] for nm in names],float)
 def val(v):return float(v@beta),math.sqrt(max(0.,float(v@cov[4]@v))),math.sqrt(max(0.,float(v@cov[8]@v)))
 return val(a),val(b),val(a-b)
fits=[]
for sample,limits in m24['sample_ranges'].items():
 ds=[d for d in dates if D(limits[0])<=d<=D(limits[1])]
 for spec in specs:
  for o in ('matched_provider','dynamic_provider','matched_neutralized_explicit','matched_neutralized_broad'):
   result={}
   for h in ('legacy_path','first_parent'):
    dd,names,X,y=design(ds,spec,h,o);a,b,c=fit(dd,X,y,names,spec)
    result[h]=(a,b,c)
    if h=='legacy_path':
     r=ref[sample,spec['name'],o]
     assert len(dd)==int(r['n_weeks'])
     for n,v in [('open_cumulative_log_pp',a[0]),('closed_cumulative_log_pp',b[0]),('open_minus_closed_log_pp',c[0]),('difference_hac4_se',c[1]),('difference_hac8_se',c[2])]:assert math.isclose(float(r[n]),v,abs_tol=1e-7),(sample,spec['name'],o,n)
   a,b,c=result['legacy_path'];u,v,w=result['first_parent']
   fits.append(clean({'sample':sample,'specification':spec['name'],'outcome':o,'n_weeks':len(dd),'legacy_open_log_pp':a[0],'first_parent_open_log_pp':u[0],'legacy_closed_log_pp':b[0],'first_parent_closed_log_pp':v[0],'legacy_open_minus_closed_log_pp':c[0],'first_parent_open_minus_closed_log_pp':w[0],'difference_of_contrasts_log_pp':w[0]-c[0],'legacy_difference_hac4_se':c[1],'first_parent_difference_hac4_se':w[1],'legacy_difference_hac8_se':c[2],'first_parent_difference_hac8_se':w[2]}))
assert len(fits)==80
# First-parent-specific corrections cannot be compared to a legacy history
# which lacked the January 11 Novita listing. Compare on the same first-parent
# design, before/after neutralization. Report all ten pre-existing CP24 specs.
extra=[]
for sample,limits in m24['sample_ranges'].items():
 ds=[d for d in dates if D(limits[0])<=d<=D(limits[1])]
 for spec in specs:
  for o in ('matched_neutralized_novita','matched_neutralized_combined'):
   dd,names,X,y=design(ds,spec,'first_parent',o);a,b,c=fit(dd,X,y,names,spec)
   extra.append(clean({'sample':sample,'specification':spec['name'],'outcome':o,'n_weeks':len(dd),'open_log_pp':a[0],'closed_log_pp':b[0],'open_minus_closed_log_pp':c[0],'difference_hac4_se':c[1],'difference_hac8_se':c[2]}))
assert len(extra)==40
summary=[]
for mix in (0.,.5,.75,1.):
 a=lookup['legacy_path',mix,str(dates[-1])];b=lookup['first_parent',mix,str(dates[-1])]
 for k in ('matched_key_index','matched_provider_index','dynamic_key_index','dynamic_provider_index'):
  summary.append(clean({'input_share':mix,'index_type':k,'legacy_end_index':a[k],'first_parent_end_index':b[k],'difference_index_points':b[k]-a[k]}))
outputs=[write('weekly_snapshot_comparison.csv',diff),write('snapshot_key_differences.csv.gz',detail),write('fix_mask_transfer.csv',transfer),write('history_price_indices.csv.gz',rows),write('history_index_summary.csv',summary),write('lag_history_sensitivity.csv',fits),write('lag_novita_sensitivity.csv',extra)]
z=lookup['first_parent',.75,str(dates[-1])]
report={'scope':'first-parent reconstruction versus path-filtered history, not observed historical ref state or market-effective tariff','input_hashes':inputs,'outputs':outputs,'comparison_weeks':len(dates),'changed_payload_weeks':sum(not r['same_payload'] for r in diff),'changed_key_week_rows':len(detail),'difference_kind_counts':dict(collections.Counter(r['difference_kind'] for r in detail)),'exact_fix_mask_transferred_rows':sum(r['both_weekly_endpoint_tariffs_match_first_parent'] for r in transfer),'exact_fix_mask_total':len(transfer),'explicit_neutralization_keys':len(N),'broad_neutralization_keys':len(Q),'new_novita_fix_keys':len(V),'combined_neutralization_keys':len(Q|V),'first_parent_final_75':{k:z[k] for k in ('matched_key_index','matched_provider_index','dynamic_key_index','dynamic_provider_index','neutralized_explicit_index','neutralized_broader_index','neutralized_novita_index','neutralized_combined_index')},'lag_comparisons':len(fits),'additional_novita_lag_fits':len(extra),'runtime':{'python':sys.version.split()[0],'numpy':np.__version__,'dtype':'float64'},'limits':'Current pinned main first-parent state chosen by committer date; not guaranteed original push-time main state. Same-time tariff/quantity/quality and causal identification unresolved. Exact inherited fix masks and newly audited Novita maintainer fix; no new verified market changes. Neutralization sensitivity fixes denominator and removes selected source movements; no historical repricing reconstruction. OLS uses CP24 sample and specs, conditional calendar HAC, not causality.'}
(OUT/'comparison_manifest.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({k:v for k,v in report.items() if k not in ('input_hashes','outputs')},indent=2))
for r in fits+extra:
 if r['specification']=='broad_count' and r['sample']=='common_h100':print(r)
