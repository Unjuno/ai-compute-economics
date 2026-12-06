"""Descriptive comparison of open-weight and closed-candidate model event windows.
Sources remain separate. No causal identification, no p-values. Python 3.11+ stdlib.
"""
from pathlib import Path
import csv,gzip,io,json,hashlib,datetime as dt,collections,statistics as st,math
ROOT=Path(__file__).resolve().parents[2];OUT=Path(__file__).resolve().parent
D=dt.date.fromisoformat;DAY=dt.timedelta(days=1);WEEK=7*DAY
inputs={}
def sha(b):return hashlib.sha256(b).hexdigest()
def read(name):
 b=(ROOT/name).read_bytes();inputs[name]=sha(b)
 if name.endswith('.gz'):b=gzip.decompress(b)
 return list(csv.DictReader(io.StringIO(b.decode('utf-8-sig'))))
def write(name,rows):
 assert rows
 s=io.StringIO(newline='');w=csv.DictWriter(s,list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows);b=s.getvalue().encode()
 if name.endswith('.gz'):b=gzip.compress(b,mtime=0)
 (OUT/name).write_bytes(b);return {'file':name,'rows':len(rows),'sha256':sha(b),'bytes':len(b)}
def org(s):return {'Nvidia':'NVIDIA','Google DeepMind':'Google','DeepMind':'Google','Alibaba':'Qwen','Meta AI':'Meta','Moonshot':'Moonshot AI','Xiaomi Corp':'Xiaomi'}.get(s,s)
def ms(d):return d.replace(day=1)
def ew(d):return d+(6-d.weekday())*DAY
def shiftmonth(d,k):
 y,m=divmod(d.year*12+d.month-1+k,12);return dt.date(y,m+1,1)
def quarter(d):return f'{d.year}-Q{(d.month-1)//3+1}'
# "closed candidate" means the review did not identify publicly available weights;
# this is not an exhaustive licensing audit. Never equate API with closed.
closed={'closed_candidate','proprietary_explicit'}
core_service={'api_available','api_release','api_ga','api_stable_release','hosted_available','hosted_release','hosted_ga','hosted_rollout','service_release','hosted_release_private_api_preview','hosted_subscriber_release','api_available_interrupted'}
E=[]
def record(id,o,model,d,stage,w,scope,basis,source,role,core,note):
 date=D(d);assert date<=D('2026-12-06')
 E.append({'event_id':id,'organization':org(o),'model_family':model,'event_date':d,'event_stage':stage,'weight_status':w,'scope':scope,'date_basis':basis,'source_url':source,'broad_role':role,'core_role':core,'org_day_cluster':org(o)+'|'+d,'classification_note':note})
old=read('data/collection_17/updated_event_register.csv')
ann={r['event_id']:r for r in read('data/collection_18/prior_service_weight_status.csv')}
for x in old:
 k=x['cohort'];stage=x['event_kind'];role=core='other_market'
 if k=='open_weight':
  w='open_weight_reported';role='open_weight_release'
  if stage in ('open_weights_available','model_card_reported_release'):core=role
  note='Legacy/source-reported open-weight event; core restricts to explicit weight or model-card release reports.'
 elif k=='by_date_only':
  w='open_weight_reported';role=core='other_market';note='Availability-by-date only, not first release.'
 else:
  a=ann[x['event_id']];w=a['weight_status_at_event']
  role='closed_service_candidate' if w in closed else 'open_family_service' if w=='open_weight_family' else 'other_market'
  core=role if role=='closed_service_candidate' and stage in core_service else 'open_family_service' if role=='open_family_service' else 'other_market'
  note='Prior service evidence, weight status classified conservatively in CP18.'
 record(x['event_id'],x['organization'],x['model_family'],x['event_date'],stage,w,'legacy_language_domain',x['date_basis'],x['source_url'],role,core,note)
for x in read('data/collection_18/reviewed_service_events.csv'):
 stage=x['access_stage'];w=x['weight_status_at_event']
 role='closed_service_candidate' if w in closed and stage!='announcement_only' else 'open_family_service' if w=='open_weight_family' else 'other_market'
 core=role if role=='closed_service_candidate' and stage in core_service else 'open_family_service' if role=='open_family_service' else 'other_market'
 record(x['event_id'],x['organization'],x['model_family'],x['event_date'],stage,w,'reviewed_service_model',x['date_basis'],x['source_url'],role,core,x['evidence_note'])
for x in read('data/collection_20/additional_service_review.csv'):
 stage=x['access_stage'];w=x['weight_status_at_event'];disp=x['analysis_disposition']
 role='out_of_scope' if disp=='out_of_scope' else 'closed_service_candidate' if w in closed else 'open_family_service' if w=='open_weight_family' else 'other_market'
 core='out_of_scope' if role=='out_of_scope' else role if role=='closed_service_candidate' and disp=='primary' and stage in core_service else 'open_family_service' if role=='open_family_service' else 'other_market'
 record(x['event_id'],x['organization'],x['model_family'],x['event_date'],stage,w,x['model_scope'],x['date_basis'],x['source_url'],role,core,x['evidence_note'])
assert len(E)==289==len({x['event_id'] for x in E})
E.sort(key=lambda x:(x['event_date'],x['event_id']))
def calendar(bucket,role_field,offset):
 d=collections.defaultdict(list)
 for x in E:
  if x[role_field]=='out_of_scope':continue
  date=D(x['event_date'])+offset*DAY
  d[bucket(date)].append((x,date,x[role_field]))
 return d
def labels(es):
 c=collections.Counter(role for x,d,role in es)
 o=c['open_weight_release'];cl=c['closed_service_candidate'];os=c['open_family_service'];u=c['other_market']
 group='mixed_open_closed' if o and cl else 'open_only_weight_class' if o else 'closed_only_weight_class' if cl else 'open_family_service_only' if os and not u else 'other_registered' if es else 'none_registered'
 # Open-family API releases are not counted as weight releases, but prevent a
 # closed-start window from being regarded as an isolated closed event.
 strict='mixed_open_closed' if o and cl else 'open_only_strict' if o and not u else 'closed_only_strict' if cl and not (os or u) else 'other_or_ambiguous' if es else 'none_registered'
 return group,strict,o,cl,os,u
# Source-specific price panels. Weekly and monthly token chains from CP14.
T=collections.defaultdict(dict);TM=collections.defaultdict(dict);TAVG=collections.defaultdict(dict)
for x in read('data/collection_14/weekly_token_index.csv'):
 assert x['segment']=='1';T[x['input_share']][D(x['asof_date'])]=float(x['provider_balanced_index'])
for x in read('data/collection_14/month_start_token_index.csv'):
 assert x['segment']=='1';d=D(x['asof_date']);a=x['input_share'];p=float(x['provider_balanced_index'])
 TM[a][d]=p;TAVG[a][ms(d-DAY)]=p # actual source month-end catalog label
assert all(len(v)==131 for v in T.values()) and all(len(v)==30 for v in TM.values())
G=collections.defaultdict(dict);M=collections.defaultdict(dict);A=collections.defaultdict(dict);U=collections.defaultdict(dict)
source_meta={}
for x in read('analysis/full_results/gpu_h100_series.csv'):
 if x['vintage'] not in ('historical','final'):continue
 k='gpu_economy_h100_'+x['source'];d=D(x['week_start'])+6*DAY
 assert d not in G[k];G[k][d]=float(x['index_base100']);source_meta[k]='weekly index; direct/reconstructed separate'
slugs={'nvidia-a100','nvidia-h100','nvidia-h200','nvidia-b200','amd-mi300x'}
for x in read('data/collection_03/gpu_getdeploying_weekly.csv.gz'):
 if x['gpu_slug'] not in slugs or x['billing_type']!='ON_DEMAND' or x['reservation_months'] or x['date']>='2026-11-30':continue
 if int(x['provider_count'])<3 or float(x['provider_median_price'])<=0:continue
 k='getdeploying_'+x['gpu_slug'];d=D(x['date'])+6*DAY;assert d not in G[k]
 G[k][d]=float(x['provider_median_price']);source_meta[k]='weekly cross-provider median USD/GPU-hour; composition changes possible'
for x in read('data/collection_04/mittal_gpu_index_202406_202609.csv.gz'):
 if x['gpu']!='H100' or x['form_factor']!='SXM' or x['segment']=='community' or x['chain_link'] not in ('base','matched'):continue
 k='mittal_h100_sxm_'+x['segment'];d=D(x['month']+'-01');assert d not in M[k]
 M[k][d]=float(x['chain_index_first_month_eq_100']);source_meta[k]='monthly matched-price segment index; month-start label'
for x in read('data/collection_19/realized_gpu_monthly.csv'):
 if x['partial_month_possible']=='True':continue
 k='huang_realized_'+x['gpu_name'].lower().replace(' ','_');d=D(x['calendar_month']+'-01')
 assert d not in A[k];A[k][d]=float(x['rental_usd_per_gpu_hour']);U[k][d]=float(x['utilization_share'])
 source_meta[k]='calendar-month realized median rental USD/GPU-hour and occupancy, one P2P venue'
assert len(G)==7 and len(M)==4 and len(A)==5
def change(v,a,b):return 100*(v[b]/v[a]-1)
def med(rs,k):
 a=[float(x[k]) for x in rs if x[k]!=''];return st.median(a) if a else ''
def quantiles(rs,k):
 a=sorted(float(x[k]) for x in rs if x[k]!='')
 if len(a)<2:return ('','')
 return (st.quantiles(a,n=4,method='inclusive')[0],st.quantiles(a,n=4,method='inclusive')[2])
def direction(g,t,eps=1e-9):
 sg=1 if g>eps else -1 if g< -eps else 0;st_=1 if t>eps else -1 if t< -eps else 0
 return 'flat_either' if not sg or not st_ else 'both_up' if sg==st_==1 else 'both_down' if sg==st_==-1 else 'opposite'
def run(spec,rf,off,alpha):
 out=[]
 for freq,gs,ts,hs,bucket in [('weekly',G,T[alpha],(1,2,3,5),ew),('monthly_start',M,TM[alpha],(1,2,3),ms),('monthly_realized',A,TAVG[alpha],(1,2,3),ms)]:
  cal=calendar(bucket,rf,off)
  step=(lambda d,i:d+i*WEEK) if freq=='weekly' else shiftmonth
  for source,v in sorted(gs.items()):
   for n in hs:
    for p in sorted(ts):
     a=step(p,-1) if freq in ('weekly','monthly_realized') else p
     b=step(a,n)
     dates=[step(a,i) for i in range(n+1)]
     if not all(d in v and d in ts for d in dates):continue
     es=cal[p];group,strict,o,cl,os,u=labels(es)
     later=[x for i in range(1,n) for x in cal[step(p,i)]]
     pre=[step(a,-i) for i in range(n,-1,-1)]
     pre_good=all(d in v and d in ts for d in pre)
     g,t=change(v,a,b),change(ts,a,b)
     gl=100*math.log(v[b]/v[a]);tl=100*math.log(ts[b]/ts[a])
     up=100*(U[source][b]-U[source][a]) if freq=='monthly_realized' else ''
     out.append({'specification':spec,'input_share':alpha,'frequency':freq,'gpu_source':source,'window_periods':n,'event_period':str(p),'quarter':quarter(p),'baseline_date':str(a),'target_date':str(b),'group':group,'strict_start_group':strict,'open_weight_records':o,'closed_candidate_records':cl,'open_family_service_records':os,'other_market_records':u,'org_day_groups':len({(x['organization'],str(d)) for x,d,role in es}),'event_ids':';'.join(x['event_id'] for x,d,role in es),'later_registered_records':len(later),'no_later_registered_events':not later,'gpu_return_pct':g,'token_return_pct':t,'utilization_change_pp':up,'direction':direction(g,t),'direction_0p5pct':direction(g,t,.5),'pre_complete':pre_good,'gpu_post_minus_pre_log_points':gl-100*math.log(v[a]/v[pre[0]]) if pre_good else '','token_post_minus_pre_log_points':tl-100*math.log(ts[a]/ts[pre[0]]) if pre_good else ''})
 return out
specs=[('broad_75','broad_role',0,'0.75'),('core_75','core_role',0,'0.75'),('broad_shift_minus1','broad_role',-1,'0.75'),('broad_shift_plus1','broad_role',1,'0.75'),('broad_input0','broad_role',0,'0.0'),('broad_input100','broad_role',0,'1.0')]
rows=[]
for spec,rf,off,a in specs:rows.extend(run(spec,rf,off,a))
groups=collections.defaultdict(list)
for r in rows:groups[(r['specification'],r['frequency'],r['gpu_source'],r['window_periods'])].append(r)
PRED=[
 ('open_only_weight_class',lambda r:r['group']=='open_only_weight_class'),
 ('closed_only_weight_class',lambda r:r['group']=='closed_only_weight_class'),
 ('mixed_open_closed',lambda r:r['group']=='mixed_open_closed'),
 ('open_only_strict',lambda r:r['strict_start_group']=='open_only_strict'),
 ('closed_only_strict',lambda r:r['strict_start_group']=='closed_only_strict'),
 ('open_only_strict_isolated',lambda r:r['strict_start_group']=='open_only_strict' and r['no_later_registered_events']),
 ('closed_only_strict_isolated',lambda r:r['strict_start_group']=='closed_only_strict' and r['no_later_registered_events']),
 ('none_registered_full_window',lambda r:r['group']=='none_registered' and r['no_later_registered_events']),
]
summary=[];contrasts=[]
for k,rs in sorted(groups.items()):
 spec,freq,source,n=k
 for group,pred in PRED:
  a=[r for r in rs if pred(r)]
  d=collections.Counter(r['direction'] for r in a);d05=collections.Counter(r['direction_0p5pct'] for r in a)
  gq1,gq3=quantiles(a,'gpu_return_pct');tq1,tq3=quantiles(a,'token_return_pct')
  summary.append({'specification':spec,'frequency':freq,'gpu_source':source,'window_periods':n,'group':group,'n':len(a),'quarters':len({r['quarter'] for r in a}),'later_event_overlap_n':sum(not r['no_later_registered_events'] for r in a),'pre_complete_n':sum(r['pre_complete'] for r in a),'median_gpu_pct':med(a,'gpu_return_pct'),'gpu_q1_pct':gq1,'gpu_q3_pct':gq3,'median_token_pct':med(a,'token_return_pct'),'token_q1_pct':tq1,'token_q3_pct':tq3,'median_utilization_pp':med(a,'utilization_change_pp'),'median_gpu_post_minus_pre_log_points':med(a,'gpu_post_minus_pre_log_points'),'median_token_post_minus_pre_log_points':med(a,'token_post_minus_pre_log_points'),'both_up':d['both_up'],'both_down':d['both_down'],'opposite':d['opposite'],'flat_either':d['flat_either'],'both_up_0p5':d05['both_up'],'both_down_0p5':d05['both_down'],'opposite_0p5':d05['opposite'],'flat_either_0p5':d05['flat_either']})
 # Open vs closed comparison uses the same price series, horizon and overlapping
 # calendar quarters. Equal weight per common quarter; NOT causal adjustment.
 for mode in ('weight_class','strict','strict_isolated'):
  if mode=='weight_class':
   o=[r for r in rs if r['group']=='open_only_weight_class'];c=[r for r in rs if r['group']=='closed_only_weight_class']
  else:
   o=[r for r in rs if r['strict_start_group']=='open_only_strict' and (mode!='strict_isolated' or r['no_later_registered_events'])]
   c=[r for r in rs if r['strict_start_group']=='closed_only_strict' and (mode!='strict_isolated' or r['no_later_registered_events'])]
  qs=sorted({r['quarter'] for r in o}&{r['quarter'] for r in c});oo=[r for r in o if r['quarter'] in qs];cc=[r for r in c if r['quarter'] in qs]
  guard=len(oo)>=10 and len(cc)>=10 and len(qs)>=3
  vals={}
  for name in ('gpu_return_pct','token_return_pct'):
   diffs=[med([r for r in oo if r['quarter']==q],name)-med([r for r in cc if r['quarter']==q],name) for q in qs]
   vals[name]=st.fmean(diffs) if guard else ''
  contrasts.append({'specification':spec,'frequency':freq,'gpu_source':source,'window_periods':n,'comparison_mode':mode,'open_windows':len(o),'closed_windows':len(c),'common_quarters':len(qs),'open_on_common_support':len(oo),'closed_on_common_support':len(cc),'guard_10_each_3_quarters':guard,'equal_quarter_gpu_median_diff_pp':vals['gpu_return_pct'],'equal_quarter_token_median_diff_pp':vals['token_return_pct']})
base=[r for r in rows if r['specification']=='broad_75']
outputs=[write('harmonized_event_register.csv.gz',E),write('baseline_windows.csv.gz',base),write('comparison_summary.csv.gz',summary),write('common_support_contrasts.csv.gz',contrasts)]
m={'scope':'descriptive open vs closed-candidate service event comparisons, no causal estimates','event_records':len(E),'broad_role_counts':dict(collections.Counter(x['broad_role'] for x in E)),'core_role_counts':dict(collections.Counter(x['core_role'] for x in E)),'broad_org_day_counts':{k:len({r['org_day_cluster'] for r in E if r['broad_role']==k}) for k in sorted({r['broad_role'] for r in E})},'source_points':{k:len(v) for s in (G,M,A) for k,v in s.items()},'source_definitions':source_meta,'specifications':specs,'all_window_rows':len(rows),'baseline_window_rows':len(base),'summary_rows':len(summary),'contrast_rows':len(contrasts),'input_hashes':inputs,'outputs':outputs,'limits':'Closed classification provisional; API stages and open announcements are different event types. Broad vs core changes event definition. No-event is no registered event, not verified event-free. Other/ambiguous events flagged; same week and later overlaps recorded. Price panels not spliced. Huang calendar-month averages compared to prior calendar-month averages, token catalog month-end. Mittal month-start vs prior-month-end token labels. Common-quarter equal-weight median differences are descriptive and only reported with >=10 windows per class and >=3 quarters; guard not a power calculation. Nonindependent windows, time trends and price composition changes remain.'}
(OUT/'manifest.json').write_text(json.dumps(m,indent=2)+'\n')
print('roles',m['broad_role_counts'],'core',m['core_role_counts'],'org days',m['broad_org_day_counts'])
print('rows',len(rows),'baseline',len(base),'summary',len(summary),'contrasts',len(contrasts))
for r in summary:
 if r['specification']=='broad_75' and r['gpu_source'] in ('gpu_economy_h100_reconstructed','huang_realized_h100_sxm','getdeploying_nvidia-h100') and r['window_periods'] in (1,5) and r['group'] in ('open_only_weight_class','closed_only_weight_class','mixed_open_closed','open_only_strict','closed_only_strict','none_registered_full_window'):
  print(r['gpu_source'],r['window_periods'],r['group'],'n',r['n'],'median g/t',r['median_gpu_pct'],r['median_token_pct'],'occ pp',r['median_utilization_pp'],'overlap',r['later_event_overlap_n'])
for r in contrasts:
 if r['specification'] in ('broad_75','core_75') and r['gpu_source'] in ('gpu_economy_h100_reconstructed','huang_realized_h100_sxm') and r['window_periods'] in (1,5) and r['comparison_mode'] in ('weight_class','strict'):
  print('contrast',r)
