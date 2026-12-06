"""Register targeted primary-source reviews of missing candidates, without duplicating events.
Source review via public web pages; raw bodies not mirrored or claimed to be hashed.
"""
from pathlib import Path
import csv,gzip,io,json,hashlib,collections,datetime as dt
ROOT=Path(__file__).resolve().parents[2]; OUT=Path(__file__).resolve().parent
def read(n):
 p=ROOT/n
 with (gzip.open(p,'rt',encoding='utf-8') if p.suffix=='.gz' else p.open(encoding='utf-8')) as f:return list(csv.DictReader(f))
def digest(b):return hashlib.sha256(b).hexdigest()
def write(name,r):
 s=io.StringIO(newline='');w=csv.DictWriter(s,list(r[0]),lineterminator='\n');w.writeheader();w.writerows(r);b=s.getvalue().encode()
 if name.endswith('.gz'):b=gzip.compress(b,mtime=0)
 (OUT/name).write_bytes(b);return {'file':name,'rows':len(r),'sha256':digest(b)}
# The date refers to the source-stated event, not necessarily the earliest historical
# moment of access. Include related or conflicting sources without treating them as exact identity.
# (id, org, family, source date, event type, disposition, candidate IDs, source URL, note)
REVIEWS=[
('baidu-ernie45-open','Baidu','ERNIE 4.5 family','2025-06-30','open_weights_available','add_open','375;376;377;378;520','https://ernie.baidu.com/blog/posts/ernie4.5/','Official open-source release of ten variants with weights/model hubs. March hosted announcement and June 29 source dates are not substituted for this open-weight announcement.'),
('lg-k-exaone','LG AI Research','K-EXAONE','2025-12-31','open_weights_available','add_open','212','https://github.com/LG-AI-EXAONE/K-EXAONE','Developer release log announces 236B MoE release and links the model. Current license terms not independently reviewed.'),
('lg-exaone45','LG AI Research','EXAONE 4.5','2026-04-09','open_weights_available','add_open','155','https://github.com/LG-AI-EXAONE/EXAONE-4.5','Developer release log explicitly dates the open-weight 33B VLM.'),
('lg-exaone-deep','LG AI Research','EXAONE Deep 2.4B/7.8B/32B','2025-03-18','open_weights_available','add_open','517;518;519','https://github.com/LG-AI-EXAONE/EXAONE-Deep','Release log and local-deployment docs. The March 16 Epoch date is a separate date basis. Do not conflate with unreleased EXAONE 3.5-R entries.'),
('lg-exaone35r-related','LG AI Research','EXAONE 3.5-R','2025-03-18','related_family_evidence','defer_identity','522;523;524','https://github.com/LG-AI-EXAONE/EXAONE-Deep','EXAONE Deep is documented; exact identity with Epoch 3.5-R candidates is not established. Not counted as resolved or as a new event.'),
('lg-exaone35','LG AI Research','EXAONE 3.5 family','2024-12-09','open_weights_available','add_open','655;656;657','https://github.com/LG-AI-EXAONE/K-EXAONE','Official release log lists 2.4B, 7.8B, 32B instruction models.'),
('lg-k-exaone2','LG AI Research','K-EXAONE 2.0','2026-07-31','open_weights_available','add_open','85','https://github.com/LG-AI-EXAONE/K-EXAONE-2.0','Developer release log identifies 750B model.'),
('nvidia-nemotron3-nano','NVIDIA','Nemotron 3 Nano','2025-12-15','open_weights_available','add_open','222','https://research.nvidia.com/labs/nemotron/Nemotron-3/','Research announcement states Nano is released; Super and Ultra scheduled later, not grouped here.'),
('prime-intellect3','Prime Intellect','INTELLECT-3','2025-11-26','open_weights_available','add_open','237','https://www.primeintellect.ai/blog/intellect-3','Developer announces 106B post-trained model with weights and training artifacts open.'),
('cogito-v1-preview','Deep Cogito','Cogito v1 Preview 3B/8B/14B/32B/70B','2025-04-08','open_weights_available','add_open','494','https://www.deepcogito.com/research/cogito-v1-preview?_bhlid=2a3f1da2af1e9e5097d06b8955e2b86bc5f770e6','Developer announces downloadable five model sizes; future larger variants excluded.'),
('reka-flash3','Reka AI','Reka Flash 3 research preview','2025-03-10','open_weights_available','add_open','535','https://reka.ai/news/introducing-reka-flash','Developer announces open-sourcing the 21B research preview. API access tracked separately if needed.'),
('google-gemma2-2b','Google','Gemma 2 2B','2024-07-31','open_weights_available','add_open','865','https://gemma.ai/models/releases/','Official release history distinguishes July 31 2B from June 27 9B/27B; Epoch June 24 is not the 2B release.'),
('google-embeddinggemma','Google','EmbeddingGemma 308M','2025-09-04','embedding_release','defer_scope','314','https://gemma.ai/models/releases/','Release history identifies September 4; embedding model outside chat/completion tariff basket, retain separately.'),
('openai-o1mini-preview','OpenAI','o1-mini (tier 5 API beta)','2024-09-12','api_limited_access','add_api','772','https://openai.com/index/openai-o1-mini-advancing-cost-efficient-reasoning/','Launch to tier 5 API customers; do not classify as unrestricted GA.'),
('openai-gpt5-api','OpenAI','GPT-5 / mini / nano API family','2025-08-07','api_available','add_api','335;336','https://openai.com/index/introducing-gpt-5-for-developers/?trk=article-ssr-frontend-pulse_little-text-block','Official launch post confirms all three sizes in Responses/Chat Completions.'),
('openai-gpt5pro-api','OpenAI','GPT-5 Pro API','2025-10-06','api_available','add_api','280','https://developers.openai.com/api/docs/changelog','October 6 entry states GPT-5 Pro release; Epoch date is October 7.'),
('openai-gpt51-api','OpenAI','GPT-5.1 / Codex / Codex-mini API','2025-11-13','api_available','add_api','250;251;252;253','https://developers.openai.com/api/docs/changelog','November 13 API entries specify GPT-5.1 and both Codex variants. November 12 ChatGPT rollout is not API availability.'),
('anthropic-sonnet35-bedrock','Anthropic','Claude 3.5 Sonnet (June release)','2024-06-20','api_available','add_api','870','https://aws.amazon.com/about-aws/whats-new/2024/06/anthropic-claude-3-5-sonnet-model-bedrock/','AWS GA announcement June 20; Anthropic article currently displays June 21. Use June 20 for documented Bedrock access, June 21 sensitivity.'),
('google-gemini25-deepthink','Google','Gemini 2.5 Deep Think','2025-08-01','hosted_limited_access','add_api','346','https://gemini.google.com/updates','Release log describes early limited access for Ultra subscribers; not API GA.'),
('openai-agent-hosted','OpenAI','ChatGPT agent','2025-07-17','hosted_available','add_api','365','https://help.openai.com/en/articles/11794368-chatgpt-agent-release-notes','Official launch note documents access for Pro/Plus/Team; not an API launch or a separate base-model architecture claim.'),
('xai-grok41-hosted','xAI','Grok 4.1','2025-11-17','hosted_available','add_api','248','https://x.ai/news/grok-4-1?trk=public_profile__posts-text','Public app/web rollout on Nov 17, with silent rollout Nov 1–14. No API launch inferred.'),
('nous-hermes3-405b','Nous Research','Hermes 3 405B','2024-08-24','model_release_index_date','add_open','801','https://nousresearch.com/releases','Developer release index lists model Aug 24 and technical report Aug 14. Use model index date; earliest weight access not independently confirmed.'),
('nous-hermes3-other','Nous Research','Hermes 3 8B/70B','2024-08-14','paper_or_family_context','defer_availability','802;803','https://nousresearch.com/releases','Aug 14 is explicitly a technical-report date, not a dated 8B/70B release record.'),
('gptoss-corroboration','OpenAI','gpt-oss 120B/20B','2025-08-05','open_weights_available','corroborate_existing','338;339','https://openai.com/index/gpt-oss-model-card/','Official dated model card confirms Apache-2.0 weights; existing gpt-oss-20250805 event not duplicated.'),
('gemma3-release-note','Google','Gemma 3 1B/4B/12B/27B','2025-03-10','alternate_release_date','corroborate_existing','530;531;532;533','https://gemma.ai/models/releases/','Official release note March 10 differs from March 12 developer announcement in existing event; retain both for sensitivity.'),
('gemma4-release-note','Google','Gemma 4 31B / 26B A4B','2026-03-31','alternate_release_date','corroborate_existing','161;162','https://gemma.ai/models/releases/','Official release note March 31, existing announcement April 2; different calendar month.'),
('gemma4-12b-release-note','Google','Gemma 4 12B','2026-06-03','open_weights_available','corroborate_existing','118','https://gemma.ai/models/releases/','Release note corroborates existing June 3 announcement; not duplicated.'),
('gemma2-9b27b-release-note','Google','Gemma 2 9B/27B','2024-06-27','open_weights_available','corroborate_existing','863;864','https://gemma.ai/models/releases/','Official release note June 27, separate from later 2B release. Existing event not duplicated.'),
('llama33-corroboration','Meta','Llama 3.3 70B Instruct','2024-12-06','model_card_reported_release','corroborate_existing','658','https://huggingface.co/meta-llama/Llama-3.3-70B-Instruct?local-app=vllm','Official model card explicitly labels December 6; existing event not duplicated.'),
('dots-paper','Rednote','dots.llm1','2025-06-06','paper_submission','defer_availability','374','https://arxiv.org/abs/2506.05767','arXiv v1 submission is June 6, not July 6. Open checkpoints described, but date of weight availability not established by submission alone.')
]
c=read('data/collection_13/candidate_coverage_queue.csv.gz'); by={x['source_row']:x for x in c}; base=read('data/collection_14/aligned_event_register.csv')
rows=[]
for id,org,model,d,k,action,ids,url,note in REVIEWS:
 dt.date.fromisoformat(d); assert all(i in by for i in ids.split(';'))
 rows.append({'event_id':id,'organization':org,'model_family':model,'event_date':d,'event_kind':k,'disposition':action,'candidate_ids':ids,'source_url':url,'evidence_note':note,'reviewed_on':'2026-12-06','raw_body_archived':'False'})
assert len({r['event_id'] for r in rows})==len(rows)
assert not ({x['event_id'] for x in rows if x['disposition'].startswith('add_')} & {x['event_id'] for x in base})
new=[x for x in rows if x['disposition'].startswith('add_')]
# Separate prior full/metadata retrieval from targeted online review. Do not silently
# upgrade historical release certainty or count related model-family evidence as coverage.
review_by=collections.defaultdict(list)
for r in rows:
 for i in r['candidate_ids'].split(';'):review_by[i].append(r)
queue=[]
for r in c:
 matches=review_by[r['source_row']]
 direct=[x for x in matches if x['disposition']!='defer_identity']
 queue.append({**r,'alternate_primary_source_review':bool(direct),'alternate_review_ids':';'.join(x['event_id'] for x in matches),'alternate_dispositions':';'.join(x['disposition'] for x in matches)})
prior={r['source_row'] for r in c if r['primary_retrieval']=='True'}
reviewed={r['source_row'] for r in queue if r['alternate_primary_source_review']}
summary={'candidate_rows':len(c),'prior_retrieved_primary_rows':len(prior),'targeted_alternate_source_review_rows':len(reviewed),'newly_reviewed_previously_unretrieved':len(reviewed-prior),'combined_retrieval_or_online_review_rows':len(prior|reviewed),'remaining_without_retrieval_or_online_review':len(c)-len(prior|reviewed),'review_records':len(rows),'disposition_counts':dict(collections.Counter(r['disposition'] for r in rows)),'baseline_event_counts':dict(collections.Counter(r['cohort'] for r in base)),'added_open_records':sum(r['disposition']=='add_open' for r in rows),'added_api_hosted_records':sum(r['disposition']=='add_api' for r in rows),'tpi_status':{'source_page':'https://tokenpriceindex.com/data','official_weekly_start':'2026-05-15','last_reported_week':'2026-12-04','json_endpoint':'https://tokenpriceindex.com/data/tpi-history.json','endpoint_result':'HTTP 200 text/html; JSON parse failed','response_sha256':'fc322d4718354c9c1083e5ec804457bdb3da33ad42616a65ec26b8cbda4558e9','raw_json_acquired':False},'limits':'Web source reviewed, not raw-byte archival. Dates and family identity uncertain where flagged; no full source text redistributed; legacy register unchanged.'}
summary['outputs']=[write('alternate_source_evidence.csv',rows),write('candidate_review_queue.csv.gz',queue)]
(OUT/'manifest.json').write_text(json.dumps(summary,indent=2)+'\n')
print(json.dumps(summary,indent=2))
