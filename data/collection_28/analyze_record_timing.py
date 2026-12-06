"""Weekly record-placement sensitivities; no reconstruction of market tariff history.
Use CP24 fixed design specifications and CP27 raw weights. NumPy 2.2.6.
"""
from pathlib import Path
import csv,gzip,io,json,hashlib,math,datetime as dt,collections,sys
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
 s=io.StringIO(newline='');w=csv.DictWriter(s,list(rs[0]),lineterminator='\n');w.writeheader();w.writerows(rs);b=s.getvalue().encode()
 (OUT/n).write_bytes(b);return {'file':n,'sha256':sha(b),'bytes':len(b),'rows':len(rs)}
def clean(r):return {k:round(float(v),10) if isinstance(v,(float,np.floating)) else v for k,v in r.items()}
L=read('data/collection_28/extended_repricing_ledger.csv.gz')
assert len(L)==712
old={(x['week_ending'],x['model_key']) for x in L if x['combined_fix_neutralization']=='True'}
fix={(x['week_ending'],x['model_key']) for x in L if x['additional_fix_sensitivity']=='True'}
delay={(x['week_ending'],x['model_key']) for x in L if x['delayed_listing_sensitivity']=='True'}
assert len(old)==141 and len(fix)==5 and len(delay)==42 and not(old&fix or old&delay or fix&delay)
modes={'raw':set(),'cp27_fixes':old,'expanded_146_fixes':old|fix,'delay_only':delay,'fix_and_delay':old|fix|delay}
by=collections.defaultdict(list)
for r in L:by[r['week_ending']].append(r)
# Relocation diagnostic only: shift the already-weighted contributions of
# the two Gemini aliases from observed September 15 link to August 18 week.
# This conserves the cumulative log change; it does NOT recompute market
# basket weights at the effective date, and the two aliases are one event.
gem=[r for r in L if r['official_context_id']=='gemini-flash-20240812']
assert len(gem)==2 and {r['week_ending'] for r in gem}=={'2024-09-15'}
move=sum(float(r['weighted_contribution_log_pp']) for r in gem)
source_date='2024-09-15';dest_date='2024-08-18'
assert move<0
Y=collections.defaultdict(dict);cum=collections.defaultdict(float);out=[]
C=read('data/collection_27/billing_and_fix_sensitivity.csv');assert len(C)==130
for r in C:
 d=r['week_ending'];rr=by[d]
 base=float(r['raw_log_pp']);assert abs(base-sum(float(x['weighted_contribution_log_pp']) for x in rr))<1e-7
 row={'week_ending':d}
 for name,mask in modes.items():
  removed=sum(float(x['weighted_contribution_log_pp']) for x in rr if (d,x['model_key']) in mask)
  Y[name][D(d)]=base-removed
  cum[name]+=base-removed;row[name+'_log_pp']=base-removed;row[name+'_index']=100*math.exp(cum[name]/100)
 assert abs(Y['cp27_fixes'][D(d)]-float(r['expanded_fixes_log_pp']))<1e-7
 v=Y['expanded_146_fixes'][D(d)] + (move if d==dest_date else -move if d==source_date else 0.)
 name='fix_and_gemini_relocation'
 Y[name][D(d)]=v;cum[name]+=v;row[name+'_log_pp']=v;row[name+'_index']=100*math.exp(cum[name]/100)
 out.append(clean(row))
assert abs(cum['expanded_146_fixes']-cum['fix_and_gemini_relocation'])<1e-8
# Same CP24 exposure panel and 10 designs; no outcome-selected specification.
P={D(r['week_ending']):r for r in read('data/collection_24/weekly_exposure_panel.csv.gz')}
m24=json.loads((ROOT/'data/collection_24/manifest.json').read_text())
inputs['data/collection_24/manifest.json']=sha((ROOT/'data/collection_24/manifest.json').read_bytes())
def quarter(d):return f'{d.year}-Q{(d.month-1)//3+1}'
fits=[]
for sample,limits in m24['sample_ranges'].items():
 ds=[d for d in sorted(P) if D(limits[0])<=d<=D(limits[1])]
 for s in m24['specifications']:
  dd=[d for d in ds if not any(int(P[d-i*W]['known_tariff_record_count']) for i in range(5))] if s['exclude_tariff'] else ds
  qs=sorted({quarter(d) for d in dd});names=['intercept']+(['calendar_years_since_2024_06_02'] if s['time']=='linear' else ['quarter_'+v for v in qs[1:]])
  for c in ('open','closed'):names += [f'{c}_lag{i}' for i in s['lags']]+[f'{c}_lead{i}' for i in s['leads']]
  names+=['aux_current','aux_prior4']+(['lagged_outcome'] if s['ar1'] else [])
  for mode,series in Y.items():
   X=[];y=[]
   for d in dd:
    def count(t,k):
     v=int(P[t][s['exposure']+'_'+k+'_org_days']);return int(v>0) if s['binary'] else v
    v=[1.,(d-D('2024-06-02')).days/365.25] if s['time']=='linear' else [1.]+[int(quarter(d)==q) for q in qs[1:]]
    for c in ('open','closed'):v += [count(d-i*W,c) for i in s['lags']]+[count(d+i*W,c) for i in s['leads']]
    v += [count(d,'aux'),sum(count(d-i*W,'aux') for i in range(1,5))]
    if s['ar1']:v.append(series[d-W])
    X.append(v);y.append(series[d])
   X=np.array(X,float);y=np.array(y,float);n,k=X.shape
   beta,_,rank,sv=np.linalg.lstsq(X,y,rcond=None);assert n>=max(60,4*k) and rank==k and sv[0]/sv[-1]<=1e8
   z=X*(y-X@beta)[:,None];bread=np.linalg.inv(X.T@X);pos={d:i for i,d in enumerate(dd)}
   V={}
   for lag in (4,8):
    meat=z.T@z
    for j in range(1,lag+1):
     ps=[(i,pos[d-j*W]) for i,d in enumerate(dd) if d-j*W in pos]
     if ps:
      a,b=zip(*ps);v=z[list(a)].T@z[list(b)];meat+=(1-j/(lag+1))*(v+v.T)
    V[lag]=n/(n-k)*bread@meat@bread
   a=np.array([v in [f'open_lag{i}' for i in s['lags']] for v in names],float);b=np.array([v in [f'closed_lag{i}' for i in s['lags']] for v in names],float);v=a-b
   fits.append(clean({'sample':sample,'specification':s['name'],'scenario':mode,'n_weeks':n,'parameters':k,'open_log_pp':a@beta,'closed_log_pp':b@beta,'open_minus_closed_log_pp':v@beta,'difference_hac4_se':math.sqrt(max(0,float(v@V[4]@v))),'difference_hac8_se':math.sqrt(max(0,float(v@V[8]@v))),'lag_set':';'.join(map(str,s['lags'])),'lag_unit':'presence' if s['binary'] else 'org_day_count'}))
assert len(fits)==120
ref=read('data/collection_27/billing_lag_sensitivity.csv')
for r in fits:
 if r['specification']=='broad_count' and r['scenario'] in ('raw','cp27_fixes'):
  a=next(x for x in ref if x['sample']==r['sample'] and x['sensitivity']==('raw' if r['scenario']=='raw' else 'expanded_fixes'))
  assert math.isclose(float(a['open_minus_closed_log_pp']),r['open_minus_closed_log_pp'],abs_tol=1e-7)
outs=[write('record_timing_weekly_sensitivity.csv',out),write('record_timing_lag_sensitivity.csv',fits)]
m={'scope':'Fixed-weight log-change neutralization and one documented-event contribution relocation diagnostic','old_mask':len(old),'additional_fix_mask':len(fix),'expanded_fix_mask':len(old|fix),'delay_mask':len(delay),'combined_mask':len(old|fix|delay),'gemini_contribution_relocation':{'aliases':2,'economic_event_contexts':1,'observed_week_ending':source_date,'official_effective_date':'2024-08-12','relocated_week_ending':dest_date,'weighted_log_pp_relocated':move},'end_indices':{k:100*math.exp(v/100) for k,v in cum.items()},'fits':len(fits),'input_hashes':inputs,'outputs':outs,'runtime':{'python':sys.version.split()[0],'numpy':np.__version__,'dtype':'float64'},'limits':'Neutralization and relocation are separate exploratory sensitivity scenarios, not reconstructed prices. Relocation conserves total recorded contribution, does not reweight effective-date basket or assume identical alias revisions. No market effective-date shift inferred from archival capture alone. OLS on CP24 fixed samples/specs, conditional HAC4/8 not causal inference. No GPU, month-end, Friday or external TPI changes.'}
(OUT/'timing_analysis_manifest.json').write_text(json.dumps(m,indent=2)+'\n')
print(json.dumps({k:v for k,v in m.items() if k not in ('input_hashes','outputs')},indent=2))
for r in fits:
 if r['specification']=='broad_count':print(r)
