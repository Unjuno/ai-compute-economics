"""Final bounded acquisition audit and additive lifecycle-event supplement.
Do not equate retrieved/context-linked candidate rows to exact verified releases.
Source statements reviewed in public web index 2026-12-07; original CP21 preserved.
"""
import csv,gzip,io,json,hashlib,collections,datetime as dt
from pathlib import Path
OUT=Path(__file__).resolve().parent;ROOT=OUT.parents[1]
sha=lambda b:hashlib.sha256(b).hexdigest();inputs={}
def read(n):
 b=(ROOT/n).read_bytes();inputs[n]=sha(b)
 if n.endswith('.gz'):b=gzip.decompress(b)
 return list(csv.DictReader(io.StringIO(b.decode())))
def write(n,r):
 assert r
 s=io.StringIO(newline='');w=csv.DictWriter(s,list(r[0]),lineterminator='\n');w.writeheader();w.writerows(r);b=s.getvalue().encode()
 if n.endswith('.gz'):b=gzip.compress(b,mtime=0)
 (OUT/n).write_bytes(b);return {'file':n,'rows':len(r),'bytes':len(b),'sha256':sha(b)}
e=read('data/collection_21/harmonized_event_register.csv.gz');assert len(e)==289
# Exact official source statements, not original raw HTML captures. SWE-2.1
# announcement not treated as exact general availability / public weights.
new=[
 {'event_id':'cp33-cognition-swe2-flash','organization':'Cognition','model_family':'SWE-2 Flash','event_date':'2026-11-04','event_stage':'hosted_release','weight_status':'not_public_at_event_explicit','scope':'coding','date_basis':'official_article_date_and_today_availability','source_url':'https://cognition.com/blog/swe-2-flash','broad_role':'closed_service_candidate','core_role':'closed_service_candidate','org_day_cluster':'Cognition|2026-11-04','classification_note':'Official article states Devin Desktop/CLI available that day and weights not publicly shared yet. Later restricted partner program does not imply open weights.'},
 {'event_id':'cp33-zai-glm54','organization':'Z.ai (Zhipu AI)','model_family':'GLM-5.4','event_date':'2026-11-23','event_stage':'hosted_release','weight_status':'closed_candidate','scope':'language_and_coding','date_basis':'official_article_and_zcode_release_date','source_url':'https://z.ai/blog/glm-5.4','broad_role':'closed_service_candidate','core_role':'closed_service_candidate','org_day_cluster':'Z.ai (Zhipu AI)|2026-11-23','classification_note':'Coding Plan and ZCode/chat access; API explicitly coming soon, public weights planned. Epoch API label is not API availability at this date; corroborating https://zcode.z.ai/en/changelog.'},
 {'event_id':'cp33-cognition-swe21','organization':'Cognition','model_family':'SWE-2.1','event_date':'2026-11-24','event_stage':'announcement_or_rollout','weight_status':'weight_status_uncertain','scope':'coding','date_basis':'official_dated_release_article','source_url':'https://cognition.com/blog/swe-2-1','broad_role':'other_market','core_role':'other_market','org_day_cluster':'Cognition|2026-11-24','classification_note':'Dated release/rollout language; exact general service access and public weights at date not independently established. Not promoted to core.'}
]
assert all(set(x)==set(e[0]) for x in new)
assert not {x['event_id'] for x in e}&{x['event_id'] for x in new}
E=sorted(e+new,key=lambda r:(r['event_date'],r['event_id']))
assert len({r['event_id'] for r in E})==292
# Original candidate row identities, not model/family name deduplication.
A=read('data/collection_06/epoch_candidate_ledger.csv.gz')
B={r['source_row']:r for r in read('data/collection_16/candidate_review_queue.csv.gz')}
C={r['source_row']:r for r in read('data/collection_20/access_candidate_context_queue.csv.gz')}
assert len(A)==len(B)==890 and len(C)==284
newmap={'14':'cp33-cognition-swe2-flash','2':'cp33-zai-glm54'}
audit=[]
for r in A:
 k=r['source_row'];b=B[k];c=C.get(k,{})
 assert r['model']==b['model']
 p=b['primary_retrieval']=='True';alt=b['alternate_primary_source_review']=='True';service=c.get('context_reviewed_in_18_or_20')=='True';extra=k in newmap
 date=r['publication_date_epoch']
 audit.append({'source_row':k,'organization':r['organization'],'model':r['model'],'epoch_date':date,'epoch_accessibility':r['accessibility_epoch'],'inside_frozen_price_dates':'2024-06-02'<=date<='2026-11-29','cp16_primary_retrieval':p,'cp16_alternate_review':alt,'cp18_or20_service_family_context':service,'cp33_new_exact_source_context':newmap.get(k,''),'any_tracked_context':p or alt or service or extra,'exact_release_population_verified':False,'scope':'source retrieval or family context is not exact model-revision availability proof'})
# Explicit final public research stopping gates.
gaps=[
 {'item':'GPU actual paid rates','status':'not_identified','evidence':'CP31 direct contract rates 2; CP32 capacity yields 3; CP33 bounded public lease probe 3 deployments all GPU units 0','why':'contract bundles, no matched GPU-specific settlement/actual hours; historical filtered query denied; samples nonrandom','required_new_evidence':'authorized itemized invoice or public complete model-specific lease/settlement/duration and resource allocation'},
 {'item':'GPU quantities and demand/supply','status':'proxy_only','evidence':'CP30 observed marketplace counts and rental states, missing days and source regime split','why':'not market-wide installed stock, workloads or exogenous supply variation','required_new_evidence':'same-market panel of capacity, utilization, workload demand and exogenous variation'},
 {'item':'token effective prices','status':'partially_verified','evidence':'CP29 405/712 context; 307 without; strict fixed revision dated rate sample 1','why':'aliases, source errors, recording delays, billing tiers, absent invoice and usage weights','required_new_evidence':'new historical provider tariff evidence and fixed identity/usage weights'},
 {'item':'model release inventory','status':'bounded_not_exhaustive','evidence':'CP21 plus three CP33 source-reviewed lifecycle events; candidate audit separate','why':'890 Epoch candidates mix paper and availability dates; family context not exact identity; unknown weights/access','required_new_evidence':'explicit dated model revision and access/weight evidence'},
 {'item':'quality-adjusted task cost','status':'not_identified','evidence':'CP23 461-observation quality diagnostic; no strict event-month price matches','why':'benchmark selection, effort, success/retry, token use and payments missing','required_new_evidence':'fixed task and model revision, success, time, token usage and actual cost'},
 {'item':'causal individual model effect','status':'not_identified','evidence':'CP24–30 overlapping events, sensitivity-dependent signs; CP34 evaluates event-level support','why':'shared global shocks, no defensible counterfactual or random/exogenous treatment','required_new_evidence':'credible exposure variation with predeclared comparison, independent quantities and measurement'},
 {'item':'external TPI historical audit','status':'partial','evidence':'CP26 same Friday labels and fixed external cache','why':'historical basket membership and correction booking unresolved','required_new_evidence':'versioned historical constituents and correction ledger'},
]
outputs=[write('supplemental_events.csv',new),write('final_event_register.csv.gz',E),write('candidate_context_audit.csv.gz',audit),write('final_acquisition_gaps.csv',gaps)]
m={'research_cutoff':'2026-12-06 JST; price cutoff 2026-11-29; CP33 source recheck 2026-12-07','prior_event_records':len(e),'additional_events':len(new),'total_events':len(E),'broad_role_counts':dict(collections.Counter(r['broad_role'] for r in E)),'core_role_counts':dict(collections.Counter(r['core_role'] for r in E)),'unique_org_days':len({r['org_day_cluster'] for r in E}),'candidate_rows':len(audit),'candidate_any_tracked_context':sum(r['any_tracked_context'] for r in audit),'candidate_without_tracked_context':sum(not r['any_tracked_context'] for r in audit),'inside_price_cutoff_candidates':sum(r['inside_frozen_price_dates'] for r in audit),'inside_price_cutoff_without_context':sum(r['inside_frozen_price_dates'] and not r['any_tracked_context'] for r in audit),'closed_access_candidate_rows':len(C),'closed_access_any_tracked_context':sum(r['any_tracked_context'] for r in audit if r['source_row'] in C),'input_hashes':inputs,'outputs':outputs,'limits':'Source evidence context only. Not a full model-population audit. CP33 three official indexed article reviews, no new raw article body; access-stage conservative. SWE-2.1 other market. Existing CP24–32 analyses unchanged, CP34 recomputes individual event windows with CP33 register. The 307 unreviewed tariff changes are not silently considered resolved. Stop exploratory acquisition here unless new relevant evidence arises.'}
(OUT/'manifest.json').write_text(json.dumps(m,indent=2)+'\n')
print(json.dumps({k:v for k,v in m.items() if k not in ('input_hashes','outputs')},indent=2))
