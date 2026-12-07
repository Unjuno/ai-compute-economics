"""Recompute source windows, event counts, summaries and every model profile.
No source synchronization or causal verification claimed. Independent ratio
arithmetic and interval enumeration; never import the analysis builder.
"""
from pathlib import Path
import csv,gzip,json,math,hashlib,collections,datetime as dt,statistics as st
OUT=Path(__file__).resolve().parent;ROOT=OUT.parents[1]
D=dt.date.fromisoformat;DAY=dt.timedelta(days=1);W=7*DAY
sha=lambda b:hashlib.sha256(b).hexdigest()
def read(n):
 p=ROOT/n;return list(csv.DictReader(gzip.open(p,'rt') if p.suffix=='.gz' else p.open()))
def loc(n):return read('data/collection_34/'+n)
def near(a,b,tol=5e-7):
 assert math.isclose(float(a),float(b),abs_tol=tol,rel_tol=1e-9),(a,b)
def cmp(a,b):
 if b=='':assert a==''
 else:near(a,b)
def period(d,f):
 return d-dt.timedelta(days=d.weekday()) if f=='weekly' else d.replace(day=1)
def advance(d,k,f):
 if f=='weekly':return d+dt.timedelta(weeks=k)
 x=d.year*12+d.month-1+k
 return dt.date(x//12,x%12+1,1)
def last(d,f):return advance(d,1,f)-DAY
m=json.loads((OUT/'manifest.json').read_text())
for n,h in m['input_hashes'].items():assert sha((ROOT/n).read_bytes())==h,n
for r in m['outputs']:
 p=OUT/r['file'];assert sha(p.read_bytes())==r['sha256'] and p.stat().st_size==r['bytes'] and len(loc(r['file']))==r['rows']
cat={r['series_id']:r for r in loc('series_catalog.csv')};assert len(cat)==76
sources={f:read(f) for f in {r['source_file'] for r in cat.values()}}
V={}
# Resolve each stored series using its declared source and literal scope.
for s,c in cat.items():
 f=c['frequency'];rows=sources[c['source_file']];v={}
 for r in rows:
  d=None;x=None
  if s in ('token_raw','token_scope_fix_timing'):
   d=period(D(r['week_ending']),f);x=r['raw_index' if s=='token_raw' else 'fix29_delay_exclude_all_index']
  elif s=='token_dynamic_provider':
   if r['history']=='first_parent' and float(r['input_share'])==.75:d=period(D(r['week_ending']),f);x=r['dynamic_provider_index']
  elif s.startswith('token_monthly_'):
   if r['history']=='first_parent' and float(r['input_share'])==.75 and r['frequency']=='monthly_end':
    d=period(D(r['catalog_date']),f);x=r['matched_provider_index' if s.endswith('raw') else 'dynamic_provider_index']
  elif s.startswith('farm_'):
   p=s.split('__');reg=r['stratum_source_instances'] or 'aggregate_instance_not_resolved'
   if r['frequency']==f and r['complete_calendar_count']=='True' and reg.replace(':','_')==p[2]:
    g=r['gpu_name'].lower().replace(' ','_')
    for key,col in [('stock','mean_total_observed_count'),('rented','mean_rented_state_count'),('share','mean_daily_rented_share'),('rented_offer','rented_offer_usd_per_gpu_hour')]:
     if p[0]=='farm_'+g+'_'+key and r[col]:d=D(r['period_start']);x=r[col]
  else:
   if s==r['gpu_source']+'__'+r['gpu_regime'] and r['frequency']==f:d=D(r['period_start']);x=r['gpu_value']
  if d is not None:assert d not in v;v[d]=float(x)
 if s in ('token_raw','token_scope_fix_timing'):v[D('2024-05-27')]=100.
 assert v and all(math.isfinite(x) and (0<=x<=1 if c['change_unit']=='percentage_points' else x>0) for x in v.values())
 V[s]=v
cal={'weekly':[D('2024-06-03')+i*W for i in range(130)],'monthly':[advance(D('2024-06-01'),i,'monthly') for i in range(30)]}
hs={'weekly':(0,1,2,4),'monthly':(0,1,2)}
R=[r for x in m['outputs'] if x['file'].startswith('calendar_windows_') for r in loc(x['file'])]
windows={(r['series_id'],D(r['anchor_period_start']),int(r['horizon_periods_after_anchor'])):r for r in R}
assert len(R)==len(windows)==12572
def change(s,a,b):
 v=V[s]
 if cat[s]['change_unit']=='percentage_points':
  z=100*(v[b]-v[a]);return z,z
 ratio=v[b]/v[a]
 return 100*(ratio-1),100*(math.log(v[b])-math.log(v[a]))
seen=set();support={}
for s,v in V.items():
 f=cat[s]['frequency'];post=pre=0
 for d in cal[f]:
  for h in hs[f]:
   k=(s,d,h);ds=[advance(d,i,f) for i in range(-1,h+1)]
   if not all(t in v for t in ds):assert k not in windows;continue
   r=windows[k];seen.add(k);post+=1
   assert r['baseline_period_end']==str(last(ds[0],f)) and r['target_period_end']==str(last(ds[-1],f)) and int(r['links'])==h+1
   a,b=change(s,ds[0],ds[-1]);near(r['post_change'],a);near(r['post_additive_change'],b)
   pr=[advance(d,i,f) for i in range(-h-2,0)]
   if all(t in v for t in pr):
    pre+=1;x,y=change(s,pr[0],pr[-1]);near(r['pre_equal_length_change'],x);near(r['pre_additive_change'],y);near(r['post_minus_pre_additive'],b-y)
   else:assert not r['pre_equal_length_change'] and not r['pre_additive_change'] and not r['post_minus_pre_additive']
 support[s]=(len(v),post,pre)
assert seen==set(windows)
for r in loc('series_support.csv'):
 s=r['series_id'];assert tuple(int(r[k]) for k in ('n_levels','complete_post_windows','complete_pre_post_windows'))==support[s]
 assert r['first_period_start']==str(min(V[s])) and r['last_period_start']==str(max(V[s]))
E=read('data/collection_33/final_event_register.csv.gz');e_by={r['event_id']:r for r in E};assert len(e_by)==292
def selected(a,b,offset):
 return [r for r in E if r['broad_role']!='out_of_scope' and a<=D(r['event_date'])+offset*DAY<=b]
def group(rows,role):
 roles={r[role+'_role'] for r in rows};o='open_weight_release'in roles;c='closed_service_candidate'in roles
 if o and c:return 'mixed'
 if o:return 'open_only'
 if c:return 'closed_only'
 return 'other_registered' if rows else 'none_registered'
def ct(rows):return len(rows),len({r['org_day_cluster'] for r in rows})
contexts={(r['frequency'],int(r['date_shift_days']),D(r['anchor_period_start']),int(r['horizon_periods_after_anchor'])):r for r in loc('calendar_context.csv.gz')}
assert len(contexts)==1830
for f,ds in cal.items():
 for off in (-1,0,1):
  for d in ds:
   for h in hs[f]:
    r=contexts[f,off,d,h];a=selected(d,last(d,f),off);b=selected(d,last(advance(d,h,f),f),off);c=selected(advance(d,1,f),last(advance(d,h,f),f),off);p=selected(advance(d,-h-1,f),d-DAY,off)
    for key,v in [('anchor',a),('post',b),('later',c),('pre_equal_length',p)]:
     n,o=ct(v);assert int(r[key+'_records'])==n and int(r[key+'_org_days'])==o
    for role in ('broad','core'):assert r[role+'_group']==group(a,role)
# Verify all summaries from independently enumerated window and exposure keys.
groups=collections.defaultdict(list)
for (s,d,h),r in windows.items():
 f=cat[s]['frequency']
 for off in (-1,0,1):
  c=contexts[f,off,d,h]
  for role in ('broad','core'):
   groups[s,f,off,role,h,c[role+'_group']].append((r,c))
summary=loc('cohort_summaries.csv.gz');assert len(summary)==len(groups)==6043
for r in summary:
 k=(r['series_id'],r['frequency'],int(r['date_shift_days']),r['event_definition'],int(r['horizon_periods_after_anchor']),r['group'])
 a=groups[k];post=[float(x['post_change']) for x,c in a];pre=[float(x['post_minus_pre_additive']) for x,c in a if x['post_minus_pre_additive']!='']
 assert int(r['calendar_windows'])==len(a) and int(r['pre_post_supported_windows'])==len(pre)
 assert int(r['later_registered_event_windows'])==sum(int(c['later_records'])>0 for x,c in a)
 assert int(r['single_registered_org_day_windows'])==sum(int(c['post_org_days'])==1 for x,c in a)
 near(r['median_post_change'],st.median(post));cmp(r['median_post_minus_pre_additive'],st.median(pre) if pre else '')
 assert int(r['positive'])==sum(x>1e-9 for x in post) and int(r['negative'])==sum(x<-1e-9 for x in post) and int(r['near_zero'])==sum(abs(x)<=1e-9 for x in post)
links=loc('event_calendar_links.csv.gz');assert len(links)==1752 and len({(r['event_id'],r['frequency'],r['date_shift_days']) for r in links})==1752
for r in links:
 e=e_by[r['event_id']];f=r['frequency'];off=int(r['date_shift_days']);d=period(D(e['event_date'])+off*DAY,f);h=max(hs[f])
 assert r['anchor_period_start']==str(d) and (r['anchor_inside_analysis_calendar']=='True')==(d in cal[f])
 c=contexts.get((f,off,d,h))
 assert r['anchor_org_days']==(c['anchor_org_days'] if c else '')
 assert r['other_registered_org_days_through_max_horizon']==(str(int(c['post_org_days'])-1) if c and e['broad_role']!='out_of_scope' else '')
 assert r['later_records_through_max_horizon']==(c['later_records'] if c else '')
profiles=loc('model_event_profiles.csv.gz');assert len(profiles)==292 and len({r['event_id'] for r in profiles})==292
prefix={'token_raw':['token_raw'],'token_scope_fix_timing':['token_scope_fix_timing'],'token_dynamic':['token_dynamic_provider'],'h100_catalogue':['gpu_economy_h100_reconstructed__week_end_catalogue']}
for g in ('h100_sxm','a100_sxm4'):
 for k in ('rented_offer','stock','share'):
  prefix[g+'_'+k]=[s for s in V if s.startswith('farm_'+g+'_'+k+'__weekly__')]
for r in profiles:
 e=e_by[r['event_id']];assert all(r[k]==v for k,v in e.items())
 d=period(D(e['event_date']),'weekly');c=contexts.get(('weekly',0,d,4))
 assert r['anchor_week_start']==str(d) and r['anchor_week_ending']==str(last(d,'weekly'))
 for a,b in [('anchor_org_days','anchor_org_days'),('post_org_days_5_links','post_org_days'),('later_event_records_5_links','later_records')]:assert r[a]==(c[b] if c else '')
 assert r['other_registered_org_days_5_links']==(str(int(c['post_org_days'])-1) if c and e['broad_role']!='out_of_scope' else '')
 for label,ss in prefix.items():
  for h in (1,4):
   a=[windows[s,d,h] for s in ss if (s,d,h) in windows];assert len(a)<=1
   cmp(r[label+'_h'+str(h)+'_change'],float(a[0]['post_change']) if a else '')
  if a:
   x=a[0];assert r[label+'_h4_series_id']==x['series_id']
   for k,col in [('pre_change','pre_equal_length_change'),('net_additive','post_minus_pre_additive')]:cmp(r[label+'_h4_'+k],x[col])
  else:assert not r[label+'_h4_series_id'] and not r[label+'_h4_pre_change'] and not r[label+'_h4_net_additive']
  if label+'_peak_abs_week_offset' in r:
   vals=[(i,change(a[0]['series_id'],advance(d,i-1,'weekly'),advance(d,i,'weekly'))[0]) for i in range(1,5)] if a else []
   if vals:
    j,v=max(vals,key=lambda z:(abs(z[1]),-z[0]));assert int(r[label+'_peak_abs_week_offset'])==j;near(r[label+'_peak_week_change_pct'],v)
    i=next((i for i,v in vals if abs(v)>=.5),None)
    assert r[label+'_first_abs_ge_0_5pct_offset']==(str(i) if i else '')
   else:assert not r[label+'_peak_abs_week_offset'] and not r[label+'_peak_week_change_pct']
main=[r for r in profiles if r['broad_role'] in ('open_weight_release','closed_service_candidate')]
joint=[r for r in main if all(r[k+'_h4_change']!='' for k in ('token_raw','h100_sxm_rented_offer','a100_sxm4_rented_offer'))]
assert len(main)==255 and len(joint)==208 and len({r['anchor_week_start'] for r in joint})==94
assert all(int(r['other_registered_org_days_5_links'])>0 for r in joint)
print('PASS: 76 independently reconstructed source series, 12572 windows, 1830 exposure contexts, 6043 summaries, 1752 calendar links, 292 profiles; 208 joint records/94 unique weeks all overlap')
