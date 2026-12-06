"""Independent retrospective quality-price diagnostic; NOT replication of Zhu's estimator.

Uses verified v1.0.2 bundle, unambiguous author Tier-1 crosswalk, and supplied
estimated theta (not re-estimated). No source row or raw score table redistributed.
Requires Python 3.12, NumPy 2.2.6, PyArrow 20.0.0 for the pinned tested environment.
"""
from pathlib import Path
import csv,gzip,io,json,hashlib,math,statistics as st,collections,sys,unicodedata,datetime as dt
import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq
ROOT=Path(__file__).resolve().parents[2];OUT=Path(__file__).resolve().parent
ZIP=Path(sys.argv[1]);sha=lambda b:hashlib.sha256(b).hexdigest()
import zipfile
assert np.__version__=='2.2.6' and pa.__version__=='20.0.0'
audit=json.loads((ROOT/'data/collection_22/quality_source_audit.json').read_text())
assert sha(ZIP.read_bytes())==audit['archive']['sha256']
Z=zipfile.ZipFile(ZIP)
hashes={}
def member(n):
 b=Z.read('bundle/'+n);hashes[n]=sha(b);return b
def zcsv(n):return list(csv.DictReader(io.StringIO(member(n).decode())))
P=pq.read_table(io.BytesIO(member('data/panel/panel.parquet'))).to_pylist()
S=pq.read_table(io.BytesIO(member('data/panel/benchmark_scores.parquet'))).to_pylist()
C=zcsv('data/panel/model_crosswalk.csv');DEV=zcsv('data/panel/model_developer.csv')
assert len(P)==21791 and len(S)==5067 and len(C)==1350
observed=sum(x['price_flag']=='observed' for x in P)
assert observed==21028
inputs={}
def read(n):
 p=ROOT/n;b=p.read_bytes();inputs[n]=sha(b)
 if n.endswith('.gz'):b=gzip.decompress(b)
 return list(csv.DictReader(io.StringIO(b.decode('utf-8-sig'))))
def write(n,r):
 assert r
 s=io.StringIO(newline='');w=csv.DictWriter(s,list(r[0]),lineterminator='\n');w.writeheader();w.writerows(r);b=s.getvalue().encode()
 if n.endswith('.gz'):b=gzip.compress(b,mtime=0)
 (OUT/n).write_bytes(b);return {'file':n,'rows':len(r),'bytes':len(b),'sha256':sha(b)}
def fmt(v):return round(float(v),10) if isinstance(v,(float,np.floating)) else v
def clean(r):return {k:fmt(v) for k,v in r.items()}
def norm(s):return ' '.join(unicodedata.normalize('NFKC',s or '').casefold().split())
def org(s):
 a=norm(s)
 # Explicit normalized organization equivalences used in this integration; no fuzzy
 # model identity, no automatic split of multi-institution affiliations.
 return {'google deepmind':'google','deepmind':'google','meta ai':'meta','alibaba':'qwen','moonshot':'moonshot ai','nvidia':'nvidia','xiaomi corp':'xiaomi','lg ai research':'lg ai research'}.get(a,a)
dmap=collections.defaultdict(set)
for r in DEV:dmap[r['model_id']].add(r['developer'])
def quality_map(flag_policy):
 m=collections.defaultdict(set)
 for r in C:
  if r['tier']!='1' or r['method']!='exact_normalised' or r['panel_priced']!='True' or r['effort_variant_corrected']!='False' or not all(r[k] for k in ('theta_model_id','panel_model_id','theta','se_theta','n_benchmarks_scored')):continue
  if flag_policy=='unflagged' and r['flags']:continue
  theta,se,n=float(r['theta']),float(r['se_theta']),int(r['n_benchmarks_scored'])
  if not all(map(math.isfinite,(theta,se))) or se<0 or n<1:continue
  m[r['panel_model_id'],r['panel_reasoning_effort']].add((r['theta_model_id'],theta,se,n))
 return {k:next(iter(v)) for k,v in m.items() if len(v)==1},sum(len(v)>1 for v in m.values())
def positive(p):
 return p is not None and math.isfinite(p) and p>0
def panel_selection(flag_policy,nmin,aggregator=False):
 qmap,ambiguity=quality_map(flag_policy)
 stages=collections.Counter();groups=collections.defaultdict(list)
 for x in P:
  if not ('2025-01'<=x['month']<='2026-07'):continue
  stages['within_period']+=1
  if x['price_flag']!='observed' or x['channel_role']!='primary' or x['channel']!='first_party' or x['reasoning_effort']!='default' or x['deprecated'] is True or x['free_tier'] is True or not all(positive(x[k]) for k in ('price_input_per_mtok','price_output_per_mtok')):continue
  if not aggregator and x['provider']=='artificial_analysis':continue
  stages['eligible_price_rows']+=1
  q=qmap.get((x['model_id'],x['reasoning_effort']))
  if q is None or q[3]<nmin:continue
  stages['quality_mapped_rows']+=1
  groups[(x['month'],x['provider'],q[0])].append((x,q))
 out=[]
 for (month,provider,mid),v in sorted(groups.items()):
  # Same canonical quality ID, provider, month; collapse only identical price and
  # quality pairs. Do not choose a convenient source when values conflict.
  vals={(x['price_input_per_mtok'],x['price_output_per_mtok'],q[1],q[2],q[3]) for x,q in v}
  if len(vals)!=1:
   stages['conflicting_canonical_groups_excluded']+=1;continue
  pin,pout,th,se,n=next(iter(vals))
  out.append({'month':month,'provider':provider,'theta_model_id':mid,'price_in':pin,'price_out':pout,'theta':th,'se_theta':se,'n_bench':n,'panel_model_ids':sorted({x['model_id'] for x,q in v})})
  stages['collapsed_redundant_rows']+=len(v)-1
 stages['canonical_observations']=len(out);stages['ambiguous_crosswalk_keys_excluded']=ambiguity
 return out,dict(stages)
base,base_counts=panel_selection('unflagged',3)
assert len(base)==461
months=[f'{y}-{m:02}' for y in (2025,2026) for m in range(1,13) if f'{y}-{m:02}'<='2026-07']
assert len(months)==19
# Recompute common convex-range support; sparse ranges are not proof of density overlap.
bym=collections.defaultdict(list)
for x in base:bym[x['month']].append(x['theta'])
lower=max(min(v) for v in bym.values());upper=min(max(v) for v in bym.values())
assert lower<=upper
# Independent one-benchmark diagnostic, not author theta fit. No fuzzy mapping,
# ignore conflicting duplicate scores; retrospective published aggregates only.
scores=collections.defaultdict(set)
for x in S:
 if x['benchmark_id']=='gpqa_diamond' and x['score'] is not None and math.isfinite(x['score']) and 0<=x['score']<=1:
  scores[x['model_id']].add(float(x['score']))
gpqa={k:next(iter(v)) for k,v in scores.items() if len(v)==1}
gpqa_rows=[{**r,'gpqa_score':gpqa[r['theta_model_id']]} for r in base if r['theta_model_id'] in gpqa]
variants=[('strict_theta_3',base,'theta',.75,0),('strict_theta_5',panel_selection('unflagged',5)[0],'theta',.75,0),('allow_author_flagged_tier1',panel_selection('allow_flags',3)[0],'theta',.75,0),('include_aggregator_sensitivity',panel_selection('unflagged',3,True)[0],'theta',.75,0),('strict_theta_minus_se',base,'theta',.75,-1),('strict_theta_plus_se',base,'theta',.75,1),('strict_output_only',base,'theta',0.,0),('strict_input_only',base,'theta',1.,0),('strict_common_theta_range',[r for r in base if lower<=r['theta']<=upper],'theta',.75,0),('strict_gpqa_score',gpqa_rows,'gpqa_score',.75,0)]
# CP23 month-end index values (same calendar label only). Not same observation population.
lt={}
for r in read('data/collection_23/catalog_decomposition.csv.gz'):
 if r['frequency']=='monthly_end' and float(r['input_share'])==.75:lt[r['catalog_date'][:7]]=r
E=read('data/collection_21/harmonized_event_register.csv.gz')
em=collections.defaultdict(list)
for r in E:
 if r['broad_role']!='out_of_scope':em[r['event_date'][:7]].append(r)
def fit(name,rows,qfield,alpha,offset):
 # One row per exact canonical model/provider/month. OLS equal row weights.
 # log tariff ~ intercept + month FE + provider FE + supplied quality.
 # This estimates one simple descriptive hedonic, NOT the source paper model.
 mo=sorted({r['month'] for r in rows});pr=sorted({r['provider'] for r in rows})
 if mo!=months or len(pr)<2:return [],{'specification':name,'n':len(rows),'status':'missing_full_month_or_provider_support','months':len(mo)}
 X=[];Y=[];qm=[]
 for r in rows:
  q=r[qfield]+offset*r['se_theta'] if qfield=='theta' else r[qfield]
  X.append([1.,q]+[float(r['month']==m) for m in mo[1:]]+[float(r['provider']==p) for p in pr[1:]])
  Y.append(math.log(alpha*r['price_in']+(1-alpha)*r['price_out']));qm.append(q)
 X=np.asarray(X,dtype=np.float64);Y=np.asarray(Y,dtype=np.float64)
 beta,resid,rank,sv=np.linalg.lstsq(X,Y,rcond=None)
 if rank!=X.shape[1]:return [],{'specification':name,'n':len(rows),'status':'rank_deficient','rank':int(rank),'columns':X.shape[1]}
 pred=X@beta;assert np.all(np.isfinite(beta))
 # Normal-equation check in double precision. Numerical, not statistical validation.
 normal=float(np.max(np.abs(X.T@(Y-pred))))
 assert normal<1e-8*max(1,len(rows))
 mo_y=collections.defaultdict(list);mo_q=collections.defaultdict(list);mo_rows=collections.defaultdict(list)
 for r,y,q in zip(rows,Y,qm):mo_y[r['month']].append(float(y));mo_q[r['month']].append(q);mo_rows[r['month']].append(r)
 out=[]
 for i,m in enumerate(mo):
  delta=0. if i==0 else float(beta[i+1])
  curr=mo_rows[m];event=em[m];counts=collections.Counter(r['broad_role'] for r in event)
  l=lt[m];lb=lt[mo[0]]
  out.append(clean({'specification':name,'month':m,'input_share':alpha,'quality_covariate':qfield,'n_canonical_observations':len(curr),'n_quality_models':len({r['theta_model_id'] for r in curr}),'n_provider_labels':len({r['provider'] for r in curr}),'quality_min':min(mo_q[m]),'quality_max':max(mo_q[m]),'quality_median':st.median(mo_q[m]),'quality_adjusted_index_base100':100*math.exp(delta),'unadjusted_geomean_index_same_sample':100*math.exp(st.fmean(mo_y[m])-st.fmean(mo_y[mo[0]])),'litellm_matched_index_rebased_75':100*float(l['matched_provider_index'])/float(lb['matched_provider_index']),'litellm_all_provider_index_rebased_75':100*float(l['all_provider_index'])/float(lb['all_provider_index']),'open_weight_records':counts['open_weight_release'],'closed_candidate_records':counts['closed_service_candidate'],'open_family_service_records':counts['open_family_service'],'other_market_records':counts['other_market']}))
 return out,clean({'specification':name,'status':'estimated_descriptive','n':len(rows),'models':len({r['theta_model_id'] for r in rows}),'providers':len(pr),'months':len(mo),'rank':int(rank),'columns':int(X.shape[1]),'theta_or_score_coefficient':float(beta[1]),'condition_number':float(sv[0]/sv[-1]),'normal_equation_max_abs':normal,'residual_rmse_log_price':float(np.sqrt(np.mean((Y-pred)**2))),'last_adjusted_index':out[-1]['quality_adjusted_index_base100'],'last_unadjusted_index_same_sample':out[-1]['unadjusted_geomean_index_same_sample'],'min_month_rows':min(map(len,mo_rows.values())),'max_month_rows':max(map(len,mo_rows.values()))})
out=[];fits=[]
for name,rows,qfield,alpha,offset in variants:
 a,b=fit(name,rows,qfield,alpha,offset);out+=a;fits.append(b)
assert fits[0]['status']=='estimated_descriptive'
# Price-source reconciliation has two levels. Literal IDs are intentionally not
# silently normalized. A separate candidate join removes only the exact serving
# provider namespace (external provider_ prefix, LiteLLM provider/ prefix).
L={}
for label in ('2024','2025','2026_H1','2026_H2'):
 for x in read(f'data/collection_03/litellm_monthly_prices_{label}.csv.gz'):
  if x['price_status']=='positive_listed':
   k=(x['month'],x['provider'],x['model_key']);assert k not in L;L[k]=x
LN=collections.defaultdict(list)
for (month,provider,key),x in L.items():
 suffix=key.removeprefix(provider+'/')
 LN[(month,provider,suffix)].append(x)
checks=[];matched_canon=set();mismatches=0;match_price=0;ambiguous=0;literal_matches=0
for r in base:
 literal=[L[(r['month'],r['provider'],key)] for key in r['panel_model_ids'] if (r['month'],r['provider'],key) in L]
 literal_matches+=bool(literal)
 hits={}
 for key in r['panel_model_ids']:
  if not key.startswith(r['provider']+'_'):continue
  suffix=key.removeprefix(r['provider']+'_')
  for x in LN[(r['month'],r['provider'],suffix)]:hits[x['model_key']]=x
 if not hits:continue
 if len(hits)!=1:ambiguous+=1;continue
 x=next(iter(hits.values()));pin=float(x['input_usd_per_million_tokens']);pout=float(x['output_usd_per_million_tokens'])
 ok=math.isclose(pin,r['price_in'],abs_tol=1e-9,rel_tol=1e-9) and math.isclose(pout,r['price_out'],abs_tol=1e-9,rel_tol=1e-9)
 checks.append({'month':r['month'],'provider':r['provider'],'quality_model_id':r['theta_model_id'],'external_panel_model_ids':';'.join(r['panel_model_ids']),'litellm_model_key':x['model_key'],'same_two_sided_tariff':ok,'match_basis':'same serving label, month, unique exact suffix after provider namespace removal; candidate not validated endpoint identity'})
 matched_canon.add(r['theta_model_id']);match_price+=int(ok);mismatches+=int(not ok)
endpoint_summary=[]
for p in sorted({x['provider'] for x in checks}):
 a=[x for x in checks if x['provider']==p]
 endpoint_summary.append({'provider':p,'namespace_candidate_matches':len(a),'equal_two_sided_tariffs':sum(x['same_two_sided_tariff'] for x in a),'different_two_sided_tariffs':sum(not x['same_two_sided_tariff'] for x in a),'unique_quality_models':len({x['quality_model_id'] for x in a})})
assert checks and literal_matches==0
# Event/quality namespace bridge via exact name and normalized organization.
# Candidate references from source-reviewed records are context, NOT exact events.
candidate=read('data/collection_06/epoch_candidate_ledger.csv.gz')
cm={r['source_row']:r for r in candidate}
scored_models=collections.defaultdict(set)
for r in S:
 if r['score'] is not None and math.isfinite(r['score']):scored_models[r['model_id']].add(r['benchmark_id'])
known_models=set(scored_models)|{r['theta_model_id'] for r in base}
name_map=collections.defaultdict(set)
for mid in known_models:
 for dev in dmap[mid]:name_map[(norm(mid),org(dev))].add(mid)
event_ids={r['event_id'] for r in E};byid={r['event_id']:r for r in E}
ctx=collections.defaultdict(set)
for name,col in [('data/collection_10/reviewed_event_evidence.csv','source_row_ids'),('data/collection_13/reviewed_event_evidence.csv','source_row_ids'),('data/collection_16/alternate_source_evidence.csv','candidate_ids'),('data/collection_18/reviewed_service_events.csv','candidate_context_ids'),('data/collection_20/additional_service_review.csv','candidate_context_ids')]:
 for r in read(name):
  if r['event_id'] not in event_ids:continue
  for i in filter(None,r[col].split(';')):
   assert i in cm;ctx[r['event_id']].add(i)
quality_months=collections.defaultdict(set)
for r in base:quality_months[r['theta_model_id']].add(r['month'])
bridge=[]
for e in E:
 found=name_map[(norm(e['model_family']),org(e['organization']))]
 if len(found)==1:
  mid=next(iter(found));bridge.append({'event_id':e['event_id'],'event_date':e['event_date'],'event_role':e['broad_role'],'candidate_id':'','quality_model_id':mid,'join_basis':'exact_event_name_and_developer','identity_limit':'same reported name; revision/effective tariff timing not independently certified','source_benchmarks_scored':len(scored_models[mid]),'quality_priced_months':len(quality_months[mid]),'first_quality_price_month':min(quality_months[mid],default=''),'last_quality_price_month':max(quality_months[mid],default=''),'event_month_in_quality_price_sample':e['event_date'][:7] in quality_months[mid],'has_namespace_litellm_price_candidate':mid in matched_canon})
 for i in sorted(ctx[e['event_id']],key=int):
  c=cm[i];found=name_map[(norm(c['model']),org(c['organization']))]
  if len(found)!=1:continue
  mid=next(iter(found))
  # Also require candidate developer consistent with event developer; no unrelated
  # family contexts assigned to other organizations.
  if org(c['organization'])!=org(e['organization']):continue
  bridge.append({'event_id':e['event_id'],'event_date':e['event_date'],'event_role':e['broad_role'],'candidate_id':i,'quality_model_id':mid,'join_basis':'reviewed_family_context_candidate_exact_name_developer','identity_limit':'contextual candidate, not proof of exact event variant or access day','source_benchmarks_scored':len(scored_models[mid]),'quality_priced_months':len(quality_months[mid]),'first_quality_price_month':min(quality_months[mid],default=''),'last_quality_price_month':max(quality_months[mid],default=''),'event_month_in_quality_price_sample':e['event_date'][:7] in quality_months[mid],'has_namespace_litellm_price_candidate':mid in matched_canon})
assert bridge
# Attach only independently estimated monthly quality index as a distinct series
# to corrected monthly GPU observations, never substitute for the matched-token
# index or join weekly windows to month-level quality numbers.
qbase={r['month']:r for r in out if r['specification']=='strict_theta_3'}
monthly=[]
for r in read('data/collection_23/source_period_panel.csv.gz'):
 if r['frequency']!='monthly':continue
 m=r['period_start'][:7]
 if m not in qbase:continue
 q=qbase[m]
 monthly.append({'month':m,'gpu_source':r['gpu_source'],'gpu_regime':r['gpu_regime'],'gpu_value':r['gpu_value'],'gpu_unit':r['gpu_unit'],'gpu_time_basis':r['gpu_time_basis'],'token_catalog_date':r['token_catalog_date'],'litellm_matched_rebased_75':q['litellm_matched_index_rebased_75'],'litellm_all_provider_rebased_75':q['litellm_all_provider_index_rebased_75'],'zhu_source_own_hedonic_index':q['quality_adjusted_index_base100'],'zhu_source_unadjusted_index':q['unadjusted_geomean_index_same_sample'],'quality_sample_n':q['n_canonical_observations'],'open_weight_records':q['open_weight_records'],'closed_candidate_records':q['closed_candidate_records'],'other_market_records':q['other_market_records'],'alignment':'calendar month only; quality estimated retrospectively on different sample; not synchronous'})
outputs=[write('quality_index_monthly.csv.gz',out),write('quality_event_context_crosswalk.csv',bridge),write('monthly_quality_gpu_panel.csv.gz',monthly)]
outputs+= [write('quality_price_source_overlap.csv',endpoint_summary),write('quality_price_namespace_candidates.csv.gz',checks)]
m={'source_doi':'10.5281/zenodo.23860929','source_zip_sha256':audit['archive']['sha256'],'source_member_hashes':hashes,'source_table_rows':{'price_panel':len(P),'observed_flag':observed,'gap_flag':len(P)-observed,'benchmark_table':len(S),'crosswalk':len(C),'developer_map':len(DEV)},'source_card_observed_headline':21024,'headline_difference_not_reconciled':observed-21024,'strict_selection_counts':base_counts,'strict_theta_range_intersection':[lower,upper],'fit_results':fits,'quality_price_overlap':{'literal_id_provider_month_matches':literal_matches,'namespace_candidate_rows':len(checks),'equal_two_sided_tariffs':match_price,'different_two_sided_tariffs':mismatches,'ambiguous_matches_excluded':ambiguous,'unique_quality_models':len(matched_canon)},'event_context_bridge':{'rows':len(bridge),'unique_events':len({x['event_id'] for x in bridge}),'exact_event_name_events':len({x['event_id'] for x in bridge if x['join_basis']=='exact_event_name_and_developer'}),'context_candidate_events':len({x['event_id'] for x in bridge if x['candidate_id']}),'unique_quality_models':len({x['quality_model_id'] for x in bridge}),'event_month_price_support_events':len({x['event_id'] for x in bridge if x['event_month_in_quality_price_sample']}),'events_with_core_quality_price_months':len({x['event_id'] for x in bridge if x['quality_priced_months']>0}),'events_with_namespace_litellm_price_candidate':len({x['event_id'] for x in bridge if x['has_namespace_litellm_price_candidate']})},'monthly_gpu_quality_rows':len(monthly),'runtime':{'python':sys.version.split()[0],'numpy':np.__version__,'pyarrow':pa.__version__,'float':'float64 CPU least squares, NumPy default rcond','source_code_executed':False},'input_hashes':inputs,'outputs':outputs,'limits':'Independent simple log-price hedonic uses author-supplied retrospective estimated capability theta (not reproduced), exact unflagged author Tier1 default effort, >=3 scored benchmarks, positive primary first_party non-aggregator rows; canonical model/provider/month conflict exclusion. Sparse early months, nonrandom coverage, omitted attributes, alias and date uncertainty. Quality support range is only min-max, not distributional overlap. +/-SE shifts are deterministic sensitivity, not confidence intervals or posterior draws. GPQA source score diagnostic, not independent benchmark execution. Literal price IDs do not match; namespace-only joins are candidates, not validated endpoint identity, and price equality is not proof. Calendar month alignment to own GPU/token panel is aggregate cross-source comparison; no causal effect, no task-cost claim. Source compilation license CC BY 4.0 with upstream limitations; only derived aggregate results and match metadata published.'}
(OUT/'quality_integration_manifest.json').write_text(json.dumps(m,indent=2)+'\n')
print('selection',base_counts,'support',m['strict_theta_range_intersection'])
print('source overlap',m['quality_price_overlap'],'bridge',m['event_context_bridge'],'monthly rows',len(monthly))
for x in fits:print(x)
