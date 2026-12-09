"""Joint GPU/API price reactions on common complete windows, with date and mix sensitivity.
Descriptive associations only. Python 3.11+, stdlib, no external requests.
"""
from pathlib import Path
import csv,gzip,io,json,hashlib,math,statistics as st,datetime as dt,collections
ROOT=Path(__file__).resolve().parents[2];OUT=Path(__file__).resolve().parent
D=dt.date.fromisoformat;DAY=dt.timedelta(days=1);WEEK=7*DAY
inputs={}
def read(name):
 b=(ROOT/name).read_bytes();inputs[name]=hashlib.sha256(b).hexdigest()
 if name.endswith('.gz'):b=gzip.decompress(b)
 return list(csv.DictReader(io.StringIO(b.decode('utf-8-sig'))))
def write(name,rows):
 assert rows
 s=io.StringIO(newline='');w=csv.DictWriter(s,list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)
 b=s.getvalue().encode()
 if name.endswith('.gz'):b=gzip.compress(b,mtime=0)
 (OUT/name).write_bytes(b)
 return {'file':name,'rows':len(rows),'sha256':hashlib.sha256(b).hexdigest()}
def endweek(d):return d+(6-d.weekday())*DAY
def monthstart(d):return d.replace(day=1)
def shiftmonth(d,k):
 y,m=divmod(d.year*12+d.month-1+k,12);return dt.date(y,m+1,1)
def org(s):return {'Nvidia':'NVIDIA','Google DeepMind':'Google','DeepMind':'Google','Alibaba':'Qwen','Meta AI':'Meta','Moonshot':'Moonshot AI'}.get(s,s)
E=read('data/collection_14/aligned_event_register.csv')
for x in read('data/collection_16/alternate_source_evidence.csv'):
 if x['disposition'] not in ('add_open','add_api'):continue
 E.append({'event_id':x['event_id'],'organization':x['organization'],'model_family':x['model_family'],'event_date':x['event_date'],'event_kind':x['event_kind'],'cohort':'open_weight' if x['disposition']=='add_open' else 'api_hosted','date_basis':'alternate_primary_source_review','source_url':x['source_url'],'source_table':'data/collection_16/alternate_source_evidence.csv','week_ending':str(endweek(D(x['event_date']))),'inside_weekly_token_coverage':''})
assert len(E)==137==len({x['event_id'] for x in E})
assert collections.Counter(x['cohort'] for x in E)=={'open_weight':106,'api_hosted':30,'by_date_only':1}
for x in E:
 x['week_ending']=str(endweek(D(x['event_date'])))
 x['inside_weekly_token_coverage']=str(D('2024-06-02')<=D(x['week_ending'])<=D('2026-11-29'))
E.sort(key=lambda x:(x['event_date'],x['event_id']))
# Explicit alternatives documented in earlier reviews; not shifts inferred from repo creation.
alt_dates={'gemma3-20250312':'2025-03-10','gemma4-20260402':'2026-03-31','cohere-aya-vision':'2025-03-03','opengvlab-internvl2':'2024-07-02','anthropic-sonnet35-bedrock':'2024-06-21'}
assert set(alt_dates)<={x['event_id'] for x in E}
def event_calendar(scenario,bucket):
 out=collections.defaultdict(list)
 for x in E:
  if x['cohort']=='by_date_only':continue
  d=D(x['event_date'])
  if scenario=='alternate_documented':d=D(alt_dates.get(x['event_id'],str(d)))
  elif scenario=='minus_one_day':d-=DAY
  elif scenario=='plus_one_day':d+=DAY
  out[bucket(d)].append((x,d))
 return out
def cohort_label(es):
 o=any(x['cohort']=='open_weight' for x,d in es);a=any(x['cohort']=='api_hosted' for x,d in es)
 return 'mixed' if o and a else 'open_only' if o else 'api_hosted_only' if a else 'no_registered_start'
def count(es,c):return sum(x['cohort']==c for x,d in es)
weekly_rows=read('data/collection_14/weekly_token_index.csv')
monthly_rows=read('data/collection_14/month_start_token_index.csv')
T=collections.defaultdict(dict);TM=collections.defaultdict(dict)
for rows,table in [(weekly_rows,T),(monthly_rows,TM)]:
 for x in rows:
  assert x['segment']=='1' and x['link_status'] in ('base','matched')
  d=D(x['asof_date']);a=x['input_share'];assert d not in table[a]
  table[a][d]=float(x['provider_balanced_index'])
 assert all(len(x)==(131 if table is T else 30) for x in table.values())
W=sorted(T['0.75']);M=sorted(TM['0.75'])
assert all(b-a==WEEK for a,b in zip(W,W[1:]))
G=collections.defaultdict(dict);gmeta={}
for x in read('analysis/full_results/gpu_h100_series.csv'):
 if x['vintage'] not in ('historical','final'):continue
 key='gpu_economy_h100_'+x['source'];d=D(x['week_start'])+6*DAY
 assert d not in G[key];G[key][d]=float(x['index_base100'])
 gmeta[key]='Matched H100 price index; source-specific panel and base'
slugs=('nvidia-h100','nvidia-a100','nvidia-h200','nvidia-b200','amd-mi300x')
for x in read('data/collection_03/gpu_getdeploying_weekly.csv.gz'):
 if x['gpu_slug'] not in slugs or x['billing_type']!='ON_DEMAND' or x['reservation_months'] or x['date']>='2026-11-30':continue
 if int(x['provider_count'])<3 or float(x['provider_median_price'])<=0:continue
 d=D(x['date']);assert d.weekday()==0;d+=6*DAY
 key='getdeploying_'+x['gpu_slug'];assert d not in G[key];G[key][d]=float(x['provider_median_price'])
 gmeta[key]='USD/GPU-hour, cross-provider median; composition may change'
assert len(G)==7
GM=collections.defaultdict(dict);GMmeta={}
for x in read('data/collection_04/mittal_gpu_index_202406_202609.csv.gz'):
 if x['gpu']!='H100' or x['form_factor']!='SXM' or x['segment']=='community':continue
 # Retain matched/base only; never bridge a median fallback or a missing observation.
 if x['chain_link'] not in ('matched','base'):continue
 key='mittal_h100_sxm_'+x['segment'];d=D(x['month']+'-01');assert d not in GM[key]
 GM[key][d]=float(x['chain_index_first_month_eq_100'])
 GMmeta[key]='Matched H100 SXM index, independent segment, month start'
assert len(GM)==4
def logret(v,a,b):return 100*math.log(v[b]/v[a])
def pct(v,a,b):return 100*(v[b]/v[a]-1)
def sign(v,eps=1e-9):return 1 if v>eps else -1 if v< -eps else 0
def direction(g,t,eps=1e-9):
 sg,st_=sign(g,eps),sign(t,eps)
 return 'flat_either' if not sg or not st_ else 'both_up' if sg==st_==1 else 'both_down' if sg==st_==-1 else 'opposite'
def run_weekly(cal,share,sc):
 out=[];t=T[share]
 for source,g in sorted(G.items()):
  for h in (0,1,2,4):
   for w in W:
    a=w-WEEK;b=w+h*WEEK;prev=a-(h+1)*WEEK
    dates=[a+i*WEEK for i in range(h+2)]
    if not all(d in t and d in g for d in dates):continue
    es=cal[w];others=[x for i in range(1,h+1) for x in cal[w+i*WEEK]]
    # For pre/post comparisons require the full prior interval, not only endpoints.
    pre_dates=[prev+i*WEEK for i in range(h+2)]
    pre=all(d in t and d in g for d in pre_dates)
    gp,tp=pct(g,a,b),pct(t,a,b);gl,tl=logret(g,a,b),logret(t,a,b)
    out.append({'frequency':'weekly','scenario':sc,'input_share':share,'gpu_source':source,'horizon_after_event_week':h,'window_periods':h+1,'event_period':str(w),'baseline_date':str(a),'target_date':str(b),'start_group':cohort_label(es),'open_records':count(es,'open_weight'),'api_hosted_records':count(es,'api_hosted'),'open_org_date_groups':len({(org(x['organization']),str(d)) for x,d in es if x['cohort']=='open_weight'}),'start_event_ids':';'.join(x['event_id'] for x,d in es),'later_event_records':len(others),'no_registered_events_full_post_window':not(es or others),'gpu_return_pct':gp,'token_return_pct':tp,'joint_direction':direction(gp,tp),'joint_direction_0p5pct':direction(gp,tp,.5),'pre_available':pre,'gpu_pre_log_points':logret(g,prev,a) if pre else '', 'token_pre_log_points':logret(t,prev,a) if pre else '', 'gpu_post_minus_pre_log_points':gl-logret(g,prev,a) if pre else '', 'token_post_minus_pre_log_points':tl-logret(t,prev,a) if pre else ''})
 return out
def run_monthly(cal,share,sc):
 # Price at event-month start is baseline; endpoint h months later. Event month is
 # [month start, next month start); prior month-end token data are labeled next start.
 out=[];t=TM[share]
 for source,g in sorted(GM.items()):
  for h in (1,2,3):
   for w in M:
    a=w;b=shiftmonth(w,h);prev=shiftmonth(a,-h)
    dates=[shiftmonth(a,i) for i in range(h+1)]
    if not all(d in t and d in g for d in dates):continue
    es=cal[w];others=[x for i in range(1,h) for x in cal[shiftmonth(w,i)]]
    pre=all(shiftmonth(prev,i) in t and shiftmonth(prev,i) in g for i in range(h+1))
    gp,tp=pct(g,a,b),pct(t,a,b);gl,tl=logret(g,a,b),logret(t,a,b)
    out.append({'frequency':'monthly','scenario':sc,'input_share':share,'gpu_source':source,'horizon_after_event_week':'','window_periods':h,'event_period':str(w),'baseline_date':str(a),'target_date':str(b),'start_group':cohort_label(es),'open_records':count(es,'open_weight'),'api_hosted_records':count(es,'api_hosted'),'open_org_date_groups':len({(org(x['organization']),str(d)) for x,d in es if x['cohort']=='open_weight'}),'start_event_ids':';'.join(x['event_id'] for x,d in es),'later_event_records':len(others),'no_registered_events_full_post_window':not(es or others),'gpu_return_pct':gp,'token_return_pct':tp,'joint_direction':direction(gp,tp),'joint_direction_0p5pct':direction(gp,tp,.5),'pre_available':pre,'gpu_pre_log_points':logret(g,prev,a) if pre else '', 'token_pre_log_points':logret(t,prev,a) if pre else '', 'gpu_post_minus_pre_log_points':gl-logret(g,prev,a) if pre else '', 'token_post_minus_pre_log_points':tl-logret(t,prev,a) if pre else ''})
 return out
specs=[('reported_dates',a) for a in ('0.0','0.5','0.75','1.0')]+[(s,'0.75') for s in ('minus_one_day','plus_one_day','alternate_documented')]
allrows=[]
for sc,a in specs:
 allrows.extend(run_weekly(event_calendar(sc,endweek),a,sc))
 allrows.extend(run_monthly(event_calendar(sc,monthstart),a,sc))
groups=collections.defaultdict(list)
for r in allrows:groups[(r['frequency'],r['scenario'],r['input_share'],r['gpu_source'],r['window_periods'])].append(r)
def median(rows,key):
 v=[float(x[key]) for x in rows if x[key]!='']
 return st.median(v) if v else ''
def summarize(k,rs,label,predicate):
 a=[x for x in rs if predicate(x)];c=collections.Counter(x['joint_direction'] for x in a);c05=collections.Counter(x['joint_direction_0p5pct'] for x in a)
 return {'frequency':k[0],'scenario':k[1],'input_share':k[2],'gpu_source':k[3],'window_periods':k[4],'group':label,'complete_joint_windows':len(a),'open_records':sum(x['open_records'] for x in a),'api_hosted_records':sum(x['api_hosted_records'] for x in a),'overlapping_later_event_windows':sum(x['later_event_records']>0 for x in a),'pre_complete_windows':sum(x['pre_available'] for x in a),'median_gpu_return_pct':median(a,'gpu_return_pct'),'median_token_return_pct':median(a,'token_return_pct'),'median_gpu_post_minus_pre_log_points':median(a,'gpu_post_minus_pre_log_points'),'median_token_post_minus_pre_log_points':median(a,'token_post_minus_pre_log_points'),'both_up':c['both_up'],'both_down':c['both_down'],'opposite':c['opposite'],'flat_either':c['flat_either'],'both_up_0p5pct':c05['both_up'],'both_down_0p5pct':c05['both_down'],'opposite_0p5pct':c05['opposite'],'flat_either_0p5pct':c05['flat_either']}
pred=[
 ('all_open_start',lambda r:r['open_records']>0),
 ('open_only_start',lambda r:r['start_group']=='open_only'),
 ('api_hosted_only_start',lambda r:r['start_group']=='api_hosted_only'),
 ('mixed_start',lambda r:r['start_group']=='mixed'),
 ('open_only_no_later_registered',lambda r:r['start_group']=='open_only' and r['later_event_records']==0),
 ('no_registered_start',lambda r:r['start_group']=='no_registered_start'),
 ('no_registered_full_post_window',lambda r:r['no_registered_events_full_post_window'])
]
summary=[summarize(k,rs,label,f) for k,rs in sorted(groups.items()) for label,f in pred]
# Difference in medians only as a descriptive comparison with >=10 windows per group.
# 10 is a reporting guard, not a statistical sample-size or identification rule.
contrasts=[]
for k,rs in sorted(groups.items()):
 a=[r for r in rs if r['open_records']>0];b=[r for r in rs if r['no_registered_events_full_post_window']]
 ok=len(a)>=10 and len(b)>=10
 contrasts.append({'frequency':k[0],'scenario':k[1],'input_share':k[2],'gpu_source':k[3],'window_periods':k[4],'open_start_n':len(a),'no_registered_full_window_n':len(b),'reporting_guard_10_each':ok,'gpu_median_difference_percentage_points':median(a,'gpu_return_pct')-median(b,'gpu_return_pct') if ok else '', 'token_median_difference_percentage_points':median(a,'token_return_pct')-median(b,'token_return_pct') if ok else ''})
baseline=[r for r in allrows if r['scenario']=='reported_dates' and r['input_share']=='0.75']
outputs=[write('updated_event_register.csv',E),write('baseline_joint_windows.csv.gz',baseline),write('reaction_summary.csv.gz',summary),write('reference_contrasts.csv',contrasts)]
manifest={'scope':'descriptive joint complete windows; no causal identification','all_scenario_window_rows_computed':len(allrows),'baseline_window_rows_saved':len(baseline),'event_counts':dict(collections.Counter(x['cohort'] for x in E)),'baseline_open_event_weeks':sum(count(v,'open_weight')>0 for k,v in event_calendar('reported_dates',endweek).items() if k in W),'baseline_open_records_in_period':sum(x['cohort']=='open_weight' and x['inside_weekly_token_coverage']=='True' for x in E),'baseline_api_hosted_event_weeks':sum(count(v,'api_hosted')>0 for k,v in event_calendar('reported_dates',endweek).items() if k in W),'weekly_gpu_series':{k:{'points':len(v),'first':str(min(v)),'last':str(max(v)),'definition':gmeta[k]} for k,v in G.items()},'monthly_gpu_series':{k:{'points':len(v),'first':str(min(v)),'last':str(max(v)),'definition':GMmeta[k]} for k,v in GM.items()},'specifications':specs,'documented_alternate_dates':alt_dates,'reporting_guard':10,'input_hashes':inputs,'outputs':outputs,'limits':'UTC calendar bins; no event-free counterfactual; overlapping windows, unknown event coverage, catalogue aliases and composition changes; independent GPU series not spliced; event families not independent; endpoint returns and equal-length pre/post differences are descriptive. Weekly h=4 spans five weekly returns. Monthly starts are approximate source timing. Threshold 0.5% is a sensitivity for near-zero changes, not measurement error estimate.'}
(OUT/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
print('event counts',manifest['event_counts'],'open weeks',manifest['baseline_open_event_weeks'],'open in coverage',manifest['baseline_open_records_in_period'],'API weeks',manifest['baseline_api_hosted_event_weeks'])
print('rows',len(allrows),'summary',len(summary),'contrasts',len(contrasts))
for x in summary:
 if x['scenario']=='reported_dates' and x['input_share']=='0.75' and x['group'] in ('all_open_start','no_registered_full_post_window') and ((x['frequency']=='weekly' and x['window_periods']==5) or (x['frequency']=='monthly' and x['window_periods']==1)):
  print(x['gpu_source'],x['window_periods'],x['group'],x['complete_joint_windows'], 'med GPU/token',x['median_gpu_return_pct'],x['median_token_return_pct'],'pre complete',x['pre_complete_windows'],'bothup/down/opp/flat',x['both_up'],x['both_down'],x['opposite'],x['flat_either'],'later',x['overlapping_later_event_windows'])
