"""CP29 boundary evidence, source-reviewed tariff cases and comparability flags.
Full raw files remain in cache; published evidence is hashes, factual metadata,
and explicit mapping decisions. No provider price inferred from Git alone.
Usage: python build_evidence.py CACHE_ROOT
"""
from pathlib import Path
import csv,gzip,io,json,hashlib,math,datetime as dt,collections,sys,re
ROOT=Path(__file__).resolve().parents[2];OUT=Path(__file__).resolve().parent
CACHE=Path(sys.argv[1]);FP=CACHE/'upstream_first_parent_cache';B=CACHE/'boundary29_cache';O=CACHE/'official_tariff29_cache'
sha=lambda b:hashlib.sha256(b).hexdigest()
D=dt.date.fromisoformat;W=dt.timedelta(days=7)
inputs={}
def read(n):
 b=(ROOT/n).read_bytes();inputs[n]=sha(b)
 if n.endswith('.gz'):b=gzip.decompress(b)
 return list(csv.DictReader(io.StringIO(b.decode())))
def j(n):
 b=(ROOT/n).read_bytes();inputs[n]=sha(b);return json.loads(b)
def write(n,rs):
 assert rs
 s=io.StringIO(newline='');w=csv.DictWriter(s,list(rs[0]),lineterminator='\n');w.writeheader();w.writerows(rs);b=s.getvalue().encode()
 if n.endswith('.gz'):b=gzip.compress(b,mtime=0)
 (OUT/n).write_bytes(b);return {'file':n,'rows':len(rs),'bytes':len(b),'sha256':sha(b)}
def key(r):return r['week_ending'],r['model_key']
old=read('data/collection_28/extended_repricing_ledger.csv.gz');L={key(r):r for r in old}
assert len(L)==712
boundary=read('data/collection_29/first_parent_boundaries.csv');bm=j('data/collection_29/boundary_manifest.json');br={r['commit']:r for r in bm['raw_receipts']}
assert len(boundary)==20 and len(br)==88
raw={}
def fetch(c):
 if c not in raw:
  b=gzip.decompress((B/(c+'.json.gz')).read_bytes());assert sha(b)==br[c]['raw_sha256'];raw[c]=json.loads(b)
 return raw[c]
def pair(v):
 try:return v['litellm_provider'],v['mode'],float(v['input_cost_per_token'])*1e6,float(v['output_cost_per_token'])*1e6
 except (KeyError,ValueError,TypeError):return None
def match(v,r,s):
 return v and v[:2]==(r['provider'],r['mode']) and all(math.isclose(x,float(r[s+'_'+f+'_usd_mtok']),rel_tol=1e-10,abs_tol=1e-10) for x,f in zip(v[2:],('input','output')))
# Reuse located adjacent boundaries across other residual changes in the
# same weekly interval. Stronger evidence only if exact old and new pairs.
edges={(r['week_ending'],r['boundary_prior_commit'],r['boundary_current_commit']):r for r in boundary if r['status']=='adjacent_boundary_found'}
selected={(r['week_ending'],r['model_key']):r for r in boundary}
ex=[];context=collections.defaultdict(list)
for (d,a,b),e in sorted(edges.items()):
 A,Z=fetch(a),fetch(b)
 for r in old:
  if r['week_ending']!=d or r['has_any_context']!='False':continue
  k=r['model_key'];u,v=pair(A.get(k)),pair(Z.get(k))
  exact=match(u,r,'prior') and match(v,r,'current')
  selected_edge=key(r) in selected and selected[key(r)]['boundary_current_commit']==b and selected[key(r)]['boundary_prior_commit']==a
  if not exact and not selected_edge:continue
  assert match(v,r,'current') and u and not match(u,r,'current')
  x={'week_ending':d,'model_key':k,'provider':r['provider'],'prior_commit':a,'current_commit':b,'current_committer_utc':e['boundary_committer_date_utc'],'source_title':e['boundary_current_title'],'selected_top20':selected_edge,'both_weekly_pairs_exact':bool(exact),'boundary_prior_input_usd_mtok':u[2],'boundary_prior_output_usd_mtok':u[3],'boundary_current_input_usd_mtok':v[2],'boundary_current_output_usd_mtok':v[3],'boundary_prior_character_input_usd':A[k].get('input_cost_per_character',''),'boundary_current_character_input_usd':Z[k].get('input_cost_per_character',''),'boundary_prior_character_output_usd':A[k].get('output_cost_per_character',''),'boundary_current_character_output_usd':Z[k].get('output_cost_per_character','')}
  ex.append(x);context[key(r)].append(x)
assert all(k in context for k in selected)
# Source span receipts: factual metadata and hash only, no reproduced passages.
receipts=j('data/collection_29/official_source_receipts.json');sr={x['source_id']:x for x in receipts}
spanspec=[
 ('o3_change',8,16),('o3_snapshot',738,746),('gpt56_launch',112,117),('gpt56_change',54,55),
 ('haiku_change',16,16),('haiku_launch_secondary',41,43),('haiku_compilation_secondary',165,177),
 ('cohere_release',8,11),('cohere_card',13,16),('gemini15_cut',34,35),
 ('gemini25_tier',36,41),('vertex_char',2129,2135),('vertex_char',2260,2269),
 ('minimax_card',69,79),('sambanova_card',16,19),('gpt35_alias',74,76),
 ('deepseek_v3',45,51),('deepseek_alias',97,98),('partner_vertex',1564,1579),
 ('gpt35_card',738,740),('azure_o1_comparator',738,740)
]
spans=[]
for id,a,b in spanspec:
 s=sr[id];assert s['status']==200
 rawbody=gzip.decompress((O/(id+'.html.gz')).read_bytes());txt=(O/(id+'.txt')).read_bytes();assert sha(rawbody)==s['sha256'] and sha(txt)==s['normalized_text_sha256']
 ls=txt.decode().splitlines();assert 1<=a<=b<=len(ls)
 spans.append({'span_id':f'{id}:{a}-{b}','source_id':id,'line_start':a,'line_end':b,'span_sha256':sha('\n'.join(ls[a-1:b]).encode()),'raw_sha256':s['sha256'],'source_url':s['requested_url']})
# Dated cases, distinct from key-week observations. Rates describe standard
# text input (uncached) / output when actually comparable; current-only
# documents are not historical effective rates. Old rates from secondary
# archive compilation flagged. Fixed revision criterion is deliberately strict.
# id|developer/serving provider|model|reported date|date basis|grade|price before/after|source IDs|note
R=[
 ('o3','openai','o3-2025-04-16','2025-06-10','official_now_effective','A_fixed_revision',10,40,2,8,'o3_change;o3_snapshot','Official same model, 80% cut and new pair; explicit snapshot ID from official model page. Old pair implied by 80% and confirmed in catalogue. Alias not an extra case.'),
 ('luna','openai','gpt-5.6-luna','2026-07-30','official_starting_date','B_named_product_revision_not_certified',1,6,.2,1.2,'gpt56_launch;gpt56_change','Launch and new official standard prices, named tier; immutable snapshot identity not independently certified.'),
 ('terra','openai','gpt-5.6-terra','2026-07-30','official_starting_date','B_named_product_revision_not_certified',2.5,15,2,12,'gpt56_launch;gpt56_change','Same named API tier; immutable revision not independently certified. Same provider/date as Luna.'),
 ('haiku35','anthropic','claude-3-5-haiku-20241022','2024-12-03','official_new_price_by_date','C_prior_secondary_date_by',1,5,.8,4,'haiku_change;haiku_launch_secondary;haiku_compilation_secondary','Official dated new price; prior launch pair corroborated by contemporary press and secondary archive compilation, not directly re-extracted primary page. Actual effective date may precede the update.'),
 ('gemini15','gemini','Gemini 1.5 Flash family <128K','2024-08-12','official_starting_date','C_family_prior_compilation',.35,1.05,.075,.3,'gemini15_cut','Prior pair from CP28 compilation; official new pair/date; alias/revision equivalence unproven.'),
 ('gemini25','gemini','gemini-2.5-flash-preview-05-20','2025-06-17','official_ga_announcement','D_changed_billing_regime',.15,.6,.3,2.5,'gemini25_tier','Old .60 is catalogue non-thinking field; official announcement compares old thinking output 3.50 and merges regimes. No fixed-tier repricing sample.'),
 ('cohere_r7b','cohere_chat','command-r7b-12-2024','2024-12-13','official_launch_date_not_reprice','D_source_pair_reversal',.15,.0375,.0375,.15,'cohere_release;cohere_card;cohere_launch','Official release exact ID/date and card new pair; web-indexed launch article also reports new pair, captured launch HTML lacks price/body. Prior catalogue pair reversed. Strong correction sensitivity, not a dated market price change.'),
 ('minimax_m3','minimax','MiniMax-M3','','current_page_no_effective_date','D_discount_tier',.6,2.4,.3,1.2,'minimax_card','Current standard <=512K displays list and permanent discount; date and historic usage tier not established.'),
 ('sambanova_oss','sambanova','gpt-oss-120b','','current_page_no_effective_date','D_after_pair_only',3,4.5,.22,.59,'sambanova_card','Current rates match new pair only. Historical old pair and effective date not confirmed.'),
 ('vertex_oss120','vertex_ai-openai_models','gpt-oss-120b-maas','','current_page_no_effective_date','D_after_pair_only',.15,.6,.09,.36,'partner_vertex','Current provider route rates match after pair, no actual effective date or old rate.'),
 ('vertex_oss20','vertex_ai-openai_models','gpt-oss-20b-maas','','current_page_no_effective_date','D_after_pair_only',.075,.3,.07,.25,'partner_vertex','Current after pair only.'),
 ('groq_oss20','groq','openai/gpt-oss-20b','','current_page_no_effective_date','D_after_pair_only',.1,.5,.075,.3,'groq_gptoss_card','Indexed official card shows current pair, captured page is app shell without numbers. Exact source fix title exists; not historical market rate.'),
 ('gpt35','openai','gpt-3.5-turbo','2024-01-25','official_announcement_not_effective','D_alias_revision',1.5,2,.5,1.5,'gpt35_alias;gpt35_card','Announcement before study; explicit old alias migration to 0125. 2025 recorded update is not a fixed-revision same-day price change.'),
 ('deepseek_v3','deepseek','deepseek-chat','2025-02-08','official_promotion_end','D_promotion_after_pair_only','','',.27,1.1,'deepseek_v3','Promotion ends, cache-miss output rate pair; no old primary pair here.'),
 ('deepseek_vision','deepseek','deepseek-v4-flash-vision-exp','','current_page_alias_context','D_alias_and_time_tiers',.44,1.32,.3,1.2,'deepseek_alias','Current documentation retired legacy name and peak/offpeak rates; no fixed endpoint historical price claim.'),
 ('vertex1','vertex_ai-language-models','Gemini 1.0 Pro aliases','','character_basis_not_effective_date','D_incompatible_unit',.25,.5,.5,1.5,'vertex_char','Official character unit; final token fields equal 4 times character unit, intermediate different. Cannot assume constant workload conversion.'),
 ('native_audio','gemini','Gemini 2.5 native audio routes','','current_page_modality_context','D_modality_or_endpoint',.3,2.5,.5,2,'gemini_pricing','Live API text/audio separate rates. Current indexed pricing supports new pair for Dec2025 version only; other aliases contextual. Capture lacks visible price rows.'),
]
fields=['case_id','serving_provider_label','model_identity','reported_date','date_basis','evidence_grade','catalogue_prior_input_usd_mtok','catalogue_prior_output_usd_mtok','catalogue_current_input_usd_mtok','catalogue_current_output_usd_mtok','source_ids','interpretation']
cases=[dict(zip(fields,r)) for r in R];cases_by={r['case_id']:r for r in cases}
# explicit key links, no fuzzy date matching.
links={}
def link(case,week,keys,kind='pair_context'):
 for k in keys:
  assert (week,k) in L and (week,k) not in links,(case,week,k)
  links[week,k]=(case,kind)
link('o3','2025-06-15',['o3','o3-2025-04-16'])
link('luna','2026-08-02',['gpt-5.6-luna']);link('terra','2026-08-02',['gpt-5.6-terra'])
link('haiku35','2025-03-02',['claude-3-5-haiku-20241022'])
link('gemini15','2024-09-15',['gemini/gemini-1.5-flash','gemini/gemini-1.5-flash-latest'])
link('gemini25','2025-06-22',['gemini/gemini-2.5-flash-preview-05-20']);link('gemini25','2025-06-22',['gemini-2.5-flash-preview-05-20'],'cross_provider_regime_context_only')
link('cohere_r7b','2026-06-21',['command-r7b-12-2024'])
link('minimax_m3','2026-06-21',['minimax/MiniMax-M3'])
link('sambanova_oss','2026-06-28',['sambanova/gpt-oss-120b'])
link('vertex_oss120','2026-08-23',['vertex_ai/openai/gpt-oss-120b-maas']);link('vertex_oss20','2026-09-13',['vertex_ai/openai/gpt-oss-20b-maas'])
link('groq_oss20','2026-01-25',['groq/openai/gpt-oss-20b'])
link('gpt35','2025-09-28',['gpt-3.5-turbo'])
link('deepseek_v3','2025-02-09',['deepseek/deepseek-chat'])
link('deepseek_vision','2026-09-13',['deepseek-v4-flash-vision-exp','deepseek/deepseek-v4-flash-vision-exp'])
link('vertex1','2024-06-23',['gemini-1.0-pro','gemini-1.0-pro-001','gemini-1.0-pro-002','gemini-pro'],'character_context_only')
link('native_audio','2026-08-30',[r['model_key'] for r in old if r['provider']=='gemini' and r['week_ending']=='2026-08-30' and 'native-audio' in r['model_key']],'live_modality_context_only')
linkrows=[]
for k,(case,kind) in sorted(links.items()):
 r=L[k];c=cases_by[case]
 for side,f in [('prior','input'),('prior','output'),('current','input'),('current','output')]:
  expected=c['catalogue_'+side+'_'+f+'_usd_mtok']
  if expected!='':assert math.isclose(float(r[side+'_'+f+'_usd_mtok']),expected,abs_tol=1e-9,rel_tol=1e-9),(k,side,f)
 basis=c['date_basis'];date=c['reported_date'];d=D(k[0]);a=d-W
 diff=(d-D(date)).days if date and basis in ('official_now_effective','official_starting_date','official_new_price_by_date','official_promotion_end') else ''
 linkrows.append({'week_ending':k[0],'model_key':k[1],'provider':r['provider'],'case_id':case,'link_kind':kind,'evidence_grade':c['evidence_grade'],'reported_date':date,'date_basis':basis,'catalog_week_minus_reported_day':diff,'min_calendar_day_difference':diff-6 if diff!='' else '','same_fixed_revision_eligible':case=='o3' and k[1]=='o3-2025-04-16','named_standard_rate_eligible':case in ('o3','luna','terra') and k[1]!='o3'})
# Full raw metadata screen over matched positive normalized catalogue keys.
# Explicit output list excluding text is direct nontext output evidence; missing
# lists are unknown, not exclusion. A realtime-only endpoint is separate scope.
# For old Vertex names, use official billing family and raw character fields;
# do not extrapolate all future Google variants from broad wording in docs.
meta=json.loads(gzip.decompress((ROOT/'data/collection_25/first_parent_snapshot_manifest.json.gz').read_bytes()))
p=collections.defaultdict(dict)
for y in (2024,2025,2026):
 for r in read(f'data/collection_25/first_parent_price_runs_{y}.csv.gz'):
  if r['price_status']!='positive_listed':continue
  a,b=D(r['first_week_ending']),D(r['last_week_ending']);k=(r['model_key'],r['provider'],r['mode'])
  v=(float(r['input_usd_per_million_tokens']),float(r['output_usd_per_million_tokens']))
  while a<=b:p[str(a)][k]=v;a+=W
flags=[];fmap=collections.defaultdict(set);stats=collections.Counter()
for m in meta:
 d=m['week_ending_utc'];blob=gzip.decompress((FP/'raw'/(m['source_commit']+'.json.gz')).read_bytes());assert sha(blob)==m['raw_sha256']
 raw0=json.loads(blob)
 for k in sorted(p[d]):
  name,provider,mode=k;v=raw0[name]
  assert match(pair(v),{'provider':provider,'mode':mode,'prior_input_usd_mtok':p[d][k][0],'prior_output_usd_mtok':p[d][k][1]},'prior')
  mod=v.get('supported_output_modalities');ep=v.get('supported_endpoints')
  mo=isinstance(mod,list) and len(mod)>0;rt=isinstance(ep,list) and bool(ep) and all(x in ('/v1/realtime','realtime') for x in ep)
  nontext=mo and 'text' not in mod
  charfamily=provider=='vertex_ai-language-models' and ('gemini-1.5' in name.lower() or name in ('gemini-1.0-pro','gemini-1.0-pro-001','gemini-1.0-pro-002','gemini-pro'))
  if mo:stats['output_modality_list_present']+=1
  else:stats['output_modality_unknown']+=1
  stats['positive_key_dates']+=1
  if charfamily or nontext or rt:
   a={'catalog_date':d,'model_key':name,'provider':provider,'mode':mode,'source_commit':m['source_commit'],'vertex_legacy_character_family':charfamily,'explicit_nontext_output_only':nontext,'realtime_only_endpoint_list':rt,'output_modalities_json':json.dumps(mod,separators=(',',':')),'endpoints_json':json.dumps(ep,separators=(',',':')),'character_input_usd':v.get('input_cost_per_character',''),'character_output_usd':v.get('output_cost_per_character','')}
   flags.append(a);fmap[d,k].update(x for x,b in [('character',charfamily),('nontext',nontext),('realtime',rt)] if b)
for r in old:
 k=key(r);d,name=k;kk=(name,r['provider'],r['mode']);classes=fmap[d,kk]|fmap[str(D(d)-W),kk]
 ev=links.get(k,('',''))[0]
 # Context from raw field flag or exact boundary / explicit official case,
 # not a verified same product. New fix sensitivity narrowly scoped: explicit
 # JAIS unit label, official Cohere launch/card reversal, Groq current card
 # + source fix title. Do not treat modalities or rate-tier changes as fixes.
 newfix=k in {('2026-11-08','azure_ai/jais-30b-chat'),('2026-06-21','command-r7b-12-2024'),('2026-01-25','groq/openai/gpt-oss-20b')}
 if newfix:assert context[k]
 priorfix=r['combined_fix_neutralization']=='True' or r['additional_fix_sensitivity']=='True'
 assert not(newfix and priorfix)
 r.update(cp29_boundary_context=bool(context[k]),cp29_official_case_id=ev,cp29_scope_flags=';'.join(sorted(classes)),cp29_additional_fix_sensitivity=newfix,cp29_any_context=r['has_any_context']=='True' or bool(context[k]) or bool(ev) or bool(classes))
 r['cp29_new_context']=r['has_any_context']=='False' and r['cp29_any_context']
pending=collections.defaultdict(list)
for r in old:
 if not r['cp29_any_context']:pending[r['week_ending'],r['provider']].append(r)
priority=[{'week_ending':d,'provider':g,'remaining_keys':len(v),'gross_abs_log_pp':round(sum(abs(float(r['weighted_contribution_log_pp'])) for r in v),11)} for (d,g),v in pending.items()]
priority.sort(key=lambda x:(-x['gross_abs_log_pp'],x['week_ending'],x['provider']))
total=sum(abs(float(r['weighted_contribution_log_pp'])) for r in old)
out=[write('boundary_expanded_matches.csv',ex),write('official_source_spans.csv',spans),write('official_tariff_cases.csv',cases),write('official_case_key_links.csv',linkrows),write('comparability_flags.csv.gz',flags),write('repricing_evidence_29.csv.gz',old),write('remaining_priority.csv',priority)]
m={'boundary_expansion_rows':len(ex),'boundary_distinct_context_keys':sum(bool(x) for x in context.values()),'exact_boundary_pairs':sum(r['both_weekly_pairs_exact'] for r in ex),'official_source_pages':len(receipts),'official_and_secondary_spans':len(spans),'official_context_cases':len(cases),'case_key_links':len(linkrows),'strict_fixed_revision_cases':sum(x['evidence_grade']=='A_fixed_revision' for x in cases),'named_standard_rate_cases_including_A':sum(x['evidence_grade'].startswith(('A_','B_')) for x in cases),'named_standard_rate_provider_days':len({(x['serving_provider_label'],x['reported_date']) for x in cases if x['evidence_grade'].startswith(('A_','B_'))}),'new_context_rows':sum(r['cp29_new_context'] for r in old),'context_rows':sum(r['cp29_any_context'] for r in old),'remaining_rows':sum(not r['cp29_any_context'] for r in old),'gross_abs_context_share':sum(abs(float(r['weighted_contribution_log_pp'])) for r in old if r['cp29_any_context'])/total,'additional_fix_keys':sum(r['cp29_additional_fix_sensitivity'] for r in old),'scope_flag_observations':len(flags),'scope_metadata_counts':dict(stats),'scope_class_counts':dict(collections.Counter(x for v in fmap.values() for x in v)),'input_hashes':inputs,'outputs':out,'limits':'Source contexts are not validated market rate changes. Source spans factual manual review; cohere launch and Groq/Gemini pricing pages indexed web evidence but captured visible HTML incomplete. Raw flags are catalogue metadata not independent capability or billing audit; absent lists unknown. Fixed revision A only o3; B named tiers not immutable revision; C old secondary/alias or date-by; D excluded. No inferential open-vs-closed sample. Boundary may not be first/last transition. 3 new fix masks only exploratory, preserve original prices.'}
(OUT/'evidence_manifest.json').write_text(json.dumps(m,indent=2)+'\n')
print(json.dumps({k:v for k,v in m.items() if k not in ('inputs','input_hashes','outputs')},indent=2))
