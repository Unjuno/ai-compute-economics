"""Cross-check catalogue changes against archived-provider-page compilation.
No raw provider HTML independently reverified; archive capture date != effective date.
All joins explicit and contextual, not proof of identical SKU.
"""
from pathlib import Path
import csv,gzip,io,json,hashlib,collections,datetime as dt,math,re,statistics as st
ROOT=Path(__file__).resolve().parents[2];OUT=Path(__file__).resolve().parent
D=dt.date.fromisoformat;W=dt.timedelta(days=7)
sha=lambda b:hashlib.sha256(b).hexdigest()
inputs={}
def read(n):
 b=(ROOT/n).read_bytes();inputs[n]=sha(b)
 if n.endswith('.gz'):b=gzip.decompress(b)
 return list(csv.DictReader(io.StringIO(b.decode())))
def write(n,rs):
 s=io.StringIO(newline='');w=csv.DictWriter(s,list(rs[0]),lineterminator='\n');w.writeheader();w.writerows(rs);b=s.getvalue().encode()
 if n.endswith('.gz'):b=gzip.compress(b,mtime=0)
 (OUT/n).write_bytes(b);return {'file':n,'sha256':sha(b),'bytes':len(b),'rows':len(rs)}
def equal(a,b):return all(math.isclose(x,y,abs_tol=1e-9,rel_tol=1e-9) for x,y in zip(a,b))
def pair(r):return float(r['input_per_million_tokens']),float(r['output_per_million_tokens'])
def pair0(r,s):return float(r[s+'_input_usd_mtok']),float(r[s+'_output_usd_mtok'])
def norm(s):return s.strip().casefold()
# Deliberately do not join Vertex, Azure, Bedrock or reseller routes to
# first-party provider prices. No fuzzy or version-number stripping.
P={'openai':'openai','text-completion-openai':'openai','anthropic':'anthropic','gemini':'google','deepinfra':'deepinfra','groq':'groq','mistral':'mistral','cohere':'cohere','cohere_chat':'cohere','deepseek':'deepseek','together_ai':'together','fireworks_ai':'fireworks','xai':'xai'}
manual={
 ('groq','llama3-8b-8192'):'llama-3-8b',
 ('groq','llama3-70b-8192'):'llama-3-70b',
 ('groq','gemma-7b-it'):'gemma-7b',
 ('groq','mixtral-8x7b-32768'):'mixtral-8x7b-smoe',
 ('gemini','gemini-1.5-flash-latest'):'gemini-1.5-flash',
}
B=read('data/broadrouter/observations.csv')
bm=json.loads((ROOT/'data/broadrouter/manifest.json').read_text())
inputs['data/broadrouter/manifest.json']=sha((ROOT/'data/broadrouter/manifest.json').read_bytes())
assert sha((ROOT/'data/broadrouter/observations.csv').read_bytes())==bm['file_sha256']
A=[r for r in B if r['eligible_paid_standard_usd']=='true' and r['currency']=='USD' and r['promo']=='false' and r['anomaly']=='false' and min(pair(r))>0]
assert len(B)==3337
by=collections.defaultdict(list)
for r in A:by[r['provider'],r['series']].append(r)
for k,v in by.items():v.sort(key=lambda x:(x['observation_date'],x['snapshot_timestamp'],x['id']))
ledger=read('data/collection_27/first_parent_repricing_ledger.csv.gz')
assert len(ledger)==712
# A suffix candidate across owner namespaces is only a weak context. Reject
# names with multiple original model keys after dropping the serving prefix,
# except explicit manual alias mappings (which stay flagged as such).
suffix_keys=collections.defaultdict(set)
for r in read('data/collection_25/first_parent_price_runs_2024.csv.gz')+read('data/collection_25/first_parent_price_runs_2025.csv.gz')+read('data/collection_25/first_parent_price_runs_2026.csv.gz'):
 if r['provider']!='deepinfra':continue
 key=r['model_key'];s=norm(key.split('/')[-1]).replace('_','-')
 suffix_keys[s].add(key)
src=collections.defaultdict(set);srcc=collections.defaultdict(set)
for r in read('data/collection_28/additional_commit_matches.csv'):
 if r['reachable_current_not_prior']=='True':
  k=(r['week_ending'],r['model_key']);src[k].add(r['review_class']);srcc[k].add(r['commit'])
assert len(src)==120
def candidate(r):
 p=r['provider'];key=r['model_key'];ap=P.get(p)
 if not ap:return '', '', 'provider_not_covered'
 s=key.removeprefix(p+'/');q=norm(s)
 if (p,s) in manual:
  t=manual[p,s];assert (ap,t) in by
  return ap,t,'manual_family_context'
 # Exact full slug or normalized series / name. Never strip -latest.
 exact={k for (z,k),vs in by.items() if z==ap and any(norm(x['slug'])==q for x in vs if x['slug'])}
 if len(exact)==1:return ap,next(iter(exact)),'exact_archive_slug'
 if len(exact)>1:return ap,'','ambiguous_slug'
 names={k for (z,k),vs in by.items() if z==ap and (norm(k)==q or any(norm(x['model'])==q for x in vs))}
 if len(names)==1:return ap,next(iter(names)),'exact_archive_name_or_series'
 if len(names)>1:return ap,'','ambiguous_name'
 # Explicit Mistral API name in archive notes; distinct versions with same
 # alias are not merged. Only use model-specific contemporaneous official
 # notes for the three selected alias updates below.
 if p=='deepinfra':
  t=norm(s.split('/')[-1]).replace('_','-')
  if len(suffix_keys[t])==1 and (ap,t) in by:return ap,t,'unique_owner_suffix_context'
 return ap,'','no_exact_candidate'
# Official source events independently checked online. Gemini effective
# date documented; archive prior price separate evidence. Mistral source
# describes new model rather than old SKU repricing. Later price confirmation
# for Small 3.1 is not a release-date tariff confirmation.
G={('2024-09-15','gemini/gemini-1.5-flash'),('2024-09-15','gemini/gemini-1.5-flash-latest')}
MS={('2025-03-16','mistral/mistral-small'),('2025-03-16','mistral/mistral-small-latest')}
MM={('2025-06-01','mistral/mistral-medium-latest')}
def official(k):
 if k in G:return 'gemini-flash-20240812','2024-08-12','effective_date_and_after_pair','https://developers.googleblog.com/en/gemini-15-flash-updates-google-ai-studio-gemini-api/'
 if k in MS:return 'mistral-small-3.1','2025-03-17','release_and_later_new_version_pair_only','https://docs.mistral.ai/resources/release-notes/2025-03-17-mistral-small-3-1-release'
 if k in MM:return 'mistral-medium-3','2025-05-07','new_version_release_and_price','https://mistral.ai/news/mistral-medium-3/'
 return '','','',''
out=[];refs={};enriched=[]
for r in ledger:
 d=D(r['week_ending']);a=d-W;k=(str(d),r['model_key']);ap,s,basis=candidate(r)
 prior,cur=pair0(r,'prior'),pair0(r,'current')
 if k in MS:
  # The 2025-03-16 catalogue alias change precedes March 17 new version
  # launch; cannot force association to an exact old/new version pair.
  ap='mistral';s='';basis='version_alias_ambiguous'
 if k in MM:
  ap='mistral';s='mistral-medium-3';basis='new_version_context_only'
 obs=[x for x in by[ap,s] if a-dt.timedelta(days=90)<=D(x['observation_date'])<=d+dt.timedelta(days=90)] if s else []
 # Capture timestamps resolve multiple dates. If latest date has inconsistent
 # prices, decline classification for that endpoint; do not choose a match.
 pre=[x for x in obs if D(x['observation_date'])<=a]
 post=[x for x in obs if D(x['observation_date'])>=d]
 def edge(rs,latest):
  if not rs:return None,False
  date=(max if latest else min)(x['observation_date'] for x in rs)
  z=[x for x in rs if x['observation_date']==date]
  if len({pair(x) for x in z})!=1:return None,True
  return (max if latest else min)(z,key=lambda x:x['snapshot_timestamp']),False
 x,amb0=edge(pre,True);y,amb1=edge(post,False)
 def relation(v):
  if not v:return ''
  return 'prior_pair' if equal(pair(v),prior) else 'current_pair' if equal(pair(v),cur) else 'neither_pair'
 xr,yr=relation(x),relation(y)
 before_new=[z for z in pre if equal(pair(z),cur)]
 before_old=[z for z in obs if D(z['observation_date'])<=a and equal(pair(z),prior)]
 after_new=[z for z in obs if D(z['observation_date'])>=d and equal(pair(z),cur)]
 # Strict context: nearest prior capture already shows the new pair,
 # and nearest subsequent capture also shows it. Neither proves the
 # rate never reverted or the SKU and price tier are identical.
 stale=(xr==yr=='current_pair')
 bracket=(xr=='prior_pair' and yr=='current_pair')
 state='no_candidate' if not s else 'no_nearby_capture' if not obs else 'conflicting_capture' if amb0 or amb1 else 'new_pair_already_observed' if stale else 'old_to_new_capture_bracket' if bracket else 'prior_capture_current_pair_only' if xr=='current_pair' else 'post_capture_prior_pair' if yr=='prior_pair' else 'nearby_price_context'
 ev,ed,etype,url=official(k)
 if ev.startswith('gemini-flash'):
  assert equal(cur,(.075,.3)) and ed<str(a)
  assert any(equal(pair(z),prior) for z in obs) and before_new
  state='official_effective_before_catalog_interval'
 if ev.startswith('mistral'):
  state='version_context_only'
 for z in (x,y):
  if z:refs[z['id']]=z
 out.append({'week_ending':str(d),'model_key':r['model_key'],'provider':r['provider'],'archive_provider':ap,'archive_series':s,'join_basis':basis,'nearby_archive_rows':len(obs),'prior_capture_id':x['id'] if x else '','prior_capture_date':x['observation_date'] if x else '','prior_capture_pair_relation':xr,'post_capture_id':y['id'] if y else '','post_capture_date':y['observation_date'] if y else '','post_capture_pair_relation':yr,'before_baseline_new_pair_capture_count':len(before_new),'before_baseline_old_pair_capture_count':len(before_old),'after_target_new_pair_capture_count':len(after_new),'archive_context_state':state,'official_context_id':ev,'official_reported_date':ed,'official_date_basis':etype,'official_source_url':url,'catalog_interval_days_from_official_date_min':(a-D(ed)).days+1 if etype=='effective_date_and_after_pair' else '','catalog_interval_days_from_official_date_max':(d-D(ed)).days if etype=='effective_date_and_after_pair' else '','old_review_state':r['review_state']})
 # New contextual coverage: do not imply direct raw capture revalidation.
 archive_context=state not in ('no_candidate','no_nearby_capture','conflicting_capture')
 context=bool(src[k]) or archive_context or bool(ev)
 # Additional correction sensitivity limited to explicit unit error or
 # selected maintainer fix labels. No refresh/alias/batch labels included.
 # Groq earlier-pair archive context not a pure error; keep in stale mask.
 newfix=bool(src[k]&{'explicit_unit_error_label','maintainer_fix_label'}) and not ev and not stale and not bracket and r['provider']!='groq'
 preexisting=r['combined_fix_neutralization']=='True'
 # Archived prior matches need no after capture assumption in official
 # dated Gemini example, otherwise require two captures. This is sensitivity
 # to observation-time placement, NOT a price correction.
 delayed=state in ('new_pair_already_observed','official_effective_before_catalog_interval') and not preexisting
 enriched.append({**r,'additional_commit_classes':';'.join(sorted(src[k])),'additional_commit_ids':';'.join(sorted(srcc[k])),'archive_context_state':state,'archive_join_basis':basis,'official_context_id':ev,'new_context':r['review_state']=='unreviewed' and context,'additional_fix_sensitivity':newfix and not preexisting,'delayed_listing_sensitivity':delayed,'has_any_context':r['review_state']!='unreviewed' or context})
assert len(out)==712
# Publish only receipt fields from existing licensed normalized compilation.
refrows=[{k:r[k] for k in ('id','provider','series','model','slug','observation_date','snapshot_timestamp','input_per_million_tokens','output_per_million_tokens','archive_url','page_url','unit_original','note')} for r in sorted(refs.values(),key=lambda x:x['id'])]
outputs=[write('archive_reconciliation.csv.gz',out),write('archive_reference_rows.csv.gz',refrows),write('extended_repricing_ledger.csv.gz',enriched)]
pending=collections.defaultdict(list)
for r in enriched:
 if not r['has_any_context']:pending[r['week_ending'],r['provider']].append(r)
priority=[{'week_ending':d,'provider':g,'unreviewed_keys':len(v),'gross_abs_log_pp':round(sum(abs(float(x['weighted_contribution_log_pp'])) for x in v),11)} for (d,g),v in pending.items()]
priority.sort(key=lambda x:(-x['gross_abs_log_pp'],x['week_ending'],x['provider']))
outputs.append(write('remaining_priority.csv',priority))
total=sum(abs(float(r['weighted_contribution_log_pp'])) for r in enriched)
m={'rows':len(out),'archive_eligible_rows':len(A),'archive_candidate_rows':sum(bool(r['archive_series']) for r in out),'archive_context_states':dict(collections.Counter(r['archive_context_state'] for r in out)),'archive_reference_rows':len(refrows),'new_context_rows':sum(r['new_context'] for r in enriched),'total_context_rows':sum(r['has_any_context'] for r in enriched),'remaining_no_context_rows':sum(not r['has_any_context'] for r in enriched),'gross_abs_context_share':sum(abs(float(r['weighted_contribution_log_pp'])) for r in enriched if r['has_any_context'])/total,'additional_fix_sensitivity_keys':sum(r['additional_fix_sensitivity'] for r in enriched),'delayed_listing_sensitivity_keys':sum(r['delayed_listing_sensitivity'] for r in enriched),'official_effective_date_context_rows':sum(r['archive_context_state']=='official_effective_before_catalog_interval' for r in out),'inputs':inputs,'outputs':outputs,'archive_retrieval_limit':'Four cited Wayback URLs attempted via web tool; inaccessible. Uses previously acquired BroadRouter CC BY 4.0 normalized compilation; not independently re-extracted raw provider captures. Capture timestamps not effective dates. Provider mapping and series candidate, not verified SKU/region/tier. 90-day bracket exploratory.','source_attribution':'BroadRouter historical pricing compilation, each original provider and Internet Archive via archive_reference_rows.csv.gz; CC BY 4.0 compilation only.','limits':'A new pair already observed before prior catalogue cutoff is contextual evidence of delayed/changed listing, not proof of constant historic tariff. No price imputation or backdating. Price-matching alone does not identify SKU. Official Gemini date separately verified; Mistral version context is not identical revision.'}
(OUT/'archive_audit.json').write_text(json.dumps(m,indent=2)+'\n')
print(json.dumps({k:v for k,v in m.items() if k not in ('outputs','inputs')},indent=2))
for r in out:
 if r['archive_context_state'] in ('official_effective_before_catalog_interval','new_pair_already_observed','old_to_new_capture_bracket') and r['old_review_state']=='unreviewed':
  print(r['week_ending'],r['model_key'],r['archive_context_state'],r['prior_capture_date'],r['post_capture_date'])
