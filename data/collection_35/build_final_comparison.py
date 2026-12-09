"""Final common-support descriptive comparison. No pool across source regimes,
no individual event causal effect and no additional source acquisition."""
from pathlib import Path
import csv,gzip,io,json,hashlib,collections,statistics as st
ROOT=Path(__file__).resolve().parents[2];OUT=Path(__file__).resolve().parent
sha=lambda b:hashlib.sha256(b).hexdigest();inputs={}
def read(n):
 b=(ROOT/n).read_bytes();inputs[n]=sha(b)
 if n.endswith('.gz'):b=gzip.decompress(b)
 return list(csv.DictReader(io.StringIO(b.decode())))
def write(n,r):
 s=io.StringIO(newline='');w=csv.DictWriter(s,list(r[0]),lineterminator='\n');w.writeheader();w.writerows(r);b=s.getvalue().encode()
 if n.endswith('.gz'):b=gzip.compress(b,mtime=0)
 (OUT/n).write_bytes(b);return {'file':n,'rows':len(r),'bytes':len(b),'sha256':sha(b)}
def clean(r):return {k:round(v,10) if isinstance(v,float) else v for k,v in r.items()}
C=read('data/collection_34/series_catalog.csv')
A=collections.defaultdict(dict)
for p in sorted((ROOT/'data/collection_34').glob('calendar_windows_*.csv.gz')):
 for r in read(p.relative_to(ROOT).as_posix()):
  if r['frequency']=='weekly':A[r['anchor_period_start'],int(r['horizon_periods_after_anchor'])][r['series_id']]=r
names={'token_raw':['token_raw'],'token_sensitivity':['token_scope_fix_timing'],'token_dynamic':['token_dynamic_provider']}
for g in ('h100_sxm','a100_sxm4'):
 for k in ('rented_offer','stock','share'):
  names[g+'_'+k]=[r['series_id'] for r in C if r['series_id'].startswith('farm_'+g+'_'+k+'__weekly__')]
ctx={(r['anchor_period_start'],int(r['horizon_periods_after_anchor']),int(r['date_shift_days'])):r for r in read('data/collection_34/calendar_context.csv.gz') if r['frequency']=='weekly'}
joint=[]
for (d,h),a in sorted(A.items()):
 found={}
 for label,ss in names.items():
  v=[a[s] for s in ss if s in a];assert len(v)<=1
  if v:found[label]=v[0]
 if len(found)!=len(names):continue
 r={'anchor_week_start':d,'horizon_weeks_after_anchor':h,'links':h+1,'complete_pre_post_all_series':all(x['pre_additive_change']!='' for x in found.values()),'h100_source_regime':found['h100_sxm_rented_offer']['series_id'].split('__')[-1],'a100_source_regime':found['a100_sxm4_rented_offer']['series_id'].split('__')[-1]}
 for label,x in found.items():
  r[label+'_post']=x['post_change'];r[label+'_pre']=x['pre_equal_length_change'];r[label+'_net_additive']=x['post_minus_pre_additive']
 for k in ('anchor_records','anchor_org_days','post_org_days','later_records','later_org_days','broad_group','core_group'):r[k]=ctx[d,h,0][k]
 joint.append(r)
g=collections.defaultdict(list)
for r in joint:
 d=r['anchor_week_start'];h=r['horizon_weeks_after_anchor']
 for off in (-1,0,1):
  c=ctx[d,h,off]
  for role in ('broad','core'):
   g[h,off,role,c[role+'_group']].append((r,c))
summary=[]
for (h,off,role,k),rs in sorted(g.items()):
 r={'horizon_weeks_after_anchor':h,'date_shift_days':off,'event_definition':role,'group':k,'unique_anchor_weeks':len(rs),'complete_pre_post_all_series':sum(x['complete_pre_post_all_series'] for x,c in rs),'later_registered_windows':sum(int(c['later_records'])>0 for x,c in rs),'isolated_org_day_windows':sum(int(c['post_org_days'])==1 for x,c in rs),'zero_registered_whole_window':sum(int(c['post_org_days'])==0 for x,c in rs)}
 for label in names:
  r[label+'_median_post']=st.median(float(x[label+'_post']) for x,c in rs)
  p=[float(x[label+'_net_additive']) for x,c in rs if x['complete_pre_post_all_series']]
  r[label+'_median_net_additive_complete_pre_post']=st.median(p) if p else ''
 summary.append(clean(r))
outputs=[write('joint_weekly_windows.csv.gz',joint),write('joint_cohort_summary.csv',summary)]
# Final readiness is based on the frozen CP33 and CP34 support, not an
# estimate of scientific completeness. Preserve missing/weak-evidence gates.
primary=[r for r in summary if r['horizon_weeks_after_anchor']==4 and r['date_shift_days']==0 and r['event_definition']=='broad']
m={'scope':'final exploratory v1.0 common support: three token series, both H100/A100 rental-offer proxies and observed stock/share; no causal attribution','joint_windows':len(joint),'cohort_summary_rows':len(summary),'primary_five_link_summary':primary,'input_hashes':inputs,'outputs':outputs,'limits':'Weekly anchor and date-shift are calendar labels, not synchronized effective price dates. All source regimes remain distinct inside each window. Stock/share are marketplace proxies. Same anchor across all outcomes, not independent outcomes. Pre/post contrasts are not DiD. No-event anchors can have later registered events. No causal ranking, coefficient inference, or interpolation.'}
(OUT/'manifest.json').write_text(json.dumps(m,indent=2)+'\n')
print('joint windows',len(joint),'summary',len(summary))
for r in primary:print({k:v for k,v in r.items() if k in ('group','unique_anchor_weeks','complete_pre_post_all_series','later_registered_windows','isolated_org_day_windows','zero_registered_whole_window','token_raw_median_post','token_sensitivity_median_post','h100_sxm_rented_offer_median_post','a100_sxm4_rented_offer_median_post','h100_sxm_stock_median_post','h100_sxm_share_median_post')})
