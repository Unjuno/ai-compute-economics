"""Freeze reviewed source-reported events, cross-evidence coverage, and unresolved queue.
No causal inference and no automatic promotion from repository dates.
"""
import csv,gzip,io,json,hashlib,datetime as dt,collections
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]; OUT=Path(__file__).resolve().parent
def read(name):
 p=ROOT/name
 with (gzip.open(p,'rt') if p.suffix=='.gz' else p.open()) as f:return list(csv.DictReader(f))
def sha(b):return hashlib.sha256(b).hexdigest()
def write(name,rows):
 s=io.StringIO(newline='');w=csv.DictWriter(s,list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)
 b=s.getvalue().encode()
 if name.endswith('.gz'):b=gzip.compress(b,mtime=0)
 (OUT/name).write_bytes(b);return {'file':name,'rows':len(rows),'sha256':sha(b),'bytes':len(b)}
C=read('data/collection_06/epoch_candidate_ledger.csv.gz')
P=read('data/collection_08/arxiv_model_associations.csv.gz')
H=read('data/collection_06/hf_candidate_associations.csv.gz')
A={n:read(f'data/collection_{n:02d}/announcement_model_associations.csv.gz') for n in (9,11)}
G=read('data/collection_12/github_candidate_associations.csv.gz')
M=read('data/collection_12/github_repo_metadata.csv.gz')
R={r['source_url']:r for r in read('data/collection_11/announcement_page_receipts.csv.gz')}
# Review of page body, visible publication date, and links. 'by' is not a claim
# of first historical access; later author articles cannot prove first date.
PAGE=[
('nvidia-nemotron4-340b','NVIDIA','Nemotron-4 340B','2024-06-14','https://blogs.nvidia.com/blog/nemotron-4-synthetic-data-generation-llm-training/','page_date','open_weights_available','General model family; announcement says NGC and Hugging Face downloads available.','license_not_rechecked'),
('tii-falcon3','TII','Falcon3 family','2024-12-17','https://huggingface.co/blog/falcon3','page_date','open_weights_available','Developer-authored model-family introduction links multiple model repositories; Falcon LLM license.','Falcon LLM license'),
('hf-smollm','Hugging Face','SmolLM family','2024-07-16','https://huggingface.co/blog/smollm','page_date','open_weights_available','Developer post links model collection and reports released Transformers and ONNX checkpoints.','license_not_rechecked'),
('swiss-ai-apertus','Swiss AI Initiative','Apertus 8B/70B','2025-09-02','https://ethz.ch/en/news-and-events/eth-news/news/2025/09/press-release-apertus-a-fully-open-transparent-multilingual-language-model.html','visible_page_date','open_weights_available','ETH Zurich press release date 02.09.2025; describes both models and publicly downloadable weights.','permissive license; exact terms not rechecked'),
('moonshot-kimi-dev','Moonshot AI','Kimi-Dev-72B','2025-06-16','https://moonshotai.github.io/Kimi-Dev/','visible_page_date','open_weights_available','Developer introduction dated June 16 with downloadable model and repository links.','license_not_rechecked'),
('scb-typhoon21','SCB 10X','Typhoon 2.1 Gemma family','2025-05-05','https://opentyphoon.ai/blog/en/typhoon2-1-gemma-release','visible_page_date','open_weights_available','Developer post dated May 5 describes availability through Hugging Face and Ollama; API also offered.','license_not_rechecked'),
('prism-bonsai2','PrismML','Ternary Bonsai 2 2B/4B/9B','2026-10-15','https://prismml.com/news/bonsai-2-family','page_date','open_weights_available','Developer announces three new quantized variants and same-day weight access. Derivative/compression event; retain separately in sensitivity.','Apache-2.0 per article'),
('ai21-jamba16','AI21 Labs','Jamba 1.6 Mini/Large','2025-03-06','https://www.ai21.com/blog/introducing-jamba-1-6/','page_date','open_weights_available','Developer announcement links downloads and private deployment; both sizes grouped.','license_not_rechecked'),
('arcee-trinity-large-thinking','Arcee AI','Trinity Large Thinking','2026-04-01','https://www.arcee.ai/blog/trinity-large-thinking','page_date','open_weights_available','Developer announces same-day release of weights and API access; prior preview is separate.','Apache-2.0 per article'),
('opengvlab-internvl2','OpenGVLab','InternVL2 family','2024-07-04','https://internvl.github.io/blog/2024-07-02-InternVL-2.0/','visible_page_date','open_weights_available','Visible article date July 4 differs from July 2 in URL path; links model repositories. Use visible date, test date sensitivity.','variant licenses not rechecked'),
('ibm-granite41-by','IBM','Granite 4.1 family','2026-04-29','https://huggingface.co/blog/ibm-granite/granite-4-1','page_date','open_weights_available_by_date','Developer-authored technical post confirms models released and links collection; not necessarily the first release date. Excluded from first-event baseline.','Apache-2.0 per article')
]
REPO=[
('internlm25-20b','Shanghai AI Lab','InternLM2.5 1.8B/20B','2024-08-01','InternLM/InternLM',53,'open_weights_available','Dated release-log line reports base/chat checkpoints and download instructions.','license_not_rechecked'),
('internlm25-7b','Shanghai AI Lab','InternLM2.5 7B','2024-07-03','InternLM/InternLM',57,'open_weights_available','Dated release log specifies 7B and chat/context variants. Related family event distinct from Aug 1.','license_not_rechecked'),
('360-zhinao2-7b','360 Security Technology','360Zhinao2-7B','2024-11-18','Qihoo360/360zhinao2',38,'open_weights_available','Release log reports base and chat models made accessible.','license_not_rechecked'),
('telechat2-35b','China Telecom','TeleChat2-35B','2024-10-18','Tele-AI/TeleChat2',35,'open_weights_available','Chinese dated release log states open release of 35B.','license_not_rechecked'),
('telechat2-3b7b35b','China Telecom','TeleChat2 3B/7B/35B function-call variants','2024-11-08','Tele-AI/TeleChat2',34,'open_weights_available','Chinese dated release log reports three model sizes with function calling; possible updated 35B.','license_not_rechecked'),
('deepseek-janus-pro','DeepSeek','Janus-Pro 1B/7B','2025-01-27','deepseek-ai/Janus',65,'open_weights_available','Dated release log and model-download section; multimodal understanding/generation family.','license_not_rechecked'),
('kwoola-api','Harbin Institute of Technology','KwooLa (API access)','2024-11-20','HIT-Kwoo/KwooLa',25,'api_available','Dated Chinese README reports API access and streaming added; agriculture-specialized; initial model announcement Nov 2 is distinct.','not_weight_license_claim')
]
# Supplement the GitHub README with an independently inspected developer
# press release or API changelog. No raw-body hash is claimed for web-only source.
WEB=[
('ibm-granite30','IBM','Granite 3.0 2B/8B and MoE family','2024-10-21','ibm-granite/granite-3.0-language-models','https://newsroom.ibm.com/2024-10-21-ibm-introduces-granite-3-0-high-performing-ai-models-built-for-business','open_weights_available','IBM press release dated Oct 21 reports downloadable Granite 3.0 family, corroborating repo downloads.','Apache-2.0'),
('deepseek-coder-v2-api','DeepSeek','DeepSeek-Coder-V2-0614 API upgrade','2024-06-14','deepseek-ai/DeepSeek-Coder-V2','https://api-docs.deepseek.com/updates/?release=deepseek-coder','api_available','Official changelog dates API upgrade to June 14; README confirms downloadable weights but no release date. API event only.','not_weight_license_claim')
]
rows=[]
def add(id,org,model,date,kind,basis,u,digest,ids,note,lic,extra='',line=''):
 dt.date.fromisoformat(date)
 rows.append({'event_id':id,'organization':org,'model_family':model,'event_date':date,'event_kind':kind,'date_basis':basis,'source_url':u,'source_sha256':digest,'supporting_source_url':extra,'readme_line':line,'source_row_ids':';'.join(sorted(set(ids),key=int)),'availability_evidence_summary':note,'license_note':lic,'review_status':'source_statement_reviewed_not_first_access'})
for id,org,model,date,u,basis,kind,note,lic in PAGE:
 r=R[u];assert r['status']=='200' and r['raw_sha256']
 a=[x for x in A[11] if x['source_url']==u]
 if basis=='page_date':assert date in {d for x in a for d in json.loads(x['published_metadata_dates_json'])}
 add(id,org,model,date,kind,basis,u,r['raw_sha256'],[x['source_row'] for x in a],note,lic)
repos={r['requested_repo']:r for r in M}; by_repo=collections.defaultdict(list)
for x in G:by_repo[x['requested_repo']].append(x['source_row'])
for id,org,model,date,repo,line,kind,note,lic in REPO:
 r=repos[repo];assert r['readme_status']=='200'
 add(id,org,model,date,kind,'pinned_readme_release_log',r['readme_url'],r['readme_sha256'],by_repo[repo],note,lic,line=line)
for id,org,model,date,repo,u,kind,note,lic in WEB:
 r=repos[repo]
 add(id,org,model,date,kind,'official_web_source_review',u,'',by_repo[repo],note,lic,extra=r['readme_url'])
rows.sort(key=lambda r:(r['event_date'],r['event_id']))
assert len(rows)==len({r['event_id'] for r in rows})
old=read('data/events/model_releases.csv')+read('data/events/model_releases_expansion_02.csv')
cp10=read('data/collection_10/reviewed_event_evidence.csv')
old_open=[{'organization':x['organization'],'date':x['announcement_date'],'name':x['model']} for x in old]+[{'organization':x['organization'],'date':x['event_date'],'name':x['model_family']} for x in cp10 if x['event_kind'] in ('open_weights_available','model_card_reported_release')]
new_open=[x for x in rows if x['event_kind']=='open_weights_available']
assert len(old_open)==77
def normalize(s):
 return {'Nvidia':'NVIDIA','Google DeepMind':'Google','DeepMind':'Google','Alibaba':'Qwen','Meta AI':'Meta','Moonshot':'Moonshot AI'}.get(s,s)
all_days={(normalize(x['organization']),x['date']) for x in old_open}|{(normalize(x['organization']),x['event_date']) for x in new_open}
# Reconciled evidence and explicit pending state for every candidate.
ps={x['source_row'] for x in P};hs={x['source_row'] for x in H}
a9={x['source_row'] for x in A[9] if x['retrieval_status']=='200'}
a11={x['source_row'] for x in A[11] if x['retrieval_status']=='200'}
gs={x['source_row'] for x in G if x['repo_status']=='200'}
reviewed_ids={i for x in cp10+rows for i in x['source_row_ids'].split(';') if i}
queue=[]
for r in C:
 i=r['source_row']; e=[name for name,s in [('arxiv',ps),('hf',hs),('developer_09',a9),('additional_11',a11),('github_12',gs)] if i in s]
 us=json.loads(r['source_urls_json'])
 # Keep availability classes verbatim; dates, papers and repo creation are not interchangeable.
 pending='retrieved_source_requires_model_specific_release_review' if e else 'source_links_unretrieved' if us else 'missing_parseable_source_link'
 if i in reviewed_ids:pending='linked_to_reviewed_event_context_not_exact_model_date_confirmation'
 queue.append({'source_row':i,'model':r['model'],'organization':r['organization'],'epoch_date':r['publication_date_epoch'],'accessibility':r['accessibility_epoch'],'source_urls_json':r['source_urls_json'],'retrieved_evidence_types':';'.join(e),'primary_retrieval':bool(e),'review_queue_state':pending,'possible_date_placeholder':r['publication_date_epoch'].endswith('-15') or r['publication_date_epoch'].endswith('-07-01')})
assert len(queue)==890 and sum(r['primary_retrieval'] for r in queue)==726
outputs=[write('reviewed_event_evidence.csv',rows),write('candidate_coverage_queue.csv.gz',queue)]
manifest={'candidate_rows':890,'primary_source_retrieval_rows':726,'remaining_without_retrieval':164,'queue_states':dict(collections.Counter(r['review_queue_state'] for r in queue)),'new_reviewed_records':len(rows),'new_event_kind_counts':dict(collections.Counter(r['event_kind'] for r in rows)),'prior_open_records':77,'combined_open_event_records_excluding_by_date_only':77+len(new_open),'combined_open_org_date_groups':len(all_days),'prior_api_hosted_records':20,'combined_api_hosted_records':20+sum(x['event_kind']=='api_available' for x in rows),'outputs':outputs,'limits':'Reviewed source statements, not independent historic first-access proof. Some family/day records overlap. Linkage to a reviewed event context does not verify exact candidate-level date, availability or variant. The 55 legacy records and earlier supplements are unmodified.'}
(OUT/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n');print(json.dumps(manifest,indent=2))
