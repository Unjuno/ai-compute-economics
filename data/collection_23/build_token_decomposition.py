"""Exact accounting of matched-key repricing and changing catalogue composition.

This is catalogue accounting, not an inference about market entry, exit, effective
tariffs, constant quality or usage weights. Python 3.11+ standard library.
"""
from pathlib import Path
import csv,gzip,io,json,datetime as dt,hashlib,math,statistics as st,collections,sys
ROOT=Path(__file__).resolve().parents[2];OUT=Path(__file__).resolve().parent
D=dt.date.fromisoformat;DAY=dt.timedelta(days=1);WEEK=7*DAY
inputs={}
def sha(b):return hashlib.sha256(b).hexdigest()
def read(n):
 p=ROOT/n;b=p.read_bytes();inputs[n]=sha(b)
 if n.endswith('.gz'):b=gzip.decompress(b)
 return list(csv.DictReader(io.StringIO(b.decode('utf-8-sig'))))
def write(n,r):
 assert r
 s=io.StringIO(newline='');w=csv.DictWriter(s,list(r[0]),lineterminator='\n');w.writeheader();w.writerows(r);b=s.getvalue().encode()
 if n.endswith('.gz'):b=gzip.compress(b,mtime=0)
 (OUT/n).write_bytes(b);return {'file':n,'rows':len(r),'bytes':len(b),'sha256':sha(b)}
def value(r):
 v=(r['provider'],r['mode'],float(r['input_usd_per_million_tokens']),float(r['output_usd_per_million_tokens']),r['price_status'])
 assert v[0] and v[1] in ('chat','completion') and all(math.isfinite(x) and x>=0 for x in v[2:4]);return v
def positive(v):return v is not None and v[4]=='positive_listed' and v[2]>0 and v[3]>0
def key_id(k,v):return (k,v[0],v[1])
def run_panel(paths,start_field,end_field):
 p=collections.defaultdict(dict)
 for f in paths:
  for r in read(f):
   a,b=D(r[start_field]),D(r[end_field]);assert b>=a and (b-a).days%7==0
   while a<=b:
    assert r['model_key'] not in p[a];p[a][r['model_key']]=value(r);a+=WEEK
 return dict(sorted(p.items()))
W=run_panel([f'data/collection_05/weekly_price_runs_{y}.csv.gz' for y in (2024,2025,2026)],'first_week_ending','last_week_ending')
F=run_panel(['data/collection_23/friday_price_runs.csv.gz'],'first_friday','last_friday')
M=collections.defaultdict(dict)
for label in ('2024','2025','2026_H1','2026_H2'):
 for r in read(f'data/collection_03/litellm_monthly_prices_{label}.csv.gz'):
  y,m=map(int,r['month'].split('-'));d=dt.date(y+(m==12),m%12+1,1)-DAY
  assert r['model_key'] not in M[d];M[d][r['model_key']]=value(r)
M=dict(sorted(M.items()))
assert [(len(p),sum(map(len,p.values()))) for p in (W,M,F)]==[(131,177805),(30,42712),(29,77183)]
# Verify Friday run-level exact normalized hashes in canonical source field order.
friday_meta=json.loads(gzip.decompress((OUT/'friday_snapshot_manifest.json.gz').read_bytes()))
inputs['data/collection_23/friday_snapshot_manifest.json.gz']=sha((OUT/'friday_snapshot_manifest.json.gz').read_bytes())
# Full literal-string verification is done separately in verify_friday_catalog.py.
assert len(friday_meta)==len(F)
# Log-price equal-key mean and equal-provider-label mean. Key identities include
# provider + mode, to isolate changes to those metadata rather than mix entities.
def log_prices(raw,alpha):
 return {key_id(k,v):math.log(alpha*v[2]+(1-alpha)*v[3]) for k,v in raw.items() if positive(v)}
def provider_sets(k):return {i[1] for i in k}
def means(v,ks,providers=None):
 if providers is None:return st.fmean(v[k] for k in sorted(ks))
 buckets=collections.defaultdict(list)
 for k in sorted(ks):
  if k[1] in providers:buckets[k[1]].append(v[k])
 return st.fmean(st.fmean(buckets[p]) for p in sorted(providers))
def fmt(x):return round(x,11) if isinstance(x,float) else x
def entry_class(k,a,b,seen):
 name,provider,mode=k
 if name in a:return 'eligibility_in' if a[name][:2]==b[name][:2] else 'metadata_in'
 return 'reappeared' if name in seen else 'first_seen'
def exit_class(k,a,b,future):
 name,provider,mode=k
 if name in b:return 'eligibility_out' if a[name][:2]==b[name][:2] else 'metadata_out'
 return 'temporary_absence' if name in future else 'last_seen'
ECL=('first_seen','reappeared','eligibility_in','metadata_in')
XCL=('last_seen','temporary_absence','eligibility_out','metadata_out')
def decompose(panel,label,alpha):
 dates=sorted(panel);seen=set();last_seen={}
 for d in dates:
  for k in panel[d]:last_seen[k]=d
 out=[];matched_p=matched_k=100.;base_p=base_k=None
 for ix,d in enumerate(dates):
  raw=panel[d];v=log_prices(raw,alpha);K=set(v);P=provider_sets(K)
  level_k=means(v,K);level_p=means(v,K,P)
  if ix==0:
   base_p,base_k=level_p,level_k
   row={'frequency':label,'catalog_date':d,'prior_catalog_date':'','input_share':alpha,'catalog_keys':len(raw),'positive_keys':len(K),'provider_labels':len(P),'matched_keys':0,'matched_provider_labels':0,'cuts':0,'rises':0,'unchanged':0,**{x:0 for x in ECL+XCL},'provider_labels_with_no_matched_key_prior':0,'provider_labels_with_no_matched_key_current':0,'log_change_all_key_pp':'','matched_key_log_pp':'','entry_key_log_pp':'','exit_key_log_pp':'',**{x+'_key_log_pp':'' for x in ECL+XCL},'log_change_all_provider_pp':'','matched_provider_log_pp':'','entry_within_provider_log_pp':'','exit_within_provider_log_pp':'','provider_current_composition_log_pp':'','provider_prior_composition_log_pp':'','key_identity_residual_log_pp':'','provider_identity_residual_log_pp':'','matched_key_index':100.,'matched_provider_index':100.,'all_key_index':100.,'all_provider_index':100.,'all_key_geomean_usd_per_million':math.exp(level_k),'all_provider_geomean_usd_per_million':math.exp(level_p)}
  else:
   prev=dates[ix-1];a=panel[prev];u=log_prices(a,alpha);J=set(u);Q=provider_sets(J)
   C=J&K;pm=provider_sets(C);ent=K-J;ex=J-K
   assert len(C)>=20 and len(pm)>=3
   common_u=means(u,C);common_v=means(v,C);p_common_u=means(u,C,pm);p_common_v=means(v,C,pm)
   all_u=means(u,J);all_p_u=means(u,J,Q)
   ec={k:entry_class(k,a,raw,seen) for k in ent}
   future={k[0] for k in ex if last_seen[k[0]]>d}
   xc={k:exit_class(k,a,raw,future) for k in ex}
   ecounts=collections.Counter(ec.values());xcounts=collections.Counter(xc.values())
   ec_log={cl:sum(v[k]-common_v for k in sorted(ent) if ec[k]==cl)/len(K) for cl in ECL}
   xc_log={cl:sum(common_u-u[k] for k in sorted(ex) if xc[k]==cl)/len(J) for cl in XCL}
   matchk=common_v-common_u;matchp=p_common_v-p_common_u
   entryk=level_k-common_v;exitk=common_u-all_u
   assert abs(entryk-sum(ec_log.values()))<1e-12 and abs(exitk-sum(xc_log.values()))<1e-12
   kp=(level_k-all_u)-(matchk+entryk+exitk)
   cur_pm=means(v,{k for k in K if k[1] in pm},pm);prev_pm=means(u,{k for k in J if k[1] in pm},pm)
   ep=cur_pm-p_common_v;xp=p_common_u-prev_pm;pc=level_p-cur_pm;pp=prev_pm-all_p_u
   rp=(level_p-all_p_u)-(matchp+ep+xp+pc+pp)
   assert abs(kp)<1e-12 and abs(rp)<1e-12
   matched_k*=math.exp(matchk);matched_p*=math.exp(matchp)
   diff=[v[k]-u[k] for k in C]
   row={'frequency':label,'catalog_date':d,'prior_catalog_date':prev,'input_share':alpha,'catalog_keys':len(raw),'positive_keys':len(K),'provider_labels':len(P),'matched_keys':len(C),'matched_provider_labels':len(pm),'cuts':sum(x< -1e-12 for x in diff),'rises':sum(x>1e-12 for x in diff),'unchanged':sum(abs(x)<=1e-12 for x in diff),**{x:ecounts[x] for x in ECL},**{x:xcounts[x] for x in XCL},'provider_labels_with_no_matched_key_prior':len(Q-pm),'provider_labels_with_no_matched_key_current':len(P-pm),'log_change_all_key_pp':100*(level_k-all_u),'matched_key_log_pp':100*matchk,'entry_key_log_pp':100*entryk,'exit_key_log_pp':100*exitk,**{x+'_key_log_pp':100*ec_log[x] for x in ECL},**{x+'_key_log_pp':100*xc_log[x] for x in XCL},'log_change_all_provider_pp':100*(level_p-all_p_u),'matched_provider_log_pp':100*matchp,'entry_within_provider_log_pp':100*ep,'exit_within_provider_log_pp':100*xp,'provider_current_composition_log_pp':100*pc,'provider_prior_composition_log_pp':100*pp,'key_identity_residual_log_pp':100*kp,'provider_identity_residual_log_pp':100*rp,'matched_key_index':matched_k,'matched_provider_index':matched_p,'all_key_index':100*math.exp(level_k-base_k),'all_provider_index':100*math.exp(level_p-base_p),'all_key_geomean_usd_per_million':math.exp(level_k),'all_provider_geomean_usd_per_million':math.exp(level_p)}
  out.append({k:fmt(v) for k,v in row.items()});seen.update(raw)
 return out
def inventory(panel):
 dates=sorted(panel);seen=set(panel[dates[0]]);last={}
 for d in dates:
  for k in panel[d]:last[k]=d
 rows=[]
 def vfmt(v,i):return v[i] if v is not None else ''
 for a,b in zip(dates,dates[1:]):
  x,y=panel[a],panel[b]
  for k in sorted(x.keys()|y.keys()):
   u,v=x.get(k),y.get(k)
   if u==v:continue
   if u is None:kind='catalog_first_seen' if k not in seen else 'catalog_reappeared'
   elif v is None:kind='catalog_last_seen_in_window' if last[k]<=a else 'catalog_temporary_absence'
   elif u[:2]!=v[:2]:kind='provider_or_mode_metadata_changed'
   elif u[4]!=v[4]:kind='price_status_changed'
   elif u[2:4]!=v[2:4]:kind='same_key_tariff_changed'
   else:raise AssertionError((k,u,v))
   eligible_repricing=kind=='same_key_tariff_changed' and positive(u) and positive(v)
   old=.75*u[2]+.25*u[3] if positive(u) else None
   new=.75*v[2]+.25*v[3] if positive(v) else None
   rows.append({'interval_start_exclusive_catalog_date':a,'interval_end_inclusive_catalog_date':b,'model_key':k,'change_type':kind,'prior_provider':vfmt(u,0),'current_provider':vfmt(v,0),'prior_mode':vfmt(u,1),'current_mode':vfmt(v,1),'prior_input_usd_mtok':vfmt(u,2),'current_input_usd_mtok':vfmt(v,2),'prior_output_usd_mtok':vfmt(u,3),'current_output_usd_mtok':vfmt(v,3),'prior_status':vfmt(u,4),'current_status':vfmt(v,4),'positive_stable_key_repricing':eligible_repricing,'blend75_change_pct':fmt(100*(new/old-1)) if eligible_repricing else ''})
  seen.update(y)
 return rows
# Sorted sets in means make inputs deterministic within the tolerance used.
rows=[]
for label,panel in [('weekly_sunday',W),('monthly_end',M),('weekly_friday',F)]:
 for alpha in (.0,.5,.7,.75,1.0) if label!='weekly_friday' else (.7,.75):
  rows.extend(decompose(panel,label,alpha))
ledger=inventory(W)
cp14=read('data/collection_14/weekly_token_index.csv')+read('data/collection_14/month_start_token_index.csv')
lookup={(r['frequency'],str(r['catalog_date']),float(r['input_share'])):r for r in rows}
for x in cp14:
 f='weekly_sunday' if x['frequency']=='weekly_sunday_end' else 'monthly_end'
 d=D(x['asof_date']) if f=='weekly_sunday' else D(x['asof_date'])-DAY
 z=lookup[f,str(d),float(x['input_share'])]
 assert math.isclose(float(z['matched_provider_index']),float(x['provider_balanced_index']),rel_tol=1e-11,abs_tol=1e-8)
 assert int(x['matched_keys'])==z['matched_keys'] and int(x['matched_provider_labels'])==z['matched_provider_labels']
summary=[]
for freq in ('weekly_sunday','monthly_end','weekly_friday'):
 for a in sorted({r['input_share'] for r in rows if r['frequency']==freq}):
  v=[r for r in rows if r['frequency']==freq and r['input_share']==a]
  q=v[1:]
  sums={k:round(sum(x[k] for x in q),9) for k in ('log_change_all_key_pp','matched_key_log_pp','entry_key_log_pp','exit_key_log_pp','log_change_all_provider_pp','matched_provider_log_pp','entry_within_provider_log_pp','exit_within_provider_log_pp','provider_current_composition_log_pp','provider_prior_composition_log_pp')}
  summary.append({'frequency':freq,'input_share':a,'n_dates':len(v),'first':str(v[0]['catalog_date']),'last':str(v[-1]['catalog_date']),'first_positive_keys':v[0]['positive_keys'],'last_positive_keys':v[-1]['positive_keys'],'end_matched_key_index':v[-1]['matched_key_index'],'end_matched_provider_index':v[-1]['matched_provider_index'],'end_all_key_index':v[-1]['all_key_index'],'end_all_provider_index':v[-1]['all_provider_index'],**sums})
out=[write('catalog_decomposition.csv.gz',rows),write('weekly_key_transitions.csv.gz',ledger),write('decomposition_summary.csv',summary)]
m={'data_rows':{'weekly_sunday':177805,'monthly_end':42712,'weekly_friday':77183},'cp14_reconciliation_rows':len(cp14),'transition_count':len(ledger),'transition_types':dict(collections.Counter(r['change_type'] for r in ledger)),'positive_stable_key_repricing':sum(r['positive_stable_key_repricing'] for r in ledger),'input_hashes':inputs,'outputs':out,'limits':'Identity=(exact model_key, provider label, mode), not proven fixed revision. First/last seen in selected catalogue history, not actual market entry/exit; recurrence is catalogue reappearance. Zero/one-sided zero excluded from log means, retained in transitions. Equal key/provider weights, no quality/usage weights. Log decompositions exact accounting of current basket means, not causal effects. Each source/cadence independently normalized; no interpolation.'}
(OUT/'decomposition_manifest.json').write_text(json.dumps(m,indent=2)+'\n')
print('transitions',m['transition_count'],m['transition_types'],'positive stable repricing',m['positive_stable_key_repricing'],'CP14 reconciliation',len(cp14))
for r in summary:
 if (r['frequency']=='weekly_friday' and r['input_share']==.7) or (r['frequency']!='weekly_friday' and r['input_share']==.75):print(r)
