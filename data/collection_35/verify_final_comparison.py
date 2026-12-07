"""Independent final common-support checks using frozen CP34 records."""
from pathlib import Path
import csv,gzip,json,hashlib,collections,statistics as st,math
OUT=Path(__file__).resolve().parent;ROOT=OUT.parents[1]
def read(p):
 return list(csv.DictReader(gzip.open(p,'rt') if p.suffix=='.gz' else p.open()))
m=json.loads((OUT/'manifest.json').read_text())
for p,h in m['input_hashes'].items():assert hashlib.sha256((ROOT/p).read_bytes()).hexdigest()==h
for x in m['outputs']:
 p=OUT/x['file'];assert hashlib.sha256(p.read_bytes()).hexdigest()==x['sha256'] and p.stat().st_size==x['bytes'] and len(read(p))==x['rows']
labels=['token_raw','token_sensitivity','token_dynamic','h100_sxm_rented_offer','h100_sxm_stock','h100_sxm_share','a100_sxm4_rented_offer','a100_sxm4_stock','a100_sxm4_share']
W=collections.defaultdict(dict)
for p in sorted((ROOT/'data/collection_34').glob('calendar_windows_*.csv.gz')):
 for r in read(p):
  if r['frequency']!='weekly':continue
  s=r['series_id'];l={'token_raw':'token_raw','token_scope_fix_timing':'token_sensitivity','token_dynamic_provider':'token_dynamic'}.get(s)
  if not l and s.startswith('farm_'):l=s.split('__')[0].removeprefix('farm_')
  if l not in labels:continue
  k=r['anchor_period_start'],int(r['horizon_periods_after_anchor']);assert l not in W[k];W[k][l]=r
expected={k:v for k,v in W.items() if set(v)==set(labels)}
R=read(OUT/'joint_weekly_windows.csv.gz')
assert len(R)==len(expected)==475
assert {(r['anchor_week_start'],int(r['horizon_weeks_after_anchor'])) for r in R}==set(expected)
ctx={(r['anchor_period_start'],int(r['horizon_periods_after_anchor']),int(r['date_shift_days'])):r for r in read(ROOT/'data/collection_34/calendar_context.csv.gz') if r['frequency']=='weekly'}
G=collections.defaultdict(list)
for r in R:
 d,h=r['anchor_week_start'],int(r['horizon_weeks_after_anchor']);v=expected[d,h]
 for l,z in v.items():
  for a,b in [('post','post_change'),('pre','pre_equal_length_change'),('net_additive','post_minus_pre_additive')]:assert r[l+'_'+a]==z[b]
 assert (r['complete_pre_post_all_series']=='True')==all(x['pre_additive_change']!='' for x in v.values())
 for k in ('anchor_records','anchor_org_days','post_org_days','later_records','later_org_days','broad_group','core_group'):assert r[k]==ctx[d,h,0][k]
 for off in (-1,0,1):
  c=ctx[d,h,off]
  for role in ('broad','core'):G[h,off,role,c[role+'_group']].append((r,c))
S=read(OUT/'joint_cohort_summary.csv');assert len(S)==len(G)==120
def near(x,y):
 assert math.isclose(float(x),float(y),abs_tol=1e-8,rel_tol=1e-9),(x,y)
for s in S:
 key=int(s['horizon_weeks_after_anchor']),int(s['date_shift_days']),s['event_definition'],s['group'];g=G[key]
 assert int(s['unique_anchor_weeks'])==len(g)
 assert int(s['complete_pre_post_all_series'])==sum(r['complete_pre_post_all_series']=='True' for r,c in g)
 for col,k,fn in [('later_registered_windows','later_records',lambda x:x>0),('isolated_org_day_windows','post_org_days',lambda x:x==1),('zero_registered_whole_window','post_org_days',lambda x:x==0)]:
  assert int(s[col])==sum(fn(int(c[k])) for r,c in g)
 for l in labels:
  near(s[l+'_median_post'],st.median(float(r[l+'_post']) for r,c in g))
  v=[float(r[l+'_net_additive']) for r,c in g if r['complete_pre_post_all_series']=='True']
  if v:near(s[l+'_median_net_additive_complete_pre_post'],st.median(v))
  else:assert s[l+'_median_net_additive_complete_pre_post']==''
P=[r for r in S if r['horizon_weeks_after_anchor']=='4' and r['date_shift_days']=='0' and r['event_definition']=='broad']
assert sum(int(r['unique_anchor_weeks']) for r in P)==112
assert sum(int(r['unique_anchor_weeks']) for r in P if r['group'] in ('open_only','closed_only','mixed'))==94
assert all(int(r['zero_registered_whole_window'])==0 and r['later_registered_windows']==r['unique_anchor_weeks'] for r in P)
print('PASS: 475 common-support calendar windows and 120 summaries; 112 five-link windows, all later events; 94 main-role anchors.')
