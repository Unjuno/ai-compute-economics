"""First-parent cross-cadence propagation to frozen CP23 calendar joins.
Stdlib only. External TPI is optional cache-backed aggregate verification,
never raw redistribution or splicing.
"""
from pathlib import Path
import csv,gzip,io,json,hashlib,math,statistics as st,collections,datetime as dt,sys
ROOT=Path(__file__).resolve().parents[2];OUT=Path(__file__).resolve().parent
D=dt.date.fromisoformat;DAY=dt.timedelta(days=1);W=7*DAY
inputs={}
def sha(b):return hashlib.sha256(b).hexdigest()
def read(n):
 b=(ROOT/n).read_bytes();inputs[n]=sha(b)
 if n.endswith('.gz'):b=gzip.decompress(b)
 return list(csv.DictReader(io.StringIO(b.decode('utf-8-sig'))))
def j(n):
 b=(ROOT/n).read_bytes();inputs[n]=sha(b);return json.loads(b)
def write(n,rs):
 assert rs
 s=io.StringIO(newline='');w=csv.DictWriter(s,list(rs[0]),lineterminator='\n');w.writeheader();w.writerows(rs);b=s.getvalue().encode()
 if n.endswith('.gz'):b=gzip.compress(b,mtime=0)
 (OUT/n).write_bytes(b);return {'file':n,'rows':len(rs),'bytes':len(b),'sha256':sha(b)}
def fmt(v):return round(v,10) if isinstance(v,float) else v
def clean(r):return {k:fmt(v) for k,v in r.items()}
F=('provider','mode','input_usd_per_million_tokens','output_usd_per_million_tokens','price_status')
def payload(r):return tuple(r[k] for k in F)
def runs(files,dates,lo,hi):
 p={d:{} for d in dates};pos={d:i for i,d in enumerate(dates)}
 for f in files:
  for r in read(f):
   for d in dates[pos[r[lo]]:pos[r[hi]]+1]:
    assert r['model_key'] not in p[d];p[d][r['model_key']]=payload(r)
 return p
m=j('data/collection_26/acquisition_manifest.json')
meta=json.loads(gzip.decompress((OUT/'other_cadence_snapshot_manifest.json.gz').read_bytes()))
inputs['data/collection_26/other_cadence_snapshot_manifest.json.gz']=sha((OUT/'other_cadence_snapshot_manifest.json.gz').read_bytes())
DTS={f:[r['week_ending_utc'] for r in meta if r['frequency']==f] for f in ('monthly_end','weekly_friday')}
p={}
for f,dates in DTS.items():p['first_parent',f]=runs([f'data/collection_26/{f}_first_parent_runs.csv.gz'],dates,'first_date','last_date')
p['legacy_path','weekly_friday']=runs(['data/collection_23/friday_price_runs.csv.gz'],DTS['weekly_friday'],'first_friday','last_friday')
p['legacy_path','monthly_end']={d:{} for d in DTS['monthly_end']}
for label in ('2024','2025','2026_H1','2026_H2'):
 for r in read(f'data/collection_03/litellm_monthly_prices_{label}.csv.gz'):
  d=next(d for d in DTS['monthly_end'] if d[:7]==r['month'])
  assert r['model_key'] not in p['legacy_path','monthly_end'][d];p['legacy_path','monthly_end'][d][r['model_key']]=payload(r)
assert [sum(map(len,p[h,f].values())) for h,f in [('first_parent','monthly_end'),('first_parent','weekly_friday'),('legacy_path','monthly_end'),('legacy_path','weekly_friday')]]==[42723,76807,42712,77183]
cmp=[]
for f,ds in DTS.items():
 for d in ds:
  a,b=p['legacy_path',f][d],p['first_parent',f][d]
  cmp.append({'frequency':f,'date':d,'same_normalized_content':a==b,'legacy_rows':len(a),'first_parent_rows':len(b),'legacy_only_keys':len(a.keys()-b.keys()),'first_parent_only_keys':len(b.keys()-a.keys()),'common_different_keys':sum(a[k]!=b[k] for k in a.keys()&b.keys())})
def vals(raw,mix):return {(k,v[0],v[1]):math.log(mix*float(v[2])+(1-mix)*float(v[3])) for k,v in raw.items() if v[-1]=='positive_listed' and float(v[2])>0 and float(v[3])>0}
def avg(v,ks):return st.fmean(v[k] for k in sorted(ks))
def pb(v,ks):
 b=collections.defaultdict(list)
 for k in sorted(ks):b[k[1]].append(v[k])
 return st.fmean(st.fmean(b[k]) for k in sorted(b))
def index(raw,f,h,mix):
 ds=list(raw);out=[];v0=vals(raw[ds[0]],mix);basep=pb(v0,set(v0));basek=avg(v0,set(v0));u=v0;mp=mk=100.
 for i,d in enumerate(ds):
  v=vals(raw[d],mix);J,K=set(u),set(v);C=J&K
  r={'frequency':f,'history':h,'input_share':mix,'catalog_date':d,'catalog_keys':len(raw[d]),'positive_keys':len(K),'matched_keys':0,'matched_provider_labels':0,'matched_key_log_pp':'','matched_provider_log_pp':'','dynamic_key_log_pp':'','dynamic_provider_log_pp':'','entry_within_provider_log_pp':'','exit_within_provider_log_pp':'','provider_composition_log_pp':'','matched_key_index':mk,'matched_provider_index':mp,'dynamic_key_index':100*math.exp(avg(v,K)-basek),'dynamic_provider_index':100*math.exp(pb(v,K)-basep)}
  if i:
   labels={k[1] for k in C};assert len(C)>=20 and len(labels)>=3
   x={k:v[k]-u[k] for k in C};a,b=avg(x,C),pb(x,C);mk*=math.exp(a);mp*=math.exp(b)
   Kp={k for k in K if k[1] in labels};Jp={k for k in J if k[1] in labels}
   ent=pb(v,Kp)-pb(v,C);ex=pb(u,C)-pb(u,Jp);co=pb(v,K)-pb(v,Kp)+pb(u,Jp)-pb(u,J)
   dy=pb(v,K)-pb(u,J);assert abs(dy-b-ent-ex-co)<1e-10
   r.update(matched_keys=len(C),matched_provider_labels=len(labels),matched_key_log_pp=100*a,matched_provider_log_pp=100*b,dynamic_key_log_pp=100*(avg(v,K)-avg(u,J)),dynamic_provider_log_pp=100*dy,entry_within_provider_log_pp=100*ent,exit_within_provider_log_pp=100*ex,provider_composition_log_pp=100*co,matched_key_index=mk,matched_provider_index=mp)
  out.append(clean(r));u=v
 return out
rows=[]
for (h,f),raw in p.items():
 for mix in ((0.,.5,.7,.75,1.) if f=='monthly_end' else (.7,.75)):rows+=index(raw,f,h,mix)
assert len(rows)==416
lookup={(x['history'],x['frequency'],x['input_share'],x['catalog_date']):x for x in rows}
for r in read('data/collection_23/catalog_decomposition.csv.gz'):
 if r['frequency']=='weekly_sunday':continue
 v=lookup['legacy_path',r['frequency'],float(r['input_share']),r['catalog_date']]
 for a,b in [('matched_key_index','matched_key_index'),('matched_provider_index','matched_provider_index'),('dynamic_key_index','all_key_index'),('dynamic_provider_index','all_provider_index')]:assert math.isclose(float(r[b]),v[a],abs_tol=1e-7)
 assert int(r['matched_keys'])==v['matched_keys']
# CP25 weekly results on the same cutoff, using exactly the baseline 75% blend.
weekly={}
for x in read('data/collection_25/history_price_indices.csv.gz'):
 if float(x['input_share'])==.75:
  weekly[x['history'],x['week_ending']]=x
assert len(weekly)==262
def get(h,f,d):
 if f=='weekly':return weekly[h,str(d)]
 return lookup[h,'monthly_end',.75,str(d)]
def end(d,f):return d+6*DAY if f=='weekly' else shift(d,1,f)-DAY
def shift(d,k,f):
 if f=='weekly':return d+k*W
 y,m=divmod(d.year*12+d.month-1+k,12);return dt.date(y,m+1,1)
base=read('data/collection_23/outside_event_period_windows.csv.gz');assert len(base)==1391
events=read('data/collection_21/harmonized_event_register.csv.gz');assert len(events)==289
def cal(role,offset,f):
 out=collections.defaultdict(list)
 for x in events:
  if x[role]=='out_of_scope':continue
  d=D(x['event_date'])+offset*DAY
  b=d-d.weekday()*DAY if f=='weekly' else d.replace(day=1)
  out[b].append(x)
 return out
def classify(es,role):
 c=collections.Counter(x[role] for x in es);o=c['open_weight_release'];cl=c['closed_service_candidate'];os=c['open_family_service'];u=c['other_market']
 g='mixed_open_closed' if o and cl else 'open_only_weight_class' if o else 'closed_only_weight_class' if cl else 'other_registered' if es else 'none_registered'
 strict='mixed_open_closed' if o and cl else 'open_only_strict' if o and not u else 'closed_only_strict' if cl and not(os or u) else 'other_or_ambiguous' if es else 'none_registered'
 return g,strict,o,cl,os,u
def calc(r):
 f=r['frequency'];a=D(r['baseline_period_start']);b=D(r['target_period_start']);n=int(r['returns_spanned'])
 path=[end(shift(a,i,f),f) for i in range(n+1)]
 assert path[0]==D(r['token_baseline_catalog_date']) and path[-1]==D(r['token_target_catalog_date'])
 out={}
 for h in ('legacy_path','first_parent'):
  v=[get(h,f,d) for d in path]
  def sumcol(k):return sum(float(x[k]) for x in v[1:])
  matched=sumcol('matched_provider_log_pp');dy=sumcol('dynamic_provider_log_pp')
  ent=sumcol('entry_within_provider_log_pp');ex=sumcol('exit_within_provider_log_pp');comp=sumcol('provider_composition_log_pp')
  assert abs(dy-matched-ent-ex-comp)<2e-7
  out[h]={'matched_pct':100*math.expm1(matched/100),'dynamic_pct':100*math.expm1(dy/100),'matched_log_pp':matched,'dynamic_log_pp':dy,'entry_log_pp':ent,'exit_log_pp':ex,'provider_composition_log_pp':comp,'combined_neutralized_pct':100*math.expm1(sumcol('neutralized_combined_log_pp')/100) if h=='first_parent' and f=='weekly' else ''}
  for col,k in [('matched_pct','matched_provider_index'),('dynamic_pct','dynamic_provider_index')]:assert abs(out[h][col]-100*(float(v[-1][k])/float(v[0][k])-1))<1e-7
 for k,q in [('matched_pct','token_matched_change_pct'),('dynamic_pct','token_all_provider_change_pct')]:assert abs(out['legacy_path'][k]-float(r[q]))<1e-7
 return out
windows=[];groups=collections.defaultdict(list)
specs=[('broad_75','broad_role',0),('core_75','core_role',0),('broad_minus1','broad_role',-1),('broad_plus1','broad_role',1)]
cc={(s,f):cal(role,off,f) for s,role,off in specs for f in ('weekly','monthly')}
for r in base:
 f=r['frequency'];d=D(r['event_period_start']);h=int(r['horizon_periods_after_event_period']);z=calc(r)
 for s,role,off in specs:
  calendar=cc[s,f];es=calendar[d];group,strict,o,cl,os,u=classify(es,role);later=sum(len(calendar[shift(d,i,f)]) for i in range(1,h+1))
  a=clean({'specification':s,'frequency':f,'gpu_source':r['gpu_source'],'gpu_regime':r['gpu_regime'],'event_period_start':r['event_period_start'],'horizon_periods_after_event_period':h,'baseline_period_start':r['baseline_period_start'],'target_period_start':r['target_period_start'],'group':group,'strict_start_group':strict,'open_records':o,'closed_records':cl,'open_family_api_records':os,'other_market_records':u,'later_registered_records':later,'gpu_change_pct':float(r['gpu_change_pct']),**{f'{hist}_{k}':v for hist,vals0 in z.items() for k,v in vals0.items() if k!='combined_neutralized_pct' or hist=='first_parent'}})
  if s=='broad_75':
   assert group==r['group'] and later==int(r['later_registered_records'])
   windows.append(a)
  groups[s,f,r['gpu_source'],r['gpu_regime'],h,group].append(a)
summary=[]
def med(a,k):
 v=[x[k] for x in a if x[k]!=''];return fmt(st.median(v)) if v else ''
for k,a in sorted(groups.items()):
 summary.append({'specification':k[0],'frequency':k[1],'gpu_source':k[2],'gpu_regime':k[3],'horizon_periods_after_event_period':k[4],'group':k[5],'n':len(a),'n_later_registered':sum(x['later_registered_records']>0 for x in a),'median_gpu_pct':med(a,'gpu_change_pct'),'median_legacy_matched_pct':med(a,'legacy_path_matched_pct'),'median_first_parent_matched_pct':med(a,'first_parent_matched_pct'),'median_legacy_dynamic_pct':med(a,'legacy_path_dynamic_pct'),'median_first_parent_dynamic_pct':med(a,'first_parent_dynamic_pct'),'median_first_parent_combined_neutralized_pct':med(a,'first_parent_combined_neutralized_pct')})
assert len(windows)==1391 and sum(len(a) for a in groups.values())==5564
# Preserve all source/regime period observations with both history columns.
source_panel=[]
for r in read('data/collection_23/source_period_panel.csv.gz'):
 f=r['frequency'];d=D(r['token_catalog_date'])
 a,b=get('legacy_path',f,d),get('first_parent',f,d)
 assert math.isclose(float(a['matched_provider_index']),float(r['token_matched_provider_index']),abs_tol=1e-7)
 assert math.isclose(float(a['dynamic_provider_index']),float(r['token_all_provider_index']),abs_tol=1e-7)
 source_panel.append({**r,'token_first_parent_matched_provider_index':b['matched_provider_index'],'token_first_parent_dynamic_provider_index':b['dynamic_provider_index'],'token_first_parent_matched_keys':b['matched_keys'],'token_first_parent_combined_neutralized_index':b.get('neutralized_combined_index','') if f=='weekly' else '', 'history_note':'original GPU timing and event bins retained; first-parent catalogue date label, not effective tariff time'})
assert len(source_panel)==595
# Preserve original GPU/quality data and change only separately labelled token indices.
quality=[]
for r in read('data/collection_23/monthly_quality_gpu_panel.csv.gz'):
 d=r['token_catalog_date'];first=DTS['monthly_end'][7] # January 2025
 assert first=='2025-01-31'
 v=lookup['first_parent','monthly_end',.75,d];v0=lookup['first_parent','monthly_end',.75,first]
 quality.append(clean({**r,'litellm_first_parent_matched_rebased_75':100*v['matched_provider_index']/v0['matched_provider_index'],'litellm_first_parent_dynamic_rebased_75':100*v['dynamic_provider_index']/v0['dynamic_provider_index'],'history_note':'CP25 pinned main ancestry; quality estimate unchanged; separate calendar-month populations'}))
assert len(quality)==165
# Compare official price-change before/after pairs against new Sunday data.
ds25=sorted({x['week_ending'] for x in read('data/collection_25/history_price_indices.csv.gz')})
weekly_raw=runs([f'data/collection_25/first_parent_price_runs_{y}.csv.gz' for y in (2024,2025,2026)],ds25,'first_week_ending','last_week_ending')
verified=read('data/collection_23/verified_tariff_catalog_matches.csv')
official={x['tariff_event_id']:x for x in read('data/collection_23/official_tariff_event_register.csv')}
tariff=[]
for r in verified:
 e=official[r['tariff_event_id']];a=weekly_raw[r['catalog_interval_start_exclusive']].get(r['model_key']);b=weekly_raw[r['catalog_interval_end_inclusive']].get(r['model_key'])
 ok=bool(a and b and a[:2]==b[:2] and a[0]==e['provider'] and all(math.isclose(float(v[i]),float(e[side+'_'+q+'_usd_mtok']),rel_tol=1e-10,abs_tol=1e-10) for side,v in [('prior',a),('current',b)] for i,q in [(2,'input'),(3,'output')]))
 tariff.append({**r,'first_parent_both_tariff_pairs_equal':ok,'note':'same original weekly interval; no billing or causality verification'})
assert len(tariff)==3
# Optional external TPI cache: publish only aggregate diagnostic differences.
# Separate output so deterministic offline main build has no raw-cache dependency.
outputs=[write('other_cadence_comparison.csv',cmp),write('other_cadence_indices.csv.gz',rows),write('updated_event_windows.csv.gz',windows),write('updated_event_summary.csv.gz',summary),write('updated_source_period_panel.csv.gz',source_panel),write('updated_monthly_quality_gpu.csv.gz',quality),write('official_tariff_transfer.csv',tariff)]
mout={'scope':'first-parent propagation; no source splicing or causal identification','cadence_comparison':{f:{'dates':len(a),'different_dates':sum(not x['same_normalized_content'] for x in a),'legacy_only_keys':sum(x['legacy_only_keys'] for x in a),'first_parent_only_keys':sum(x['first_parent_only_keys'] for x in a),'common_different_keys':sum(x['common_different_keys'] for x in a)} for f in DTS for a in [[x for x in cmp if x['frequency']==f]]},'index_rows':len(rows),'baseline_windows':len(windows),'scenario_windows':5564,'source_period_rows':len(source_panel),'monthly_quality_rows':len(quality),'official_tariff_matches_retained':sum(x['first_parent_both_tariff_pairs_equal'] for x in tariff),'input_hashes':inputs,'outputs':outputs,'limits':'CP25 first-parent weekly plus same graph month-end/Friday; committer dates not observed historical ref/push or effective tariff time. Same CP23 GPU source regimes and event IDs. Combined fix-neutralization only weekly; no monthly correction imputation. Quality estimates unchanged, not same population; actual tariff identity and causal effect unknown. Summaries omit empty groups (no zero imputation).'}
(OUT/'integration_manifest.json').write_text(json.dumps(mout,indent=2)+'\n')
print(json.dumps({k:v for k,v in mout.items() if k not in ('input_hashes','outputs')},indent=2))
for f in DTS:
 d=DTS[f][-1]
 for h in ('legacy_path','first_parent'):
  r=lookup[h,f,.75 if f=='monthly_end' else .7,d]
  print(f,h,'matched provider',r['matched_provider_index'],'dynamic provider',r['dynamic_provider_index'])
for r in summary:
 if r['specification']=='broad_75' and r['gpu_source']=='gpu_economy_h100_reconstructed' and r['horizon_periods_after_event_period']==4 and r['group'] in ('open_only_weight_class','closed_only_weight_class','mixed_open_closed'):print(r)
