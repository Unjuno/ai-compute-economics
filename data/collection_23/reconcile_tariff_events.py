"""Reconcile source-confirmed tariff dates and catalogue observation intervals.
TPI row-level source data remain in local CP22 cache; published diagnostics are aggregate.
"""
from pathlib import Path
import csv,gzip,io,json,hashlib,datetime as dt,math,collections,re,sys,unicodedata
ROOT=Path(__file__).resolve().parents[2];OUT=Path(__file__).resolve().parent
CACHE=Path(sys.argv[1])
D=dt.date.fromisoformat;DAY=dt.timedelta(days=1);WEEK=7*DAY
sha=lambda b:hashlib.sha256(b).hexdigest()
inputs={}
def read(n):
 b=(ROOT/n).read_bytes();inputs[n]=sha(b)
 if n.endswith('.gz'):b=gzip.decompress(b)
 return list(csv.DictReader(io.StringIO(b.decode('utf-8-sig'))))
def write(n,r):
 assert r
 s=io.StringIO(newline='');w=csv.DictWriter(s,list(r[0]),lineterminator='\n');w.writeheader();w.writerows(r);b=s.getvalue().encode()
 if n.endswith('.gz'):b=gzip.compress(b,mtime=0)
 (OUT/n).write_bytes(b);return {'file':n,'rows':len(r),'sha256':sha(b),'bytes':len(b)}
def shiftmonth(d,n):
 y,m=divmod(d.year*12+d.month-1+n,12);return dt.date(y,m+1,1)
base=read('data/events/price_changes_verified.csv');assert len(base)==1
o=base[0]
# Official source statements independently verified on CP22 or this integration.
# Fixed standard uncached tariffs only in the first 3 records.
R=[
 ['oa-o3-20250610-price','openai','o3','2025-06-10','','standard_flat_change',o['input_before'],o['input_after'],o['output_before'],o['output_after'],o['source_url'],'','Existing CP01 verified tariff record, o3-pro launch same day.'],
 ['oa-gpt56-luna-20260730-price','openai','gpt-5.6-luna','2026-07-30','','standard_flat_change',1,.2,6,1.2,'https://openai.com/index/advancing-the-price-performance-frontier-with-gpt-5-6/','https://openai.com/index/gpt-5-6/','Developer launch and July 30 new standard input/output prices; 80% reduction.'],
 ['oa-gpt56-terra-20260730-price','openai','gpt-5.6-terra','2026-07-30','','standard_flat_change',2.5,2.,15,12,'https://openai.com/index/advancing-the-price-performance-frontier-with-gpt-5-6/','https://openai.com/index/gpt-5-6/','Developer launch and July 30 new standard input/output prices; 20% reduction.'],
 ['oa-gpt56-sol-20260821-promo','openai','gpt-5.6-sol','2026-08-21','','temporary_promotion','','','','','https://openai.com/index/gpt-5-6/','https://community.openai.com/t/20-price-reduction-for-gpt-5-6-sol-api-codex-credits-and-chatgpt-work/1391726','Developer dated update reports temporary reduction for three months; not a permanent standard tariff.'],
 ['ds-v4-20260816-time-tiers','deepseek','deepseek-v4-pro;deepseek-v4-flash','2026-08-16','2026-08-16T16:00:00Z','time_of_day_price_regime_change','','','','','https://api-docs.deepseek.com/updates/','','Aug 13 update announces new peak/off-peak regime effective Aug 16 16:00 UTC; off-peak half peak, usage mix unknown. TPI local-day booking differs.'],
 ['ds-v41flash-20260910-joint','deepseek','deepseek-flash','2026-09-10','','joint_revision_and_pricing_change','','','','','https://api-docs.deepseek.com/updates/','','Official release, older aliases rerouted, prices reduced; not same fixed revision or independently verified exact tariff pair.']
]
fields=['tariff_event_id','provider','model_key_or_scope','effective_date','effective_timestamp_utc_if_reported','tariff_event_kind','prior_input_usd_mtok','current_input_usd_mtok','prior_output_usd_mtok','current_output_usd_mtok','primary_source_url','supporting_source_url','evidence_note']
events=[dict(zip(fields,x)) for x in R]
assert len({x['tariff_event_id'] for x in events})==len(events)
transitions=read('data/collection_23/weekly_key_transitions.csv.gz')
matches=[]
for e in events:
 if e['tariff_event_kind']!='standard_flat_change':continue
 rs=[r for r in transitions if r['positive_stable_key_repricing']=='True' and r['current_provider']==r['prior_provider']==e['provider'] and r['model_key']==e['model_key_or_scope'] and r['interval_start_exclusive_catalog_date']<e['effective_date']<=r['interval_end_inclusive_catalog_date']]
 rs=[r for r in rs if all(math.isclose(float(r[k]),float(e[k]),abs_tol=1e-10,rel_tol=1e-10) for k in ('prior_input_usd_mtok','current_input_usd_mtok','prior_output_usd_mtok','current_output_usd_mtok'))]
 assert len(rs)==1,e
 r=rs[0]
 matches.append({'tariff_event_id':e['tariff_event_id'],'provider':e['provider'],'model_key':r['model_key'],'official_effective_date':e['effective_date'],'catalog_interval_start_exclusive':r['interval_start_exclusive_catalog_date'],'catalog_interval_end_inclusive':r['interval_end_inclusive_catalog_date'],'both_tariff_pairs_equal':True,'catalog_blend75_change_pct':r['blend75_change_pct'],'primary_source_url':e['primary_source_url'],'interpretation':'effective date within observed catalogue transition interval; not invoice confirmation or causal impact'})
assert len(matches)==3
# Label *known* tariff events in the full baseline/target calendar span. This is
# deliberately conservative: events on the GPU aggregate's last day may follow
# some reads. The small verified register is nonexhaustive.
W=read('data/collection_23/outside_event_period_windows.csv.gz')
overlap=[]
for r in W:
 a=D(r['baseline_period_start']);b=D(r['target_period_start'])
 end=b+6*DAY if r['frequency']=='weekly' else shiftmonth(b,1)-DAY
 hits=[x for x in events if a<=D(x['effective_date'])<=end]
 if hits:
  overlap.append({'gpu_source':r['gpu_source'],'gpu_regime':r['gpu_regime'],'frequency':r['frequency'],'event_period_start':r['event_period_start'],'horizon':r['horizon_periods_after_event_period'],'baseline_period_start':str(a),'target_period_end':str(end),'model_event_group':r['group'],'known_tariff_events_in_bin_span':len(hits),'known_tariff_event_ids':';'.join(x['tariff_event_id'] for x in hits)})
# TPI dated event records: do not equate "published" or "official" label to
# independently verified market event. Aggregate exact literal-namespace candidate
# reconciliation with CP05 adjacent weekly snapshots. No TPI raw rows published.
tpi_audit=json.loads((ROOT/'data/collection_22/tpi_audit.json').read_text())
raw=(CACHE/'PriceEvent.json').read_bytes();assert sha(raw)==tpi_audit['acquisition']['PriceEvent']['sha256']
TP=json.loads(raw);assert len(TP)==172
p=collections.defaultdict(dict)
for y in (2024,2025,2026):
 for r in read(f'data/collection_05/weekly_price_runs_{y}.csv.gz'):
  d=D(r['first_week_ending']);end=D(r['last_week_ending'])
  while d<=end:
   p[d][r['provider'],r['model_key']]=(float(r['input_usd_per_million_tokens']),float(r['output_usd_per_million_tokens']),r['price_status']);d+=WEEK
assert sum(map(len,p.values()))==177805
types=collections.defaultdict(collections.Counter)
ev=read('data/collection_21/harmonized_event_register.csv.gz')
def norm(v):return ' '.join(unicodedata.normalize('NFKC',str(v or '')).casefold().split())
def org(v):return {'qwen':'qwen','alibaba':'qwen','google deepmind':'google','deepmind':'google','meta ai':'meta','xai':'xai','moonshotai':'moonshot ai'}.get(norm(v),norm(v))
calendar=collections.defaultdict(set)
for r in ev:
 calendar[(org(r['organization']),norm(r['model_family']),r['event_date'])].add(r['event_id'])
correction=re.compile(r'(?i)\b(?:correction|corrected|incorrect|erroneous|data fix|record fix|backfill|booking error)\b')
for x in TP:
 d=D(x['effective_date'])
 if not D('2024-06-03')<=d<=D('2026-11-29'):continue
 k=x['event_type'];note=x.get('notes') or ''
 flagged=k=='price_correction' or bool(correction.search(note))
 cls='correction_mentioned' if flagged else 'reported_price_change_candidate' if k in ('price_cut','price_decrease','price_increase') else 'reported_launch' if k=='launch' else 'other_lifecycle'
 c=types[cls];c['rows']+=1;c['missing_source_url']+=not bool(x.get('source_url'))
 c['same_reported_name_org_day_event_context']+=bool(calendar[(org(x['provider']),norm(x['model_name']),x['effective_date'])])
 b=d+(6-d.weekday())*DAY;a=b-WEEK
 assert a in p and b in p
 provider=x['provider'];mid=x['model_id']
 suffix=mid.removeprefix(provider+'/')
 keys=[key for key in ((provider,mid),(provider,suffix)) if key in p[b]]
 keys=list(dict.fromkeys(keys))
 if len(keys)!=1:
  c['no_unique_namespace_candidate']+=1;continue
 c['unique_namespace_candidate']+=1
 old=p[a].get(keys[0]);new=p[b][keys[0]]
 try:
  tp=(float(x['input_per_mtok']),float(x['output_per_mtok']))
  equal=all(math.isclose(v,w,abs_tol=1e-9,rel_tol=1e-9) for v,w in zip(tp,new[:2]))
 except (ValueError,TypeError):equal=False
 c['current_two_sided_tariff_equal']+=equal
 if old is not None and old[2]==new[2]=='positive_listed' and old[:2]!=new[:2]:
  c['same_key_two_sided_change_observed']+=1
  c['change_observed_and_new_tariff_equal']+=equal
outputs=[write('official_tariff_event_register.csv',events),write('verified_tariff_catalog_matches.csv',matches),write('known_tariff_overlap_windows.csv.gz',overlap)]
m={'official_tariff_event_records':len(events),'flat_pair_effective_date_matches':len(matches),'known_tariff_overlap_baseline_windows':len(overlap),'tpi_published_event_rows_all':len(TP),'tpi_rows_inside_adjacent_weekly_periods':sum(v['rows'] for v in types.values()),'tpi_diagnostic_by_class':{k:dict(v) for k,v in sorted(types.items())},'source_cache_sha256':sha(raw),'input_hashes':inputs,'outputs':outputs,'limits':'Six deliberately selected source-confirmed pricing-related event records, three exact stable flat tariff pairs. Other records are regime/promo/joint revision changes; no invented standard before/after prices. TPI notes regex is a review flag, not exhaustive correction identification. TPI same name/provider/day is contextual only. Namespace candidates remove only matching provider slash; no model version equivalence or independently established effective timing. No raw TPI event rows redistributed; no all-market repricing count or causal effect.'}
(OUT/'tariff_integration_manifest.json').write_text(json.dumps(m,indent=2)+'\n')
print(json.dumps({k:v for k,v in m.items() if k not in ('input_hashes','outputs')},indent=2))
