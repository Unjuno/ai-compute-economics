"""Build a descriptive matched-catalog weekly index and event coverage panel.
Python 3.11+ stdlib. No causal inference. No external requests.
"""
from pathlib import Path
import csv,gzip,io,json,hashlib,datetime as dt,math,statistics,collections
ROOT=Path(__file__).resolve().parents[2]; OUT=Path(__file__).resolve().parent
SHARES=(0.,.5,.75,1.)
MIN_KEYS=20; MIN_LABELS=3
def sha(b):return hashlib.sha256(b).hexdigest()
inputs={}
def read(name):
 p=ROOT/name;b=p.read_bytes();inputs[name]=sha(b)
 if name.endswith('.gz'):b=gzip.decompress(b)
 return list(csv.DictReader(io.StringIO(b.decode('utf-8-sig'))))
def write(name,rows):
 s=io.StringIO(newline='');w=csv.DictWriter(s,list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)
 b=s.getvalue().encode()
 if name.endswith('.gz'):b=gzip.compress(b,mtime=0)
 (OUT/name).write_bytes(b);return {'file':name,'sha256':sha(b),'rows':len(rows),'bytes':len(b)}
D=dt.date.fromisoformat
W=[dt.date(2024,6,2)+dt.timedelta(days=7*i) for i in range(131)]
def weekly_snapshots():
 snapshots={w:{} for w in W}
 for y in (2024,2025,2026):
  for r in read(f'data/collection_05/weekly_price_runs_{y}.csv.gz'):
   start,end=D(r['first_week_ending']),D(r['last_week_ending'])
   v=(r['provider'],r['mode'],float(r['input_usd_per_million_tokens']),float(r['output_usd_per_million_tokens']),r['price_status'])
   assert all(math.isfinite(x) and x>=0 for x in v[2:4])
   for i in range((end-start).days//7+1):
    w=start+dt.timedelta(days=i*7)
    assert r['model_key'] not in snapshots[w]
    snapshots[w][r['model_key']]=v
 assert sum(map(len,snapshots.values()))==177805
 return snapshots
def monthly_snapshots():
 snapshots=collections.defaultdict(dict)
 for label in ('2024','2025','2026_H1','2026_H2'):
  for r in read(f'data/collection_03/litellm_monthly_prices_{label}.csv.gz'):
   y,m=map(int,r['month'].split('-'));d=dt.date(y+(m==12),m%12+1,1)
   assert r['model_key'] not in snapshots[d]
   snapshots[d][r['model_key']]=(r['provider'],r['mode'],float(r['input_usd_per_million_tokens']),float(r['output_usd_per_million_tokens']),r['price_status'])
 assert len(snapshots)==30 and sum(map(len,snapshots.values()))==42712
 return dict(sorted(snapshots.items()))
def chain(snapshots,dates,frequency):
 rows=[]
 # Strict positive two-sided tariffs for all scenarios; stable provider label
 # and mode; separate provider-balanced and equally-weighted model-key links.
 for alpha in SHARES:
  seg=1;level=100.;prev=None
  for d in dates:
   cur=snapshots[d]
   positive=lambda v:v[2]>0 and v[3]>0 and v[4]=='positive_listed'
   if prev is None:
    rows.append(dict(frequency=frequency,asof_date=d,previous_asof_date='',input_share=alpha,segment=seg,link_status='base',catalog_rows=len(cur),matched_keys=0,matched_provider_labels=0,provider_balanced_link_pct='',equal_key_link_pct='',provider_balanced_index=100.0,cut_keys='',rise_keys='',unchanged_keys=''))
   else:
    old=snapshots[prev];by=collections.defaultdict(list)
    for k in sorted(old.keys()&cur.keys()):
     a,b=old[k],cur[k]
     if a[:2]!=b[:2] or not positive(a) or not positive(b):continue
     ca=alpha*a[2]+(1-alpha)*a[3];cb=alpha*b[2]+(1-alpha)*b[3]
     by[a[0]].append(math.log(cb/ca))
    values=[x for xs in by.values() for x in xs]
    valid=len(values)>=MIN_KEYS and len(by)>=MIN_LABELS
    if valid:
     lp=statistics.fmean(statistics.fmean(xs) for xs in by.values())
     lk=statistics.fmean(values);level*=math.exp(lp)
    else:
     seg+=1;level=100.;lp=lk=None
    rows.append(dict(frequency=frequency,asof_date=d,previous_asof_date=prev,input_share=alpha,segment=seg,link_status='matched' if valid else 'insufficient_overlap_new_base',catalog_rows=len(cur),matched_keys=len(values),matched_provider_labels=len(by),provider_balanced_link_pct=100*math.expm1(lp) if valid else '',equal_key_link_pct=100*math.expm1(lk) if valid else '',provider_balanced_index=level,cut_keys=sum(x< -1e-12 for x in values),rise_keys=sum(x>1e-12 for x in values),unchanged_keys=sum(abs(x)<=1e-12 for x in values)))
   prev=d
 return rows
weekly=chain(weekly_snapshots(),W,'weekly_sunday_end')
ms=monthly_snapshots();monthly=chain(ms,sorted(ms),'monthly_start_prior_month_end')
# Legacy and all reviewed records, retain date basis; no by-date-only observations.
events=[]
for n in ('data/events/model_releases.csv','data/events/model_releases_expansion_02.csv'):
 for x in read(n):
  events.append({'event_id':x['event_id'],'organization':x['organization'],'model_family':x['model'],'event_date':x['announcement_date'],'event_kind':'legacy_open_announcement','cohort':'open_weight','date_basis':x['date_basis'],'source_url':x['source_url'],'source_table':n})
for n in ('data/collection_10/reviewed_event_evidence.csv','data/collection_13/reviewed_event_evidence.csv'):
 for x in read(n):
  k=x['event_kind'];c='open_weight' if k in ('open_weights_available','model_card_reported_release') else 'by_date_only' if k=='open_weights_available_by_date' else 'api_hosted'
  events.append({'event_id':x['event_id'],'organization':x['organization'],'model_family':x['model_family'],'event_date':x['event_date'],'event_kind':k,'cohort':c,'date_basis':x['date_basis'],'source_url':x['source_url'],'source_table':n})
assert collections.Counter(x['cohort'] for x in events)=={'open_weight':94,'api_hosted':22,'by_date_only':1}
assert len({x['event_id'] for x in events})==len(events)
def endweek(d):return d+dt.timedelta(days=6-d.weekday())
def org(s):return {'Nvidia':'NVIDIA','Google DeepMind':'Google','DeepMind':'Google','Alibaba':'Qwen','Meta AI':'Meta','Moonshot':'Moonshot AI'}.get(s,s)
for x in events:
 d=D(x['event_date']);x['week_ending']=endweek(d);x['inside_weekly_token_coverage']=x['week_ending'] in W
events.sort(key=lambda x:(x['event_date'],x['event_id']))
# source GPU weeks run Mon-Sun. Keep provisional and direct/reconstructed separate.
gpu=collections.defaultdict(dict)
for x in read('analysis/full_results/gpu_h100_series.csv'):
 if x['vintage'] not in ('historical','final'):continue
 end=D(x['week_start'])+dt.timedelta(days=6)
 assert end not in gpu[x['source']]
 gpu[x['source']][end]=float(x['index_base100'])
assert {k:len(v) for k,v in gpu.items()}=={'reconstructed':99,'observed':12}
token={x['asof_date']:x for x in weekly if x['input_share']==.75}
week_rows=[]
for w in W:
 rows=[x for x in events if x['week_ending']==w and x['cohort']!='by_date_only']
 def cnt(cohort):return sum(x['cohort']==cohort for x in rows)
 def od(cohort):return len({(org(x['organization']),x['event_date']) for x in rows if x['cohort']==cohort})
 week_rows.append({'week_ending':w,'open_event_records':cnt('open_weight'),'open_org_date_groups':od('open_weight'),'api_hosted_event_records':cnt('api_hosted'),'api_hosted_org_date_groups':od('api_hosted'),'event_ids':';'.join(x['event_id'] for x in rows),'token_index_75':token[w]['provider_balanced_index'],'token_matched_keys':token[w]['matched_keys'],'token_matched_provider_labels':token[w]['matched_provider_labels'],'gpu_h100_reconstructed_index':gpu['reconstructed'].get(w,''),'gpu_h100_observed_index':gpu['observed'].get(w,'')})
windows=[]
for cohort in ('open_weight','api_hosted'):
 weeks=sorted({x['week_ending'] for x in events if x['cohort']==cohort and x['week_ending'] in W})
 for source,g in sorted(gpu.items()):
  for h in (0,1,2,4):
   for w in weeks:
    a=w-dt.timedelta(days=7);b=w+dt.timedelta(days=7*h)
    path=[a+dt.timedelta(days=7*i) for i in range(h+2)]
    tgood=all(d in token for d in path) and len({token[d]['segment'] for d in path})==1
    ggood=all(d in g for d in path)
    ev=[x for x in events if x['cohort']==cohort and x['week_ending']==w]
    windows.append({'cohort':cohort,'gpu_source':source,'horizon_weeks_after_event_week':h,'event_week_ending':w,'event_records':len(ev),'org_date_groups':len({(org(x['organization']),x['event_date']) for x in ev}),'event_ids':';'.join(x['event_id'] for x in ev),'baseline_week_ending':a,'target_week_ending':b,'token_window_available':tgood,'gpu_window_available':ggood,'paired':tgood and ggood,'token_change_pct':100*(token[b]['provider_balanced_index']/token[a]['provider_balanced_index']-1) if tgood else '', 'gpu_change_pct':100*(g[b]/g[a]-1) if ggood else ''})
# Month-start alignment: source Mittal month start vs prior month-end LiteLLM snapshot;
# no forward fill or concatenation to GPU Economy.
mti={x['asof_date']:x for x in monthly if x['input_share']==.75}
mt=[]
for x in read('data/collection_04/mittal_gpu_index_202406_202609.csv.gz'):
 if x['gpu']!='H100' or x['form_factor']!='SXM' or x['segment']=='community':continue
 d=D(x['month']+'-01')
 if d not in mti:continue
 v=mti[d]
 mt.append({'month_start':d,'gpu_segment':x['segment'],'gpu_chain_index':x['chain_index_first_month_eq_100'],'gpu_chain_link':x['chain_link'],'gpu_providers':x['n_providers'],'token_asof_prior_month_end':d-dt.timedelta(days=1),'token_index_75':v['provider_balanced_index'],'token_chain_segment':v['segment'],'token_matched_keys':v['matched_keys'],'token_matched_labels':v['matched_provider_labels']})
assert len(mt)==108
outputs=[write('weekly_token_index.csv',weekly),write('month_start_token_index.csv',monthly),write('aligned_event_register.csv',events),write('weekly_price_event_panel.csv',week_rows),write('paired_weekly_event_windows.csv.gz',windows),write('mittal_month_start_alignment.csv',mt)]
summary=[]
for cohort in ('open_weight','api_hosted'):
 for source in sorted(gpu):
  for h in (0,1,2,4):
   r=[x for x in windows if x['cohort']==cohort and x['gpu_source']==source and x['horizon_weeks_after_event_week']==h]
   p=[x for x in r if x['paired']]
   summary.append({'cohort':cohort,'gpu_source':source,'horizon_weeks_after_event_week':h,'event_weeks':len(r),'paired_weeks':len(p),'records_in_paired_weeks':sum(x['event_records'] for x in p)})
man={'scope':'descriptive alignment only; not identified release effects','weekly_price_rows':177805,'weekly_observations':len(W),'weekly_matched_links_75':sum(x['link_status']=='matched' for x in token.values()),'monthly_observations':len(ms),'monthly_matched_links_75':sum(x['link_status']=='matched' for x in mti.values()),'weekly_first_ending':str(W[0]),'weekly_last_ending':str(W[-1]),'open_events':94,'api_hosted_events':22,'by_date_only_excluded':1,'open_event_records_inside_price_period':sum(x['cohort']=='open_weight' and x['inside_weekly_token_coverage'] for x in events),'open_event_weeks':sum(x['open_event_records']>0 for x in week_rows),'api_hosted_event_weeks':sum(x['api_hosted_event_records']>0 for x in week_rows),'gpu_final_week_counts':{k:len(v) for k,v in gpu.items()},'mittal_aligned_month_starts':len({x['month_start'] for x in mt}),'mittal_separate_segments':len({x['gpu_segment'] for x in mt}),'windows_summary':summary,'input_hashes':inputs,'outputs':outputs,'assumptions':'UTC Sunday catalogue snapshots; day-level event calendar dates assumed for week mapping; publication dates may differ from availability dates. Strict positive input/output; equal labels, not provider market share; catalog keys include aliases. Matched links require at least 20 keys and 3 labels; separate segments on inadequate coverage. No fills; event weeks not independent. GPU Economy direct vs reconstruction separate. Mittal month start aligned with previous month-end catalogue, not exact underlying quote time.'}
(OUT/'manifest.json').write_text(json.dumps(man,indent=2)+'\n')
print(json.dumps({k:v for k,v in man.items() if k not in ('input_hashes','outputs')},indent=2))
