"""Event-level descriptive profiles linked to unique calendar windows.
The release date is a calendar anchor, NOT a treatment time known to be
synchronous with prices. No event-specific causal ranking or effect estimator.
Stdlib only. All earlier frozen outputs unchanged.
"""
from pathlib import Path
import csv,gzip,io,json,hashlib,collections,datetime as dt,math,statistics as st
ROOT=Path(__file__).resolve().parents[2];OUT=Path(__file__).resolve().parent
D=dt.date.fromisoformat;DAY=dt.timedelta(days=1);W=7*DAY
sha=lambda b:hashlib.sha256(b).hexdigest();inputs={}
def read(n):
 b=(ROOT/n).read_bytes();inputs[n]=sha(b)
 if n.endswith('.gz'):b=gzip.decompress(b)
 return list(csv.DictReader(io.StringIO(b.decode())))
def write(n,rs):
 assert rs,n
 s=io.StringIO(newline='');w=csv.DictWriter(s,list(rs[0]),lineterminator='\n');w.writeheader();w.writerows(rs);b=s.getvalue().encode()
 if n.endswith('.gz'):b=gzip.compress(b,mtime=0)
 (OUT/n).write_bytes(b);return {'file':n,'rows':len(rs),'bytes':len(b),'sha256':sha(b)}
def clean(r):return {k:round(v,10) if isinstance(v,float) else v for k,v in r.items()}
def shift(d,h,f):
 if f=='weekly':return d+h*W
 y,m=divmod(d.year*12+d.month-1+h,12);return dt.date(y,m+1,1)
def start(d,f):return d-d.weekday()*DAY if f=='weekly' else d.replace(day=1)
def end(d,f):return d+6*DAY if f=='weekly' else shift(d,1,f)-DAY
F={'weekly':(D('2024-06-03'),D('2026-11-23'),(0,1,2,4)),'monthly':(D('2024-06-01'),D('2026-11-01'),(0,1,2))}
cal={}
for f,(lo,hi,hs) in F.items():
 ds=[];d=lo
 while d<=hi:ds.append(d);d=shift(d,1,f)
 cal[f]=ds
assert len(cal['weekly'])==130 and len(cal['monthly'])==30
E=read('data/collection_33/final_event_register.csv.gz');assert len(E)==292
# Broad and core differ only as exposure definitions, not sample selection.
def role_group(es,role):
 a={r[role] for r in es}
 o='open_weight_release' in a;c='closed_service_candidate' in a
 return 'mixed' if o and c else 'open_only' if o else 'closed_only' if c else 'other_registered' if a-{'out_of_scope'} else 'none_registered'
event_maps={}
for f in F:
 for off in (-1,0,1):
  bins=collections.defaultdict(list)
  for e in E:
   if e['broad_role']!='out_of_scope':bins[start(D(e['event_date'])+off*DAY,f)].append(e)
  event_maps[f,off]=bins
# Each source has own level support and regime; no mixing different series.
catalog={};levels=collections.defaultdict(dict)
def add(s,f,d,v,unit,source,regime,scope,kind='log'):
 meta={'series_id':s,'frequency':f,'unit':unit,'change_unit':'percentage_points' if kind=='share' else 'percent','source_file':source,'regime':regime,'measurement_scope':scope}
 if s in catalog:assert catalog[s]==meta
 else:catalog[s]=meta
 assert d not in levels[s] and math.isfinite(v) and (0<=v<=1 if kind=='share' else v>0),(s,d,v)
 levels[s][d]=v
T='data/collection_29/comparability_weekly_sensitivity.csv'
for r in read(T):
 d=start(D(r['week_ending']),'weekly')
 for s,col in [('token_raw','raw_index'),('token_scope_fix_timing','fix29_delay_exclude_all_index')]:
  add(s,'weekly',d,float(r[col]),'index',T,'first_parent_catalogue', '75% input, equal provider labels, matched keys; sensitivity not corrected market price' if s!='token_raw' else '75% input, equal provider labels, matched keys; raw catalogue')
# Explicit 2024-06-02 baseline level (outside event-bin calendar).
for s in ('token_raw','token_scope_fix_timing'):
 levels[s][D('2024-05-27')]=100.
H='data/collection_25/history_price_indices.csv.gz'
for r in read(H):
 if r['history']!='first_parent' or float(r['input_share'])!=.75:continue
 d=start(D(r['week_ending']),'weekly')
 add('token_dynamic_provider','weekly',d,float(r['dynamic_provider_index']),'index',H,'first_parent_catalogue','all listed eligible keys; changing composition')
H='data/collection_26/other_cadence_indices.csv.gz'
for r in read(H):
 if r['frequency']!='monthly_end' or r['history']!='first_parent' or float(r['input_share'])!=.75:continue
 d=start(D(r['catalog_date']),'monthly')
 for s,col in [('token_monthly_raw','matched_provider_index'),('token_monthly_dynamic','dynamic_provider_index')]:
  add(s,'monthly',d,float(r[col]),'index',H,'first_parent_month_end','75% input catalogue; monthly chain; no weekly correction extrapolation')
G='data/collection_26/updated_source_period_panel.csv.gz'
for r in read(G):
 s=r['gpu_source']+'__'+r['gpu_regime'];f=r['frequency'];d=D(r['period_start'])
 add(s,f,d,float(r['gpu_value']),r['gpu_unit'],G,r['gpu_regime'],r['gpu_time_basis']+'; '+r['alignment'])
M='data/collection_30/market_periods.csv.gz'
for r in read(M):
 if r['complete_calendar_count']!='True':continue
 f=r['frequency'];d=D(r['period_start']);g=r['gpu_name'].lower().replace(' ','_')
 # H100/A100 count and price series split by recorded source instance,
 # to prevent treating a backfill/live transition as a comparable change.
 reg=r['stratum_source_instances'] or 'aggregate_instance_not_resolved'
 if ';' in reg:continue
 reg=reg.replace(':','_')
 for col,kind,unit in [('mean_total_observed_count','stock','GPU_count_gauge'),('mean_rented_state_count','rented','GPU_count_gauge'),('mean_daily_rented_share','share','fraction'),('rented_offer_usd_per_gpu_hour','rented_offer','USD_per_GPU_hour')]:
  if not r[col]:continue
  s='farm_'+g+'_'+kind+'__'+f+'__'+reg
  add(s,f,d,float(r[col]),unit,M,reg,'observed verified marketplace counts or count-weighted daily stratum p50 offer proxy; no global capacity or invoice','share' if kind=='share' else 'log')
# Compute each calendar-window once per series. Include no-registered-event
# windows as descriptive references, NOT untreated controls. Complete
# post support required, pre support separately disclosed.
windows=[];lookup={};support=[]
for s,m in sorted(catalog.items()):
 f=m['frequency'];hs=F[f][2];V=levels[s];is_share=m['change_unit']=='percentage_points'
 def change(a,b):
  return 100*(V[b]-V[a]) if is_share else 100*math.log(V[b]/V[a])
 def ordinary(v):return v if is_share else 100*math.expm1(v/100)
 ns=0;np=0
 for d in cal[f]:
  for h in hs:
   a=shift(d,-1,f);b=shift(d,h,f);n=h+1
   path=[shift(a,k,f) for k in range(n+1)]
   if not all(t in V for t in path):continue
   z=change(a,b);prepath=[shift(a,-k,f) for k in range(n+1)]
   pre=change(prepath[-1],a) if all(t in V for t in prepath) else None
   r={'series_id':s,'frequency':f,'anchor_period_start':str(d),'horizon_periods_after_anchor':h,'baseline_period_end':str(end(a,f)),'target_period_end':str(end(b,f)),'links':n,'post_change':ordinary(z),'post_additive_change':z,'pre_equal_length_change':ordinary(pre) if pre is not None else '', 'pre_additive_change':pre if pre is not None else '', 'post_minus_pre_additive':z-pre if pre is not None else ''}
   windows.append(clean(r));lookup[s,d,h]=r;ns+=1;np+=pre is not None
 support.append({'series_id':s,'frequency':f,'n_levels':len(V),'first_period_start':str(min(V)),'last_period_start':str(max(V)),'complete_post_windows':ns,'complete_pre_post_windows':np})
# Calendar exposure counts, by date sensitivity. Count other registered org-days
# across event week and future horizon. For all registered records, include
# auxiliary/announcement contexts; out-of-scope excluded.
contexts=[];ctx={}
for f in F:
 for off in (-1,0,1):
  bins=event_maps[f,off]
  for d in cal[f]:
   for h in F[f][2]:
    es=bins[d];post=[r for i in range(h+1) for r in bins[shift(d,i,f)]]
    later=[r for i in range(1,h+1) for r in bins[shift(d,i,f)]]
    pre=[r for i in range(-h-1,0) for r in bins[shift(d,i,f)]]
    r={'frequency':f,'date_shift_days':off,'anchor_period_start':str(d),'horizon_periods_after_anchor':h,'broad_group':role_group(es,'broad_role'),'core_group':role_group(es,'core_role'),'anchor_records':len(es),'anchor_org_days':len({x['org_day_cluster'] for x in es}),'post_records':len(post),'post_org_days':len({x['org_day_cluster'] for x in post}),'later_records':len(later),'later_org_days':len({x['org_day_cluster'] for x in later}),'pre_equal_length_records':len(pre),'pre_equal_length_org_days':len({x['org_day_cluster'] for x in pre})}
    contexts.append(r);ctx[f,off,d,h]=r
# Cohort summaries use one anchor/source window, not one record per model.
groups=collections.defaultdict(list)
for (s,d,h),r in lookup.items():
 f=r['frequency']
 for off in (-1,0,1):
  c=ctx[f,off,d,h]
  for role in ('broad','core'):
   groups[s,f,off,role,h,c[role+'_group']].append((r,c))
summary=[]
for k,a in sorted(groups.items()):
 post=[r['post_change'] for r,c in a];p=[r['post_minus_pre_additive'] for r,c in a if r['post_minus_pre_additive']!='']
 summary.append(clean({'series_id':k[0],'frequency':k[1],'date_shift_days':k[2],'event_definition':k[3],'horizon_periods_after_anchor':k[4],'group':k[5],'calendar_windows':len(a),'pre_post_supported_windows':len(p),'later_registered_event_windows':sum(c['later_records']>0 for r,c in a),'single_registered_org_day_windows':sum(c['post_org_days']==1 for r,c in a),'median_post_change':st.median(post),'median_post_minus_pre_additive':st.median(p) if p else '', 'positive':sum(v>1e-9 for v in post),'negative':sum(v<-1e-9 for v in post),'near_zero':sum(abs(v)<=1e-9 for v in post)}))
# Link every model record to exact calendar anchor(s). No hidden aggregation
# into a "model effect". Source support is found by lookup, absent = missing.
links=[]
for e in E:
 for f in F:
  for off in (-1,0,1):
   d=start(D(e['event_date'])+off*DAY,f)
   h=4 if f=='weekly' else 2
   c=ctx.get((f,off,d,h))
   links.append({'event_id':e['event_id'],'frequency':f,'date_shift_days':off,'anchor_period_start':str(d),'anchor_inside_analysis_calendar':d in cal[f],'broad_role':e['broad_role'],'core_role':e['core_role'],'anchor_org_days':c['anchor_org_days'] if c else '', 'other_registered_org_days_through_max_horizon':c['post_org_days']-1 if c and e['broad_role']!='out_of_scope' else '', 'later_records_through_max_horizon':c['later_records'] if c else ''})
# One concise profile per event. Farm series selected only if exactly one
# regime supplies complete support. No time-span splice. Primary weekly
# h=4 means five links from prior Sunday to fourth Sunday after event week.
aliases={'token_raw':['token_raw'],'token_scope_fix_timing':['token_scope_fix_timing'],'token_dynamic':['token_dynamic_provider'],'h100_catalogue':['gpu_economy_h100_reconstructed__week_end_catalogue']}
for g in ('h100_sxm','a100_sxm4'):
 for k in ('rented_offer','stock','share'):
  aliases[g+'_'+k]=sorted(s for s in catalog if s.startswith('farm_'+g+'_'+k+'__weekly__'))
def window(prefix,d,h):
 found=[lookup[s,d,h] for s in aliases[prefix] if (s,d,h) in lookup]
 assert len(found)<=1,(prefix,d,h)
 return found[0] if found else None
profiles=[]
for e in E:
 d=start(D(e['event_date']),'weekly');c=ctx.get(('weekly',0,d,4))
 row={**e,'anchor_week_start':str(d),'anchor_week_ending':str(end(d,'weekly')),'anchor_org_days':c['anchor_org_days'] if c else '', 'post_org_days_5_links':c['post_org_days'] if c else '', 'later_event_records_5_links':c['later_records'] if c else '', 'other_registered_org_days_5_links':c['post_org_days']-1 if c and e['broad_role']!='out_of_scope' else ''}
 for label in aliases:
  for h in (1,4):
   r=window(label,d,h)
   row[label+'_h'+str(h)+'_change']=r['post_change'] if r else ''
  r=window(label,d,4)
  row[label+'_h4_pre_change']=r['pre_equal_length_change'] if r else ''
  row[label+'_h4_net_additive']=r['post_minus_pre_additive'] if r else ''
  row[label+'_h4_series_id']=r['series_id'] if r else ''
 # Largest absolute single-week observed change and first >=0.5% move
 # AFTER event week (weeks 1–4). All five levels required in one regime.
 # This is not a lag estimate and no claim change due to focal event.
 for label in ('token_raw','token_scope_fix_timing','h100_catalogue','h100_sxm_rented_offer','a100_sxm4_rented_offer'):
  rr=window(label,d,4)
  vals=[]
  if rr:
   v=levels[rr['series_id']]
   for h in range(1,5):
    a=shift(d,h-1,'weekly');b=shift(d,h,'weekly')
    vals.append((h,100*(v[b]/v[a]-1)))
  best=max(vals,key=lambda z:(abs(z[1]),-z[0])) if vals else None
  first=next((h for h,v in vals if abs(v)>=.5),None)
  row[label+'_peak_abs_week_offset']=best[0] if best else ''
  row[label+'_peak_week_change_pct']=best[1] if best else ''
  row[label+'_first_abs_ge_0_5pct_offset']=first if first is not None else ''
 profiles.append(clean(row))
# Preselected illustrative cases, not a ranking by magnitude or significance.
ids=['llama3.1-20240723','deepseek-r1-20250120','qwen3-20250429','oa-gpt41','openai-gpt5-api','anthropic-sonnet45','cp33-cognition-swe2-flash','cp33-zai-glm54']
examples=[next(r for r in profiles if r['event_id']==id) for id in ids]
# Support statistics on UNIQUE calendar windows and registry records separately.
def valid(v):return v!=''
a=[r for r in profiles if r['broad_role'] in ('open_weight_release','closed_service_candidate')]
full=[r for r in a if valid(r['token_raw_h4_change']) and valid(r['h100_sxm_rented_offer_h4_change']) and valid(r['a100_sxm4_rented_offer_h4_change'])]
unique={r['anchor_week_start'] for r in full}
overlap=[r for r in full if r['other_registered_org_days_5_links']>0]
cp=[r for r in profiles if r['broad_role'] in ('open_weight_release','closed_service_candidate') and valid(r['token_raw_h4_change'])]
meta={'event_records':len(E),'weekly_main_group_records':len(a),'calendar_weeks':len(cal['weekly']),'calendar_months':len(cal['monthly']),'series':len(catalog),'windows':len(windows),'contexts':len(contexts),'cohort_summaries':len(summary),'event_anchor_links':len(links),'full_joint_h4_main_role_records':len(full),'full_joint_h4_unique_weeks':len(unique),'full_joint_h4_records_with_other_org_days':len(overlap),'full_joint_h4_unique_weeks_with_other_org_days':len({r['anchor_week_start'] for r in overlap}),'main_role_h4_token_supported_records':len(cp),'main_role_h4_token_unique_weeks':len({r['anchor_week_start'] for r in cp}),'limits':'Registered calendar co-movement only. Same-week and subsequent events overlap; source-specific time basis, selected samples, raw/sensitivity catalogue and GPU proxy differ. Equal-length pre comparison not DiD. Peak and threshold offset exploratory, not market response delay. Missing source support is blank. No causal individual ranking or inference.'}
outputs=[write('series_catalog.csv',list(catalog.values())),write('series_support.csv',support),*[write(f'calendar_windows_{i//1500+1:02d}.csv.gz',windows[i:i+1500]) for i in range(0,len(windows),1500)],write('calendar_context.csv.gz',contexts),write('cohort_summaries.csv.gz',summary),write('event_calendar_links.csv.gz',links),write('model_event_profiles.csv.gz',profiles)]
m={**meta,'input_hashes':inputs,'outputs':outputs,'example_event_ids':ids}
(OUT/'manifest.json').write_text(json.dumps(m,indent=2)+'\n')
print(json.dumps(meta,indent=2))
for r in examples:print('example',r['model_family'],r['event_date'],r['other_registered_org_days_5_links'],r['token_raw_h4_change'],r['token_scope_fix_timing_h4_change'],r['h100_sxm_rented_offer_h4_change'],r['a100_sxm4_rented_offer_h4_change'],r['h100_sxm_stock_h4_change'])
for r in summary:
 if r['date_shift_days']==0 and r['event_definition']=='broad' and r['horizon_periods_after_anchor']==4 and r['series_id'] in ('token_raw','token_scope_fix_timing','gpu_economy_h100_reconstructed__week_end_catalogue','farm_h100_sxm_rented_offer__weekly__backfill','farm_h100_sxm_rented_offer__weekly__vastai-exporter_8622'):
  print('group',r)
