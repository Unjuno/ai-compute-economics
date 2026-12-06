"""Independent calculation checks for CP24 source-fix sensitivity and lag models.
Optional raw-cache checks verify exact source bytes, not historical price validity.
"""
import argparse,csv,gzip,io,json,hashlib,datetime as dt,collections,math,statistics as st
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[2];OUT=Path(__file__).resolve().parent
ap=argparse.ArgumentParser();ap.add_argument('--fix-cache',type=Path);ap.add_argument('--weekly-cache',type=Path);args=ap.parse_args()
D=dt.date.fromisoformat;day=dt.timedelta(days=1);wk=7*day
def sha(b):return hashlib.sha256(b).hexdigest()
def read(n):
 p=ROOT/n;b=p.read_bytes()
 if p.suffix=='.gz':b=gzip.decompress(b)
 return list(csv.DictReader(io.StringIO(b.decode('utf-8-sig'))))
def local(n):return read('data/collection_24/'+n)
def j(n):return json.loads((OUT/n).read_text())
def near(a,b,tol=5e-7):
 assert math.isclose(float(a),float(b),abs_tol=tol,rel_tol=1e-8),(a,b)
def q(d):return f'{d.year}-Q{(d.month-1)//3+1}'
for name in ('manifest.json','catalog_fix_audit.json'):
 m=j(name)
 for p,h in m.get('input_hashes',{}).items():assert sha((ROOT/p).read_bytes())==h,p
 for f in m['outputs']:
  b=(OUT/f['file']).read_bytes();assert len(b)==f['bytes'] and sha(b)==f['sha256'];assert len(local(f['file']))==f['rows']
fix=j('catalog_fix_audit.json');assert len(fix['selected_commits'])==10
if args.weekly_cache:
 m0=json.loads((ROOT/'data/collection_05/manifest.json').read_text());commits={}
 for n,h in m0['commit_listing_page_sha256'].items():
  b=(args.weekly_cache/n).read_bytes();assert sha(b)==h
  commits.update({x['sha']:x for x in json.loads(b)})
 assert len(commits)==2933
 for x in fix['selected_commits']:
  c=commits[x['commit']];assert c['parents'][0]['sha']==x['parent'] and c['commit']['committer']['date']==x['commit_at'] and c['commit']['message'].splitlines()[0]==x['title']
if args.fix_cache:
 raw={}
 for x in fix['raw_receipts']:
  b=gzip.decompress((args.fix_cache/(x['commit']+'.json.gz')).read_bytes());assert len(b)==x['bytes'] and sha(b)==x['raw_sha256'];raw[x['commit']]=json.loads(b)
F=local('upstream_fix_matches.csv');assert len(F)==53
T=read('data/collection_23/weekly_key_transitions.csv.gz');L={(x['interval_end_inclusive_catalog_date'],x['model_key']):x for x in T if x['positive_stable_key_repricing']=='True'}
groups=collections.defaultdict(set)
for x in F:
 key=x['week_ending'],x['model_key'];groups[key].add(x['review_class']);y=L[key]
 assert x['provider']==y['prior_provider']==y['current_provider'] and x['mode']==y['prior_mode']==y['current_mode']
 for k in ('prior_input_usd_mtok','current_input_usd_mtok','prior_output_usd_mtok','current_output_usd_mtok'):near(x[k],y[k],1e-8)
 if args.fix_cache:
  for side,commit in [('prior',x['parent_commit']),('current',x['upstream_commit'])]:
   v=raw[commit][x['model_key']];assert v['mode']==x['mode'] and v['litellm_provider']==x['provider']
   for direction in ('input','output'):near(float(v[direction+'_cost_per_token'])*1e6,x[side+'_'+direction+'_usd_mtok'],1e-8)
N={k for k,v in groups.items() if 'explicit_incorrect_pricing_fix' in v}
B={k for k,v in groups.items() if v&{'explicit_incorrect_pricing_fix','maintainer_pricing_fix','registry_audit_fix','maintainer_list_price_correction'}}
assert len(groups)==53 and len(N)==24 and len(B)==43
# Verify exact denominator and selected neutralization independently from
# individual source keys and published matched-key transitions.
rawpanel=collections.defaultdict(dict)
for y in (2024,2025,2026):
 for x in read(f'data/collection_05/weekly_price_runs_{y}.csv.gz'):
  if x['price_status']!='positive_listed':continue
  d,b=D(x['first_week_ending']),D(x['last_week_ending']);k=(x['model_key'],x['provider'],x['mode'])
  v=.75*float(x['input_usd_per_million_tokens'])+.25*float(x['output_usd_per_million_tokens'])
  while d<=b:rawpanel[d][k]=v;d+=wk
A=local('correction_sensitivity_weekly.csv');assert len(A)==130
cum=[0.,0.,0.]
for x in A:
 d=D(x['week_ending']);a,b=rawpanel[d-wk],rawpanel[d];ks=a.keys()&b.keys();den=collections.Counter(k[1] for k in ks);p=len(den)
 weighted={k:100*math.log(b[k]/a[k])/(p*den[k[1]]) for k in ks}
 totals=[sum(v for k,v in weighted.items() if (str(d),k[0]) not in mask) for mask in (set(),N,B)]
 assert int(x['matched_provider_labels'])==p and int(x['matched_keys'])==len(ks)
 for i,col in enumerate(('baseline','explicit_incorrect_only','broader_fix_labels')):
  near(x[col+'_log_pp'],totals[i]);cum[i]+=totals[i];near(x[col+'_index'],100*math.exp(cum[i]/100))
# Check event panel directly against source event ledger.
m=j('manifest.json');P={D(x['week_ending']):x for x in local('weekly_exposure_panel.csv.gz')};assert len(P)==131
dates=sorted(P);E=read('data/collection_21/harmonized_event_register.csv.gz')
for spec,role,delta in [('broad','broad_role',0),('core','core_role',0),('minus1','broad_role',-1),('plus1','broad_role',1)]:
 z=collections.defaultdict(set)
 for e in E:
  if e[role]=='out_of_scope':continue
  d=D(e['event_date'])+delta*day;z[(d+(6-d.weekday())*day,e['organization'],d)].add(e[role])
 for d in dates:
  g=[v for (a,o,dd),v in z.items() if a==d]
  o=sum('open_weight_release' in v for v in g);c=sum('closed_service_candidate' in v for v in g);both=sum('open_weight_release' in v and 'closed_service_candidate' in v for v in g)
  for k,v in [('open',o),('closed',c),('mixed',both),('aux',len(g)-o-c+both),('unique_org_days',len(g))]:assert int(P[d][spec+'_'+k+'_org_days'])==v
# All baseline and sensitivity fits independently use QR solve, then a direct
# O(n^2) calendar-distance Bartlett sandwich. Rebuild X and y from panel.
summary=local('lag_fit_summary.csv');assert len(summary)==108
coefs=local('lag_coefficients.csv.gz')
coef={(r['sample'],r['specification'],r['outcome'],r['term']):r for r in coefs};assert len(coef)==len(coefs)
specs={x['name']:x for x in m['specifications']}
design=local('baseline_design.csv.gz');design_by=collections.defaultdict(list)
for x in design:design_by[x['sample'],x['outcome']].append(x)
delrows=local('quarter_deletion_sensitivity.csv');db=collections.defaultdict(list)
for x in delrows:db[x['sample'],x['outcome']].append(x)
S={}
for sample in ('all_token','common_h100'):
 base=[d for d in dates if P[d]['matched_provider_return_log_pp'] and (sample=='all_token' or P[d]['h100_catalogue_return_log_pp'])]
 S[sample]=[d for d in base if all(d+i*wk in base for i in range(-4,3))]
assert len(S['common_h100'])==92 and len(S['all_token'])==124
def calc(X,y,ds):
 Q,R=np.linalg.qr(X,mode='reduced');beta=np.linalg.solve(R,Q.T@y);e=y-X@beta
 n,k=X.shape;rinv=np.linalg.solve(R,np.eye(k));bread=rinv@rinv.T
 z=X*e[:,None];cov={}
 for lag in (4,8):
  mat=np.zeros((n,n))
  for i,a in enumerate(ds):
   for j,b in enumerate(ds):
    diff=abs((a-b).days)//7
    if diff<=lag:mat[i,j]=1-diff/(lag+1)
  cov[lag]=n/(n-k)*(bread@z.T@mat@z@bread)
 return beta,cov
def contrast(beta,V,v):return float(v@beta),math.sqrt(max(0.,float(v@V[4]@v))),math.sqrt(max(0.,float(v@V[8]@v)))
for x in summary:
 assert x['status']=='estimated_descriptive'
 s,o,sp=x['sample'],x['outcome'],specs[x['specification']]
 ds=list(S[s])
 if sp['exclude_tariff']:ds=[d for d in ds if not any(int(P[d-i*wk]['known_tariff_record_count']) for i in range(5))]
 assert len(ds)==int(x['n_weeks']) and str(ds[0])==x['first_week_ending'] and str(ds[-1])==x['last_week_ending']
 qs=sorted({q(d) for d in ds})
 names=['intercept']+(['calendar_years_since_2024_06_02'] if sp['time']=='linear' else ['quarter_'+v for v in qs[1:]])
 for c in ('open','closed'):names += [f'{c}_lag{i}' for i in sp['lags']]+[f'{c}_lead{i}' for i in sp['leads']]
 names+=['aux_current','aux_prior4']+(['lagged_outcome'] if sp['ar1'] else [])
 xx=[];yy=[]
 for d in ds:
  def count(d,k):
   v=int(P[d][sp['exposure']+'_'+k+'_org_days']);return int(v>0) if sp['binary'] else v
  v=[1,(d-dates[0]).days/365.25] if sp['time']=='linear' else [1]+[int(q(d)==z) for z in qs[1:]]
  for c in ('open','closed'):v += [count(d-i*wk,c) for i in sp['lags']]+[count(d+i*wk,c) for i in sp['leads']]
  v += [count(d,'aux'),sum(count(d-i*wk,'aux') for i in range(1,5))]
  if sp['ar1']:v+=[float(P[d-wk][o+'_return_log_pp'])]
  xx.append(v);yy.append(float(P[d][o+'_return_log_pp']))
 X=np.asarray(xx,dtype=float);y=np.asarray(yy,dtype=float)
 assert X.shape==(len(ds),int(x['parameters']))
 beta,V=calc(X,y,ds)
 va=np.array([k in [f'open_lag{i}' for i in sp['lags']] for k in names],float);vb=np.array([k in [f'closed_lag{i}' for i in sp['lags']] for k in names],float)
 for v,prefix in [(va,'open'),(vb,'closed'),(va-vb,'difference')]:
  a,b,c=contrast(beta,V,v);near(x['open_minus_closed_log_pp' if prefix=='difference' else prefix+'_cumulative_log_pp'],a);near(x[prefix+'_hac4_se'],b);near(x[prefix+'_hac8_se'],c)
 for i,k in enumerate(names):
  z=coef[s,x['specification'],o,k];near(z['coefficient_log_pp'],beta[i]);near(z['hac4_se'],math.sqrt(max(0.,V[4][i,i])));near(z['hac8_se'],math.sqrt(max(0.,V[8][i,i])))
 if sp['leads']:
  for c in ('open','closed'):near(x[c+'_lead_sum_log_pp'],sum(beta[i] for i,k in enumerate(names) if k.startswith(c+'_lead')))
 if x['specification']=='broad_count' and (s,o) in design_by:
  rr=design_by[s,o];assert len(rr)==len(ds)
  for i,r in enumerate(rr):
   assert r['week_ending']==str(ds[i]);near(r['outcome_log_pp'],y[i])
   for j,k in enumerate(names):near(r[k],X[i,j])
  for z in db[s,o]:
   ix=[i for i,d in enumerate(ds) if q(d)!=z['omitted_quarter']];assert len(ix)==int(z['n_weeks'])
   Q,R=np.linalg.qr(X[ix],mode='reduced');b=np.linalg.solve(R,Q.T@y[ix]);near(z['open_cumulative_log_pp'],va@b);near(z['closed_cumulative_log_pp'],vb@b);near(z['open_minus_closed_log_pp'],(va-vb)@b)
print('PASS: 53 exact upstream key/commit matches; 130 sensitivity links; 131-week event panel; 108 fits, HAC4/8, 170 quarter deletions independently recomputed')
