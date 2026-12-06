"""Source-specific timing integration; no event-bin endpoint or regime splice.
Date bins are calendar labels, NOT inferred effective tariff timestamps. Stdlib.
"""
from pathlib import Path
import csv,gzip,io,json,datetime as dt,hashlib,math,statistics as st,collections
ROOT=Path(__file__).resolve().parents[2];OUT=Path(__file__).resolve().parent
D=dt.date.fromisoformat;DAY=dt.timedelta(days=1);WEEK=7*DAY
inputs={}
def sha(b):return hashlib.sha256(b).hexdigest()
def read(n):
 p=ROOT/n;b=p.read_bytes();inputs[n]=sha(b)
 if n.endswith('.gz'):b=gzip.decompress(b)
 return list(csv.DictReader(io.StringIO(b.decode('utf-8-sig'))))
def write(n,r):
 s=io.StringIO(newline='');w=csv.DictWriter(s,list(r[0]),lineterminator='\n');w.writeheader();w.writerows(r);b=s.getvalue().encode()
 if n.endswith('.gz'):b=gzip.compress(b,mtime=0)
 (OUT/n).write_bytes(b);return {'file':n,'rows':len(r),'bytes':len(b),'sha256':sha(b)}
def shift(d,n):
 y,m=divmod(d.year*12+d.month-1+n,12);return dt.date(y,m+1,1)
def weekstart(d):return d-d.weekday()*DAY
def monthstart(d):return d.replace(day=1)
def step(d,n,f):return d+n*WEEK if f=='weekly' else shift(d,n)
def end(d,f):return step(d,1,f)-DAY
def fmt(v):return round(v,10) if isinstance(v,float) else v
def clean(r):return {k:fmt(v) for k,v in r.items()}
E=read('data/collection_21/harmonized_event_register.csv.gz')
assert len(E)==289
def events_by(f,role,offset):
 cal=collections.defaultdict(list)
 for x in E:
  if x[role]=='out_of_scope':continue
  d=D(x['event_date'])+offset*DAY;cal[weekstart(d) if f=='weekly' else monthstart(d)].append(x)
 return cal
def label(es,role):
 c=collections.Counter(x[role] for x in es);o=c['open_weight_release'];cl=c['closed_service_candidate'];os=c['open_family_service'];u=c['other_market']
 broad='mixed_open_closed' if o and cl else 'open_only_weight_class' if o else 'closed_only_weight_class' if cl else 'other_registered' if es else 'none_registered'
 strict='mixed_open_closed' if o and cl else 'open_only_strict' if o and not u else 'closed_only_strict' if cl and not (os or u) else 'other_or_ambiguous' if es else 'none_registered'
 return broad,strict,o,cl,os,u
T={}
for x in read('data/collection_23/catalog_decomposition.csv.gz'):
 if float(x['input_share'])!=.75 or x['frequency']=='weekly_friday':continue
 f='weekly' if x['frequency']=='weekly_sunday' else 'monthly'
 d=D(x['catalog_date']);p=weekstart(d) if f=='weekly' else monthstart(d)
 assert (f,p) not in T and d==end(p,f);T[f,p]=x
assert len(T)==161
GP=collections.defaultdict(dict);excluded=[]
def add(source,regime,f,d,v,unit,basis,nominal,lo,hi,source_url,providers='',rented_share='',link=''):
 assert d not in GP[source,regime] and float(v)>0
 GP[source,regime][d]={'gpu_source':source,'gpu_regime':regime,'frequency':f,'period_start':str(d),'period_end':str(end(d,f)),'gpu_value':float(v),'gpu_unit':unit,'gpu_time_basis':basis,'gpu_nominal_date':str(nominal) if nominal else '', 'gpu_support_start_date':str(lo) if lo else '', 'gpu_support_end_date':str(hi) if hi else '', 'source_url':source_url,'provider_count':providers,'rental_state_share':rented_share,'source_link_type':link}
for x in read('analysis/full_results/gpu_h100_series.csv'):
 if x['vintage'] not in ('historical','final'):continue
 d=D(x['week_start']);z=end(d,'weekly')
 if x['source']=='reconstructed':
  add('gpu_economy_h100_reconstructed','week_end_catalogue','weekly',d,x['index_base100'],'index_points','ISO week-end catalogue state; effective price time unknown',z,z,z,'https://gpueconomy.com/methodology',x['providers'])
 else:
  # source uses latest eligible read per provider/region; no fabricated instant.
  add('gpu_economy_h100_observed','within_week_source_reads','weekly',d,x['index_base100'],'index_points','source weekly composite of latest eligible reads; exact support unverified',None,None,None,'https://gpueconomy.com/methodology',x['providers'])
slugs={'nvidia-a100','nvidia-h100','nvidia-h200','nvidia-b200','amd-mi300x'}
for x in read('data/collection_03/gpu_getdeploying_weekly.csv.gz'):
 if x['gpu_slug'] not in slugs or x['billing_type']!='ON_DEMAND' or x['reservation_months'] or x['date']>='2026-11-30':continue
 if int(x['provider_count'])<3 or float(x['provider_median_price'])<=0:continue
 d=D(x['date']);assert d.weekday()==0
 if d==D('2026-07-27'):
  excluded.append({'gpu_source':'getdeploying_'+x['gpu_slug'],'period_start':str(d),'reason':'mixed_sampling_regime_transition_week','provider_median_price':x['provider_median_price'],'provider_count':x['provider_count']});continue
 monday=d<D('2026-07-27')
 add('getdeploying_'+x['gpu_slug'],'monday_single_capture' if monday else 'within_week_daily_aggregate','weekly',d,x['provider_median_price'],'USD_per_GPU_hour','Monday capture (time unknown)' if monday else 'week aggregate of daily column medians; not Sunday close',d if monday else None,d,end(d,'weekly') if not monday else d,'https://getdeploying.com/dataset/gpu-prices',x['provider_count'])
assert len(excluded)==5
for x in read('data/collection_04/mittal_gpu_index_202406_202609.csv.gz'):
 if x['gpu']!='H100' or x['form_factor']!='SXM' or x['segment']=='community' or x['chain_link'] not in ('base','matched'):continue
 d=D(x['month']+'-01')
 add('mittal_h100_sxm_'+x['segment'],'month_start_catalogue','monthly',d,x['chain_index_first_month_eq_100'],'index_points','at or just after month start; exact support unverified',d,None,None,'https://github.com/rahilmittal1/gpu-price-history/tree/ee8820dd90d7715d8bb57cee03fb0882706d76c5',x['n_providers'],link=x['chain_link'])
for x in read('data/collection_19/realized_gpu_monthly.csv'):
 if x['partial_month_possible']=='True':continue
 d=D(x['calendar_month']+'-01')
 add('huang_rented_offer_'+x['gpu_name'].lower().replace(' ','_'),'calendar_month_offer_proxy','monthly',d,x['rental_usd_per_gpu_hour'],'USD_per_GPU_hour','available-day mean of weighted stratum p50 offer prices; not contract price',None,d,end(d,'monthly'),'https://doi.org/10.5281/zenodo.22053861',rented_share=x['utilization_share'])
assert len({k[0] for k in GP})==16 and len(GP)==21
assert sum(len(v) for v in GP.values())==595
cal0={f:events_by(f,'broad_role',0) for f in ('weekly','monthly')}
panel=[]
for (s,reg),vs in sorted(GP.items()):
 for p,x in sorted(vs.items()):
  f=x['frequency'];t=T.get((f,p))
  es=cal0[f][p];group,strict,o,cl,os,u=label(es,'broad_role')
  panel.append(clean({**x,'token_catalog_date':t['catalog_date'] if t else '', 'token_matched_provider_index':float(t['matched_provider_index']) if t else '', 'token_all_provider_index':float(t['all_provider_index']) if t else '', 'token_all_key_index':float(t['all_key_index']) if t else '', 'token_matched_keys':t['matched_keys'] if t else '', 'token_provider_labels':t['matched_provider_labels'] if t else '', 'group':group,'open_weight_records':o,'closed_candidate_records':cl,'open_family_service_records':os,'other_market_records':u,'event_ids':';'.join(e['event_id'] for e in es),'alignment':'same labeled calendar period; token end-of-period; GPU timing as recorded; not synchronous'}))
def build(role,offset,spec):
 out=[]
 for (source,reg),v in sorted(GP.items()):
  f=next(iter(v.values()))['frequency'];cal=events_by(f,role,offset)
  for h in ((1,2,4) if f=='weekly' else (1,2)):
   for p in sorted(v):
    a,b=step(p,-1,f),step(p,h,f);path=[step(a,i,f) for i in range(h+2)]
    if not all(d in v and (f,d) in T for d in path):continue
    # All endpoints are outside the event calendar period. No crossing the
    # excluded GetDeploying transition or any missing calendar period.
    assert end(a,f)<p and b>end(p,f)
    es=cal[p];g,strict,o,c,os,u=label(es,role)
    later=[e for j in range(1,h+1) for e in cal[step(p,j,f)]]
    ga,gb=v[a],v[b];ta,tb=T[f,a],T[f,b]
    assert D(ta['catalog_date'])<p and D(tb['catalog_date'])>end(p,f)
    links=[T[f,d] for d in path[1:]]
    matched=sum(float(x['matched_provider_log_pp']) for x in links)
    ent=sum(float(x['entry_within_provider_log_pp']) for x in links)
    ext=sum(float(x['exit_within_provider_log_pp']) for x in links)
    comp=sum(float(x['provider_current_composition_log_pp'])+float(x['provider_prior_composition_log_pp']) for x in links)
    total=100*math.log(float(tb['all_provider_index'])/float(ta['all_provider_index']))
    assert abs(total-matched-ent-ext-comp)<1e-7
    tr=100*(float(tb['matched_provider_index'])/float(ta['matched_provider_index'])-1)
    assert abs(100*math.expm1(matched/100)-tr)<1e-7
    gpu=100*(gb['gpu_value']/ga['gpu_value']-1)
    occupancy=100*(float(gb['rental_state_share'])-float(ga['rental_state_share'])) if ga['rental_state_share']!='' and gb['rental_state_share']!='' else ''
    out.append(clean({'specification':spec,'frequency':f,'gpu_source':source,'gpu_regime':reg,'event_period_start':str(p),'event_period_end':str(end(p,f)),'horizon_periods_after_event_period':h,'returns_spanned':h+1,'baseline_period_start':str(a),'target_period_start':str(b),'gpu_baseline_nominal_date':ga['gpu_nominal_date'],'gpu_target_nominal_date':gb['gpu_nominal_date'],'gpu_baseline_support_start':ga['gpu_support_start_date'],'gpu_baseline_support_end':ga['gpu_support_end_date'],'gpu_target_support_start':gb['gpu_support_start_date'],'gpu_target_support_end':gb['gpu_support_end_date'],'token_baseline_catalog_date':ta['catalog_date'],'token_target_catalog_date':tb['catalog_date'],'group':g,'strict_start_group':strict,'open_records':o,'closed_records':c,'open_family_api_records':os,'other_market_records':u,'event_ids':';'.join(e['event_id'] for e in es),'later_registered_records':len(later),'no_later_registered_events':not later,'gpu_change_pct':gpu,'token_matched_change_pct':tr,'token_all_provider_change_pct':100*math.expm1(total/100),'token_matched_log_pp':matched,'token_entry_within_provider_log_pp':ent,'token_exit_within_provider_log_pp':ext,'token_provider_composition_log_pp':comp,'token_all_provider_log_pp':total,'rental_state_change_pp':occupancy,'support_interval_known':bool(ga['gpu_support_end_date'] and gb['gpu_support_start_date'])}))
 return out
specs=[('broad_75','broad_role',0),('core_75','core_role',0),('broad_minus1','broad_role',-1),('broad_plus1','broad_role',1)]
windows=[]
for s,r,o in specs:windows+=build(r,o,s)
base=[r for r in windows if r['specification']=='broad_75']
groups=collections.defaultdict(list)
for r in windows:groups[(r['specification'],r['frequency'],r['gpu_source'],r['gpu_regime'],r['horizon_periods_after_event_period'])].append(r)
def med(a,k):
 x=[v[k] for v in a if v[k]!=''];return fmt(st.median(x)) if x else ''
summary=[]
for k,rs in sorted(groups.items()):
 for g in ('open_only_weight_class','closed_only_weight_class','mixed_open_closed','other_registered','none_registered'):
  a=[x for x in rs if x['group']==g]
  summary.append({'specification':k[0],'frequency':k[1],'gpu_source':k[2],'gpu_regime':k[3],'horizon_periods_after_event_period':k[4],'group':g,'n':len(a),'n_later_registered':sum(x['later_registered_records']>0 for x in a),'n_strict_isolated':sum(x['strict_start_group'] in ('open_only_strict','closed_only_strict') and x['no_later_registered_events'] for x in a),'median_gpu_change_pct':med(a,'gpu_change_pct'),'median_token_matched_change_pct':med(a,'token_matched_change_pct'),'median_token_all_provider_change_pct':med(a,'token_all_provider_change_pct'),'median_token_matched_log_pp':med(a,'token_matched_log_pp'),'median_token_entry_within_provider_log_pp':med(a,'token_entry_within_provider_log_pp'),'median_token_exit_within_provider_log_pp':med(a,'token_exit_within_provider_log_pp'),'median_token_provider_composition_log_pp':med(a,'token_provider_composition_log_pp'),'median_rental_state_change_pp':med(a,'rental_state_change_pp')})
outputs=[write('source_period_panel.csv.gz',panel),write('excluded_gpu_transition.csv',excluded),write('outside_event_period_windows.csv.gz',base),write('timing_comparison_summary.csv.gz',summary)]
m={'gpu_sources':16,'source_regimes':21,'source_period_rows':len(panel),'getdeploying_excluded_transition_rows':len(excluded),'baseline_windows':len(base),'all_scenario_windows':len(windows),'summary_rows':len(summary),'input_hashes':inputs,'outputs':outputs,'limits':'Outside-event-bin endpoint comparison, not exact response lag; time-of-day/effective tariff dates unknown. GPU support intervals known only where source semantics support labels; direct and Mittal support not invented. Month-start GPU paired with same-month-end catalogue by calendar bin, not simultaneous. CP21 prior-month-end alignment retained as legacy; no concatenation. Source regime crossings excluded. Later registered events include all days in intervening bins (conservative); no-event not verified untreated. Summaries of component medians need not add; each individual window exact log accounting.'}
(OUT/'timing_manifest.json').write_text(json.dumps(m,indent=2)+'\n')
print('panels',len(panel),'baseline',len(base),'all',len(windows),'summary',len(summary))
for x in summary:
 if x['specification']=='broad_75' and x['gpu_source'] in ('gpu_economy_h100_reconstructed','getdeploying_nvidia-h100','huang_rented_offer_h100_sxm') and x['horizon_periods_after_event_period'] in (1,4) and x['group'] in ('open_only_weight_class','closed_only_weight_class','mixed_open_closed'):
  print(x)
