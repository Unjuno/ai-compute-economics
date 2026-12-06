"""Build separately reviewed event ledger from pinned source receipts (no web requests).
Source-reported availability is not independently verified first access.
The reviewed selection is purposive; the original 55 events are not overwritten.
"""
from pathlib import Path
import csv,gzip,json,hashlib,io,datetime as dt,collections
ROOT=Path(__file__).resolve().parents[2]; OUT=Path(__file__).resolve().parent
def read(name):
 p=ROOT/name
 with (gzip.open(p,'rt',encoding='utf-8') if p.suffix=='.gz' else p.open(encoding='utf-8',newline='')) as f:return list(csv.DictReader(f))
def sha(b):return hashlib.sha256(b).hexdigest()
R={r['source_url']:r for r in read('data/collection_09/announcement_page_receipts.csv.gz')}
A=read('data/collection_09/announcement_model_associations.csv.gz')
C={r['source_url']:r for r in read('data/collection_07/card_receipts.csv.gz')}
V=read('data/collection_07/reviewed_date_evidence.csv')
# Each record was reviewed against the text of its cached official page/model card.
# Date basis is explicit: page date, dated later weight update, or model-card release label.
# No "first-ever weight upload" claim is made. New same-day families may overlap older events.
OPEN=[
('cohere-aya-expanse','Cohere','Aya Expanse 8B/32B','2024-10-24','https://cohere.com/blog/aya-expanse-connecting-our-world','page_date','', 'Announces both sizes with downloadable weights on Kaggle and Hugging Face.','license_terms_not_rechecked'),
('cohere-aya-vision','Cohere','Aya Vision 8B/32B','2025-03-04','https://cohere.com/blog/aya-vision','visible_date_metadata_conflict','', 'Visible article date March 4; metadata March 3. Announces both sizes as open weights on Kaggle and Hugging Face; test both dates.','license_terms_not_rechecked'),
('mistral-codestral-mamba','Mistral AI','Codestral Mamba','2024-07-16','https://mistral.ai/news/codestral-mamba/','page_date','', 'Raw checkpoint downloadable via Hugging Face; also on La Plateforme.','Apache-2.0'),
('mistral-mathstral','Mistral AI','Mathstral','2024-07-16','https://mistral.ai/news/mathstral','page_date','', 'Weights hosted on Hugging Face; announcement describes inference and fine-tuning.','license_terms_not_rechecked'),
('mistral-large2','Mistral AI','Mistral Large 2','2024-07-24','https://mistral.ai/news/mistral-large-2407/','page_date','', 'Instruction model weights hosted on Hugging Face; commercial self-deployment requires separate terms.','Mistral Research License'),
('mistral-pixtral-large','Mistral AI','Pixtral Large','2024-11-18','https://mistral.ai/news/pixtral-large/','page_date','', 'Announcement identifies downloadable 124B weights; research and commercial licenses differ.','Mistral Research License / commercial'),
('mistral-large4-open-revision','Mistral AI','Mistral Large 4 (improved open-weight release)','2026-10-29','https://mistral.ai/news/mistral-large-4-oss/','page_date','2026-10-06','Later page announces release of improved model weights; earlier Oct 6 announcement is not the same date or necessarily identical revision.','Mistral Ecosystem Open-Weight license (modified MIT)'),
('qwen25-math','Qwen','Qwen2.5-Math family','2024-09-19','https://qwenlm.github.io/blog/qwen2.5-math/','page_date','', 'Announcement explicitly open-sources base and instruction-tuned math variants. Same day as existing Qwen2.5 family event; cluster for market analysis.','variant_license_terms_not_rechecked'),
('google-diffusiongemma','Google','DiffusionGemma 26B-A4B','2026-06-10','https://blog.google/innovation-and-ai/technology/developers-tools/diffusion-gemma-faster-text-generation/','page_date','', 'Experimental weights downloadable immediately through Hugging Face.','Apache-2.0'),
('google-gemma3-270m','Google','Gemma 3 270M','2025-08-14','https://developers.googleblog.com/en/introducing-gemma-3-270m/','page_date','', 'Announces pretrained and instruction-tuned downloads through Hugging Face and other hubs.','license_terms_not_rechecked'),
('google-paligemma2-mix','Google','PaliGemma 2 mix','2025-02-19','https://developers.googleblog.com/en/introducing-paligemma-2-mix/','page_date','', 'Mix model weights available for download through Kaggle and Hugging Face.','license_terms_not_rechecked'),
('nvidia-nemotron-super15','NVIDIA','Llama Nemotron Super 49B v1.5','2025-07-29','https://developer.nvidia.com/blog/build-more-accurate-and-efficient-ai-agents-with-the-new-nvidia-llama-nemotron-super-v1-5/','page_date','', 'Developer post directs readers to downloadable model checkpoint and hosted demo.','license_terms_not_rechecked'),
('nvidia-nemotron3-super','NVIDIA','Nemotron 3 Super','2026-03-11','https://developer.nvidia.com/blog/introducing-nemotron-3-super-an-open-hybrid-mamba-transformer-moe-for-agentic-reasoning/','page_date','', 'Developer post states open weights and download instructions for private deployment.','license_terms_not_rechecked'),
('meta-muse-glimmer','Meta','Muse Glimmer','2026-08-10','https://research.meta.ai/blog/introducing-muse-glimmer-open-agentic-model','page_date','', 'Announces same-day weight release through Hugging Face.','Apache-2.0'),
('meta-muse-spark-open','Meta','Muse Spark Open','2026-10-15','https://research.meta.ai/blog/muse-spark-open','page_date','', 'Announces weights released and available for download through multiple model hubs.','license_terms_not_rechecked'),
('tml-inkling','Thinking Machines','Inkling','2026-07-15','https://thinkingmachines.ai/news/introducing-inkling/','page_date','', 'Announces full Inkling checkpoint available on Hugging Face; Inkling-Small initially described as preview and excluded from this event.','license_terms_not_rechecked'),
('tml-inkling2-small-weights','Thinking Machines','Inkling 2 Small','2026-11-12','https://thinkingmachines.ai/news/inkling-2-small/','dated_weight_update','2026-11-05', 'November 12 update explicitly states weights now downloadable; November 5 initial announcement describes closed weights through Tinker.','license_terms_not_rechecked'),
('tml-inkling2-mini','Thinking Machines','Inkling 2 Mini','2026-11-20','https://thinkingmachines.ai/news/inkling-2-mini/','page_date','', 'Announces open weights and Tinker inference/customization availability.','license_terms_not_rechecked'),
('ibm-granite4','IBM','Granite 4.0 H family','2025-10-02',"https://www.ibm.com/new/announcements/ibm-granite-4-0-hyper-efficient-high-performance-hybrid-models#:~:text=We're%20launching%20Granite%204",'page_date','', 'Announcement describes open-sourced offerings and model checkpoints available on Hugging Face.','Apache-2.0'),
('minimax-m2','MiniMax','MiniMax M2','2025-10-27','https://www.minimax.io/news/minimax-m2','page_date','', 'Announcement explicitly reports open-sourcing complete model weights on Hugging Face.','license_terms_not_rechecked')
]
API=[
('amazon-nova','Amazon','Nova Micro/Lite/Pro','2024-12-03','https://aws.amazon.com/es/blogs/aws/introducing-amazon-nova-frontier-intelligence-and-industry-leading-price-performance/','api_available','Bedrock availability; group language models, exclude image/video generators.'),
('anthropic-sonnet35-oct','Anthropic','Claude 3.5 Sonnet (October update)','2024-10-22','https://www.anthropic.com/news/3-5-models-and-computer-use','api_available','Upgraded Sonnet available; Haiku 3.5 announced for later release and excluded from this availability event.'),
('anthropic-sonnet37','Anthropic','Claude 3.7 Sonnet','2025-02-24','https://www.anthropic.com/news/claude-3-7-sonnet','api_available','Available through developer platform, Bedrock and Vertex AI.'),
('anthropic-claude4','Anthropic','Claude Opus 4 / Sonnet 4','2025-05-22','https://www.anthropic.com/news/claude-4','api_available','Both models available through API; grouped as one source announcement.'),
('anthropic-opus41','Anthropic','Claude Opus 4.1','2025-08-05','https://www.anthropic.com/news/claude-opus-4-1','api_available','Reports API and cloud availability.'),
('anthropic-sonnet45','Anthropic','Claude Sonnet 4.5','2025-09-29','https://www.anthropic.com/news/claude-sonnet-4-5','api_available','Provides developer API model ID.'),
('anthropic-haiku45','Anthropic','Claude Haiku 4.5','2025-10-15','https://www.anthropic.com/news/claude-haiku-4-5','api_available','Reports API availability and pricing.'),
('anthropic-opus45','Anthropic','Claude Opus 4.5','2025-11-24','https://www.anthropic.com/news/claude-opus-4-5','api_available','Reports same-day API availability.'),
('anthropic-opus46','Anthropic','Claude Opus 4.6','2026-02-05','https://www.anthropic.com/news/claude-opus-4-6','api_available','Reports same-day API and cloud availability.'),
('anthropic-sonnet46','Anthropic','Claude Sonnet 4.6','2026-02-17','https://www.anthropic.com/news/claude-sonnet-4-6','api_available','Reports API availability and model ID.'),
('anthropic-opus47','Anthropic','Claude Opus 4.7','2026-04-16','https://www.anthropic.com/news/claude-opus-4-7','api_available','Reports same-day API availability.'),
('anthropic-opus48','Anthropic','Claude Opus 4.8','2026-05-28','https://www.anthropic.com/news/claude-opus-4-8','api_available','Reports availability and API model ID.'),
('anthropic-fable5','Anthropic','Claude Fable 5','2026-06-09','https://www.anthropic.com/news/claude-fable-5-mythos-5','api_available_interrupted','Fable 5 API available initially; subsequent page updates report suspension/redeployment. Mythos access is separate, not assumed public.'),
('anthropic-sonnet5','Anthropic','Claude Sonnet 5','2026-06-30','https://www.anthropic.com/news/claude-sonnet-5','api_available','Developer API model ID and pricing published.'),
('anthropic-opus5','Anthropic','Claude Opus 5','2026-07-24','https://www.anthropic.com/news/claude-opus-5','api_available','Reports availability across platforms and API model ID.'),
('google-gemini31-pro','Google','Gemini 3.1 Pro','2026-02-19','https://blog.google/innovation-and-ai/models-and-research/gemini-models/gemini-3-1-pro/','api_preview','Developer preview via Gemini API; not GA.'),
('google-gemini31-flash-lite','Google','Gemini 3.1 Flash-Lite','2026-03-03','https://blog.google/innovation-and-ai/models-and-research/gemini-models/gemini-3-1-flash-lite/','api_preview','Rolling developer preview; not GA.'),
('google-gemini36-flash','Google','Gemini 3.6 Flash / 3.5 Flash-Lite','2026-07-21','https://blog.google/innovation-and-ai/models-and-research/gemini-models/gemini-3-6-flash-3-5-flash-lite-3-5-flash-cyber/','api_available','Both language models available via Gemini API; future limited-access Cyber variant excluded.'),
('google-gemini3-deep-think','Google','Gemini 3 Deep Think','2026-02-12','https://blog.google/innovation-and-ai/models-and-research/gemini-models/gemini-3-deep-think/','api_limited_access','API early-access program for selected researchers/enterprises; not public GA.'),
('tml-inkling2-small-hosted','Thinking Machines','Inkling 2 Small (initial hosted access)','2026-11-05','https://thinkingmachines.ai/news/inkling-2-small/','hosted_closed_weights','Initial Tinker availability with closed weights; distinct from November 12 weight availability.')
]
def page_record(id,org,model,date,u,kind,basis,prior,note,license):
 r=R[u];assert r['status']=='200' and r['raw_sha256']
 a=[x for x in A if x['source_url']==u]
 dates=sorted({d for x in a for d in json.loads(x['published_metadata_dates_json'])})
 assert len(dates)==1
 if basis=='page_date':assert date==dates[0]
 elif basis=='dated_weight_update':assert prior==dates[0] and date>prior
 elif basis=='visible_date_metadata_conflict':assert abs((dt.date.fromisoformat(date)-dt.date.fromisoformat(dates[0])).days)==1
 else:raise ValueError(basis)
 return {'event_id':id,'organization':org,'model_family':model,'event_date':date,'event_kind':kind,'date_basis':basis,'page_published_metadata_date':dates[0],'earlier_announcement_date':prior,'source_url':u,'source_sha256':r['raw_sha256'],'source_row_ids':';'.join(sorted({x['source_row'] for x in a},key=int)),'availability_evidence_summary':note,'license_note':license,'review_status':'source_reported_availability_reviewed'}
rows=[page_record(id,org,model,date,u,'open_weights_available',basis,prior,note,lic) for id,org,model,date,u,basis,prior,note,lic in OPEN]
for id,org,model,date,u,kind,note in API:
 rows.append(page_record(id,org,model,date,u,kind,'page_date','',note,'not_weight_license_claim'))
# Model-card review from collection 07. Use one representative card URL plus a
# second receipt and both candidate source IDs in the linked evidence table.
HA=read('data/collection_06/hf_candidate_associations.csv.gz')
for family,date,prefix in [('Granite 3.1 2B/8B','2024-12-18','ibm-granite/granite-3.1'),('Granite 3.2 2B/8B','2025-02-26','ibm-granite/granite-3.2')]:
 v=[x for x in V if x['repo_id'].startswith(prefix) and x['review_status']=='explicit_model_release_date_in_card'];assert len(v)==2 and all(x['date']==date for x in v)
 v.sort(key=lambda x:x['repo_id']);first=v[0];r=C[first['source_url']]
 ids=sorted({x['source_row'] for x in HA if x['hf_requested_repo_id'] in {y['repo_id'] for y in v}},key=int)
 assert len(ids)==2
 rows.append({'event_id':'ibm-'+family.split()[1].replace('.','-'),'organization':'IBM','model_family':family,'event_date':date,'event_kind':'model_card_reported_release','date_basis':'explicit_model_card_release_date','page_published_metadata_date':'','earlier_announcement_date':'','source_url':first['source_url'],'source_sha256':r['raw_sha256'],'source_row_ids':';'.join(ids),'availability_evidence_summary':'Both pinned developer model cards state the same release date. Current metadata confirms weight-like files; actual historic public-access time not independently verified. See collection 07 for both cards.','license_note':'Apache-2.0 per current cards','review_status':'source_reported_release_date_reviewed'})
rows.sort(key=lambda x:(x['event_date'],x['event_id']))
assert len({r['event_id'] for r in rows})==len(rows)
base=read('data/events/model_releases.csv')+read('data/events/model_releases_expansion_02.csv')
assert len(base)==55
# Existing organization naming may differ; harmonize only exact named aliases.
aliases={'Nvidia':'NVIDIA','Google DeepMind':'Google','DeepMind':'Google','Alibaba':'Qwen','Meta AI':'Meta'}
key=lambda org,date:(aliases.get(org,org),date)
base_days={key(r['organization'],r['announcement_date']) for r in base}
new_open=[r for r in rows if r['event_kind'] in {'open_weights_available','model_card_reported_release'}]
all_days=base_days|{key(r['organization'],r['event_date']) for r in new_open}
for r in rows:
 r['same_org_day_in_base_open_ledger']=key(r['organization'],r['event_date']) in base_days
out=io.StringIO(newline='');w=csv.DictWriter(out,list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)
f=OUT/'reviewed_event_evidence.csv';f.write_bytes(out.getvalue().encode())
m={'reviewed_event_records':len(rows),'source_reported_open_weight_events':sum(r['event_kind']=='open_weights_available' for r in rows),'model_card_reported_release_groups':sum(r['event_kind']=='model_card_reported_release' for r in rows),'api_or_hosted_event_records':len(API),'event_kind_counts':dict(collections.Counter(r['event_kind'] for r in rows)),'prior_open_ledger_records':len(base),'prior_plus_new_open_or_card_records':len(base)+len(new_open),'prior_open_org_days':len(base_days),'combined_open_org_days':len(all_days),'same_org_day_new_open_records':sum(r['same_org_day_in_base_open_ledger'] for r in new_open),'sha256':sha(f.read_bytes()),'limits':'Selection is non-exhaustive and purposive. Events are source-reported, not independent proof of historic first public access. Distinct model-family events can share one org-day; API preview, restricted and interrupted events remain separate. No canonical ledger mutation.'}
(OUT/'manifest.json').write_text(json.dumps(m,indent=2)+'\n')
print(json.dumps(m,indent=2))
