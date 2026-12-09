"""Provider-label influence and matched-price lag sensitivity.
Full leave-one-label-out, selected label-family exclusions; not ownership mapping
or causal adjustment. Python 3.12, NumPy 2.2.6 CPU float64.
"""
import csv,gzip,io,json,hashlib,math,collections,datetime as dt,statistics as st,sys
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[2];OUT=Path(__file__).resolve().parent
D=dt.date.fromisoformat;W=dt.timedelta(days=7)
inputs={}
def sha(b):return hashlib.sha256(b).hexdigest()
def read(n):
 b=(ROOT/n).read_bytes();inputs[n]=sha(b)
 if n.endswith('.gz'):b=gzip.decompress(b)
 return list(csv.DictReader(io.StringIO(b.decode())))
def write(n,r):
 s=io.StringIO(newline='');w=csv.DictWriter(s,list(r[0]),lineterminator='\n');w.writeheader();w.writerows(r);b=s.getvalue().encode()
 if n.endswith('.gz'):b=gzip.compress(b,mtime=0)
 (OUT/n).write_bytes(b);return {'file':n,'bytes':len(b),'sha256':sha(b),'rows':len(r)}
def fmt(v):return round(float(v),10) if isinstance(v,(float,np.floating)) else v
def clean(r):return {k:fmt(v) for k,v in r.items()}
p=collections.defaultdict(dict)
for y in (2024,2025,2026):
 for r in read(f'data/collection_25/first_parent_price_runs_{y}.csv.gz'):
  if r['price_status']!='positive_listed':continue
  d,e=D(r['first_week_ending']),D(r['last_week_ending']);key=(r['model_key'],r['provider'],r['mode'])
  v=.75*float(r['input_usd_per_million_tokens'])+.25*float(r['output_usd_per_million_tokens'])
  while d<=e:p[d][key]=v;d+=W
ledger=read('data/collection_27/first_parent_repricing_ledger.csv.gz')
mask={(r['week_ending'],r['model_key']) for r in ledger if r['combined_fix_neutralization']=='True'};assert len(mask)==141
# per-provider mean across stable matched keys, including unchanged.
all_labels=set();L={}
for a,b in zip(sorted(p),sorted(p)[1:]):
 by=collections.defaultdict(list);A,B=p[a],p[b]
 for k in sorted(A.keys()&B.keys()):
  z=100*math.log(B[k]/A[k]);by[k[1]].append((z,0. if (str(b),k[0]) in mask else z))
 L[str(b)]={g:(st.fmean(x[0] for x in v),st.fmean(x[1] for x in v),len(v)) for g,v in sorted(by.items())};all_labels.update(by)
assert len(L)==130
labels=sorted(all_labels)
families={'vertex_and_gemini_labels':{x for x in labels if x.startswith('vertex_ai') or x=='gemini'},'azure_labels':{x for x in labels if x.startswith('azure')},'openrouter_label':{'openrouter'},'all_aggregator_examples':{'openrouter','deepinfra','together_ai','fireworks_ai','novita'}&all_labels}
cases=[('none','none',set())]+[('leave_one_label_out',x,{x}) for x in labels]+[('selected_label_family',g,v) for g,v in families.items()]
# Fixed baseline regression design from CP24 (same samples and regressors).
design=read('data/collection_24/baseline_design.csv.gz')
X={}
for sample in ('common_h100','all_token'):
 a=[x for x in design if x['sample']==sample and x['outcome']=='matched_provider']
 names=[k for k in a[0] if k not in ('sample','outcome','week_ending','outcome_log_pp')]
 assert len(a)==(92 if sample=='common_h100' else 124)
 m=np.array([[float(x[k]) for k in names] for x in a]);ds=[x['week_ending'] for x in a]
 assert m.shape[1]==14 and np.linalg.matrix_rank(m)==len(names)
 X[sample]=(ds,m,names)
def fit(y,sample):
 ds,m,names=X[sample];Y=np.array([y[d] for d in ds],float)
 beta,_,rank,_=np.linalg.lstsq(m,Y,rcond=None);assert rank==m.shape[1]
 e=Y-m@beta;n,k=m.shape;z=m*e[:,None];bread=np.linalg.inv(m.T@m);meat=z.T@z
 for lag in range(1,5):
  s=z[lag:].T@z[:-lag];meat+=(1-lag/5)*(s+s.T)
 V=n/(n-k)*bread@meat@bread
 a=np.array([c.startswith('open_lag') for c in names],float);b=np.array([c.startswith('closed_lag') for c in names],float);d=a-b
 return clean({'open_log_pp':a@beta,'closed_log_pp':b@beta,'open_minus_closed_log_pp':d@beta,'difference_hac4_se':math.sqrt(max(0,float(d@V@d)))})
res=[]
for kind,name,exc in cases:
 for idx,mode in enumerate(('raw','expanded_fixes')):
  v={d:st.fmean(row[idx] for g,row in by.items() if g not in exc) for d,by in L.items()}
  assert all(len(set(by)-exc)>=3 for by in L.values())
  for sample in X:
   r=fit(v,sample)
   res.append(clean({'exclusion_kind':kind,'exclusion_name':name,'excluded_provider_labels':';'.join(sorted(exc)),'excluded_labels_ever':len(exc),'affected_links':sum(bool(set(by)&exc) for by in L.values()),'min_remaining_labels':min(len(set(by)-exc) for by in L.values()),'price_mode':mode,'sample':sample,'end_index':100*math.exp(sum(v.values())/100),**r}))
S=read('data/collection_27/billing_and_fix_sensitivity.csv')
modes=['raw','cp25_fixes','expanded_fixes','exclude_char_fields','exclude_vertex_gemini15','exclude_vertex_gemini15_plus_fixes']
fitrows=[]
for mode in modes:
 v={r['week_ending']:float(r[mode+'_log_pp']) for r in S}
 for sample in X:
  fitrows.append(clean({'sensitivity':mode,'sample':sample,'n_weeks':len(X[sample][0]),'end_index':float(S[-1][mode+'_index']),**fit(v,sample)}))
# Check old raw and CP25-combined baseline independently against CP25.
ref=read('data/collection_25/lag_history_sensitivity.csv')+read('data/collection_25/lag_novita_sensitivity.csv')
for r in fitrows:
 if r['sensitivity'] not in ('raw','cp25_fixes'):continue
 if r['sensitivity']=='raw':
  b=next(x for x in ref if x['sample']==r['sample'] and x['specification']=='broad_count' and x['outcome']=='matched_provider')
  v=b['first_parent_open_minus_closed_log_pp']
 else:v=next(x for x in ref if x['sample']==r['sample'] and x['specification']=='broad_count' and x['outcome']=='matched_neutralized_combined')['open_minus_closed_log_pp']
 assert math.isclose(r['open_minus_closed_log_pp'],float(v),abs_tol=1e-7)
outputs=[write('provider_exclusion_sensitivity.csv.gz',res),write('billing_lag_sensitivity.csv',fitrows)]
ranges={}
for mode in ('raw','expanded_fixes'):
 a=[x for x in res if x['price_mode']==mode and x['exclusion_kind']=='leave_one_label_out' and x['sample']=='common_h100']
 ranges[mode]={'index_min':min(a,key=lambda x:x['end_index']),'index_max':max(a,key=lambda x:x['end_index']),'contrast_min':min(a,key=lambda x:x['open_minus_closed_log_pp']),'contrast_max':max(a,key=lambda x:x['open_minus_closed_log_pp'])}
m={'scope':'Provider label influence, not market ownership or causal identification','matched_provider_labels_ever':len(labels),'exclusion_cases':len(cases),'provider_sensitivity_rows':len(res),'billing_lag_rows':len(fitrows),'ranges':ranges,'outputs':outputs,'input_hashes':inputs,'limits':'Leave one label out, recompute denominator per adjacent link; selected literal label groups are diagnostics, not corporate ownership classification. No data-dependent best-model choice. OLS fixed CP24 broad-count design, 92/124 continuous weeks, conditional HAC4, no causal or confidence claims. Source fix masks neutralize selected relative changes, do not infer historical tariffs. Endpoint comparisons at 75% input.'}
(OUT/'provider_sensitivity_manifest.json').write_text(json.dumps(m,indent=2)+'\n')
print('labels',len(labels),'cases',len(cases),'rows',len(res))
for r in fitrows:
 if r['sample']=='common_h100':print(r)
for mode,v in ranges.items():print(mode,{k:(x['exclusion_name'],x['end_index'],x['open_minus_closed_log_pp']) for k,x in v.items()})
