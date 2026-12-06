"""Build reviewed service lifecycle events and an independent weight-access axis.
Public source receipts and factual notes only; not a proof of first historical access.
Usage: python3 data/collection_18/review_service_events.py /path/to/api_release_cache
"""
import csv,gzip,io,json,hashlib,collections,datetime as dt,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];OUT=Path(__file__).resolve().parent
CACHE=Path(sys.argv[1]).resolve()
def sha(b):return hashlib.sha256(b).hexdigest()
def read(n):
 p=ROOT/n
 with (gzip.open(p,'rt') if p.suffix=='.gz' else p.open()) as f:return list(csv.DictReader(f))
def write(name,rows):
 s=io.StringIO(newline='');w=csv.DictWriter(s,list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows);b=s.getvalue().encode()
 if name.endswith('.gz'):b=gzip.compress(b,mtime=0)
 (OUT/name).write_bytes(b);return {'file':name,'rows':len(rows),'sha256':sha(b),'bytes':len(b)}
receipts={}
for f in ('receipts.json','redirect_receipts.json','extra_receipts.json'):
 for x in json.loads((CACHE/f).read_text()):receipts[x['source_id']]=x
for k,x in receipts.items():
 if x['status']==200:
  b=gzip.decompress((CACHE/(k+'.html.gz')).read_bytes());assert sha(b)==x['sha256']
  x['normalized_text_sha256']=sha((CACHE/(k+'.txt')).read_bytes())
# API release notes and lifecycle sources. Dates and line ranges refer to the frozen
# local text, whose hash is recorded. The notes below are original factual summaries.
# id|source|date|model family|stage|weight status|candidate ids|line range|note
# closed_candidate means no public weights identified for that revision, NOT
# logical proof that no downloadable weights existed. Restricted licenses,
# later open releases, and non-LLM modalities must be kept separate.
R="""
oa-4o-mini|openai|2024-07-18|GPT-4o mini|api_release|closed_candidate|837|1248:1249|New low-cost GPT-4o mini API model.
oa-4o-0806|openai|2024-08-06|GPT-4o August snapshot|api_snapshot|closed_candidate|818|1238:1240|New dated model snapshot; separate from fine-tuning availability.
oa-o1-preview|openai|2024-09-12|o1-preview|api_limited_preview|closed_candidate|773|1229:1230|o1-preview and o1-mini released together; existing o1-mini record retained, same family/day cluster.
oa-4o-1120|openai|2024-11-20|GPT-4o November snapshot|api_snapshot|closed_candidate|688|1209:1210|New dated GPT-4o model.
oa-o1-api|openai|2024-12-17|o1|api_release|closed_candidate|662|1198:1199|API addition distinct from December 5 hosted release.
oa-o1-access|openai|2025-01-21|o1|api_access_expansion|closed_candidate|662|1192:1193|Access expanded; not a new model revision.
oa-o3-mini|openai|2025-01-31|o3-mini|api_release|closed_candidate|582|1190:1191|New compact reasoning model.
oa-gpt45|openai|2025-02-27|GPT-4.5|api_research_preview|closed_candidate|547|1183:1184|Research preview rather than GA.
oa-o1-pro|openai|2025-03-19|o1-pro|api_release|closed_candidate|511|1171:1172|More-compute o1 variant.
oa-gpt41|openai|2025-04-14|GPT-4.1 / mini / nano|api_release|closed_candidate|477;478;479|1166:1167|Three same-day API models grouped.
oa-o3-o4mini|openai|2025-04-16|o3 / o4-mini|api_release|closed_candidate|627;473|1163:1164|API release distinct from o3 December announcement.
oa-codex-mini|openai|2025-05-15|codex-mini-latest|api_release|closed_candidate|430|1153:1154|Changelog launch date, not Epoch May 16 hosted date.
oa-o3-pro|openai|2025-06-10|o3-pro|api_release|closed_candidate||1141:1142|New model release coincides with o3 tariff reduction; confounding price event.
oa-deepresearch|openai|2025-06-24|o3 / o4-mini deep research|api_release|closed_candidate||1136:1138|Changelog date precedes June 26 snapshot IDs; alternative date sensitivity.
oa-gpt5-codex|openai|2025-09-23|GPT-5-Codex|api_release|closed_candidate|308|1120:1121|API release separate from Codex launch September 15.
oa-gpt51-codex-max|openai|2025-12-04|GPT-5.1-Codex-Max|api_release|closed_candidate|244|1080:1081|API date distinct from November 19 announcement.
oa-gpt52|openai|2025-12-11|GPT-5.2|api_release|closed_candidate|224|1068:1069|Flagship API release; Pro candidate linked for context, separate version coverage remains.
oa-gpt52-codex|openai|2026-01-14|GPT-5.2-Codex|api_release|closed_candidate|218|1044:1045|Responses API date separate from December 18 announcement.
oa-gpt53-codex|openai|2026-02-24|GPT-5.3-Codex|api_release|closed_candidate|204|1020:1021|Responses API date separate from February 5 announcement.
oa-gpt53-chat|openai|2026-03-03|GPT-5.3 Instant API snapshot|api_snapshot|closed_candidate||1013:1014|Chat Completions snapshot of hosted Instant model.
oa-gpt54|openai|2026-03-05|GPT-5.4 / Pro|api_release|closed_candidate|177;178|1007:1008|Two variants released.
oa-gpt54-small|openai|2026-03-17|GPT-5.4 mini / nano|api_release|closed_candidate|173;174|996:997|Two small models released.
oa-gpt55|openai|2026-04-24|GPT-5.5 / Pro|api_release|closed_candidate|141;142|979:980|Changelog API date April 24; Epoch April 23.
oa-gpt56|openai|2026-07-09|GPT-5.6 Sol / Terra / Luna|api_release|closed_candidate|96;97;98|923:924|Three model tiers; alias is not separate model.
oa-gpt6-astra|openai|2026-09-03|GPT-6 Astra|api_release|closed_candidate|58|865:866|Frontier API model launch.
oa-gpt6-sol-luna|openai|2026-09-22|GPT-6 Sol / Luna|api_release|closed_candidate|46;47|837:838|Two variants grouped; Decisions product not counted here.
oa-gpt61-sol|openai|2026-09-29|GPT-6.1 Sol|api_release|closed_candidate|39|827:831|Model launch, separate from later Fast/Ultrafast tiers.
oa-gpt61-terra|openai|2026-10-26|GPT-6.1 Terra|api_release|closed_candidate|19|790:792|New model API release.
oa-gpt62|openai|2026-11-17|GPT-6.2 Astra / Sol|api_release|closed_candidate|5;6|764:766|Two models available via Responses and Chat Completions.
ant-haiku35|anthropic|2024-11-04|Claude 3.5 Haiku|api_release|closed_candidate|721|568:569|API date distinct from October 22 announcement.
ant-mythos-preview|anthropic|2026-04-07|Claude Mythos Preview|api_limited_preview|closed_candidate|159|364:365|Invitation-only research preview; not public GA.
ant-mythos5|anthropic|2026-06-09|Claude Mythos 5|api_limited_access|closed_candidate||280:282|Project Glasswing access; Fable 5 existing same-day public event.
ant-fable51|anthropic|2026-09-01|Claude Fable 5.1|api_release|closed_candidate|66|174:175|General API availability.
ant-mythos51|anthropic|2026-09-01|Claude Mythos 5.1|api_limited_access|closed_candidate||174:175|Restricted Project Glasswing access, same calendar cluster as Fable.
ant-opus55|anthropic|2026-09-22|Claude Opus 5.5|api_release|closed_candidate|45|155:156|New Opus model.
ant-sonnet55|anthropic|2026-09-28|Claude Sonnet 5.5|api_release|closed_candidate|41|145:146|New Sonnet model.
ant-haiku55|anthropic|2026-10-07|Claude Haiku 5.5|api_release|closed_candidate|33|126:128|New Haiku model; same day Sonnet cache-price cut.
ant-fable52|anthropic|2026-11-09|Claude Fable 5.2|api_release|closed_candidate|10|73:74|Public developer API launch.
ant-mythos52|anthropic|2026-11-09|Claude Mythos 5.2|api_limited_access|closed_candidate|12|73:74|Verified organizations only; distinct access status.
xai-public-beta|xai_new|2024-11-04|Grok API public beta|api_access_expansion|closed_candidate|805;806|438:443|Programmatic access for Grok series; exact initial model mapping not asserted.
xai-grok2-1212|xai_new|2024-12-14|Grok 2 / Vision 1212|api_snapshot|closed_candidate||425:430|New API snapshots; later historical open Grok2 checkpoint equivalence not assumed.
xai-grok3|xai_new|2025-04-03|Grok 3 family|api_ga|closed_candidate|560;571|369:372|API GA distinct from February hosted announcement.
xai-grok4|xai_new|2025-07-09|Grok 4|api_release|closed_candidate|373|351:353|API and hosted release; Heavy not inferred.
xai-grok41fast|xai_new|2025-11-19|Grok 4.1 Fast|api_enterprise|closed_candidate|243|325:327|Enterprise API access, not all users.
xai-grok420|xai_new|2026-03-10|Grok 4.20 / multi-agent|api_release|closed_candidate|193|311:313|API live date distinct from February candidate date.
xai-grokbuild01|xai_new|2026-05-19|Grok Build 0.1|api_limited_preview|closed_candidate|125|275:278|Early access coding model; Epoch date May 29.
xai-grok45|xai_new|2026-07-08|Grok 4.5|api_release|closed_candidate|100|251:253|API availability; EU expansion July 17 not duplicate release.
xai-grok46|xai_new|2026-08-12|Grok 4.6|api_release|closed_candidate|75|232:234|API availability.
xai-grok47|xai_new|2026-09-21|Grok 4.7|api_release|closed_candidate|50|217:219|Standard API release; Fast restricted to plans, not public API.
google-gemini15-002|google_lifecycle|2024-09-24|Gemini 1.5 Pro / Flash 002|api_stable_release|closed_candidate||1315:1325|Vertex lifecycle release dates agree; group stable snapshots.
google-gemini20-flash-ga|google_lifecycle|2025-02-05|Gemini 2.0 Flash|api_ga|closed_candidate||1303:1305|Stable API release, not experimental preview.
google-gemini20-pro-exp|google_vertex|2025-02-05|Gemini 2.0 Pro experimental|api_preview|closed_candidate|651|1109:1114|Experimental Vertex availability; earlier announcement not substituted.
google-gemini20-flashlite-preview|google_vertex|2025-02-05|Gemini 2.0 Flash-Lite|api_preview|closed_candidate|580|1109:1114|Public preview; separate GA date.
google-gemini20-flashlite-ga|google_lifecycle|2025-02-25|Gemini 2.0 Flash-Lite|api_ga|closed_candidate|580|1307:1309|Stable API release.
google-gemini25pro-vertex-preview|google_vertex|2025-04-09|Gemini 2.5 Pro|api_channel_expansion|closed_candidate|508|1015:1019|Vertex public preview, not first Gemini API launch.
google-gemini25-flash-preview|google_vertex|2025-04-17|Gemini 2.5 Flash|api_preview|closed_candidate|471|990:992|Public preview.
google-gemini25pro-update|google_vertex|2025-06-05|Gemini 2.5 Pro 06-05|api_snapshot|closed_candidate|403|898:901|Updated public preview.
google-gemini25-ga|google_vertex|2025-06-17|Gemini 2.5 Pro / Flash|api_ga|closed_candidate|403;471|872:874|Stable endpoints available through API and Vertex.
google-gemini25-lite-preview|google_vertex|2025-06-17|Gemini 2.5 Flash-Lite|api_preview|closed_candidate|385|866:868|Preview distinct from July GA.
google-gemini25-lite-ga|google_lifecycle|2025-07-22|Gemini 2.5 Flash-Lite|api_ga|closed_candidate|385|1138:1140|Stable model release.
google-gemini3-flash-preview|google_vertex|2025-12-17|Gemini 3 Flash|api_preview|closed_candidate||416:428|Public preview on Vertex.
google-gemini31-lite-ga|google_lifecycle|2026-05-07|Gemini 3.1 Flash-Lite|api_stable_release|closed_candidate|179;180|1125:1127|Stable model date; March 3 preview already registered.
google-gemini35-flash|google_lifecycle|2026-05-19|Gemini 3.5 Flash|api_stable_release|closed_candidate|128|1122:1124|Stable API release.
google-gemini37-flash|google_lifecycle|2026-08-13|Gemini 3.7 Flash|api_release|closed_candidate|72|1240:1242|Vertex release date.
google-gemini38-flash|google_lifecycle|2026-09-02|Gemini 3.8 Flash|api_stable_release|closed_candidate|64|1116:1118|Stable release date.
google-gemini4-argon|google_lifecycle|2026-10-13|Gemini 4 Argon|api_stable_release|closed_candidate|30|1110:1112|Vertex lifecycle date; September 30 announcement distinct.
google-gemini4-carbon|google_lifecycle|2026-11-10|Gemini 4 Carbon|api_release|closed_candidate|9|1228:1230|Lifecycle release date; October 28 limited rollout distinct.
google-gemini4-hydrogen|google_lifecycle|2026-11-12|Gemini 4 Hydrogen|api_release|closed_candidate|8|1225:1227|Lifecycle release date.
google-gemini4-neon|google_lifecycle|2026-11-18|Gemini 4 Neon|api_release|closed_candidate|4|1219:1221|Lifecycle release date.
mistral-codestral2501|mistral|2025-01-13|Codestral 25.01|developer_model_release|closed_candidate||356:358|Developer release note; separate endpoint details to verify.
mistral-saba|mistral|2025-02-17|Mistral Saba|developer_model_release|closed_candidate|572|343:345|Specialized regional-language model release.
mistral-medium3|mistral|2025-05-07|Mistral Medium 3|developer_model_release|closed_candidate|438|324:326|Model release; not same as open Medium 3.5.
mistral-magistral-medium|mistral|2025-06-10|Magistral Medium|developer_model_release|closed_candidate|394|303:305|Medium only; open Small separately registered, same-day cluster.
mistral-devstral-medium|mistral|2025-07-10|Devstral Medium|developer_model_release|closed_candidate||290:292|Medium release; Small 1.1 not inferred closed.
mistral-magistral-medium11|mistral|2025-07-24|Magistral Medium 1.1|developer_model_release|closed_candidate|358|282:284|Medium update separate from Small.
mistral-codestral2508|mistral|2025-07-30|Codestral 25.08|developer_model_release|closed_candidate||274:276|Coding model update.
mistral-medium31|mistral|2025-08-12|Mistral Medium 3.1|developer_model_release|closed_candidate|333|269:271|Official release note gives date.
mistral-magistral-medium12|mistral|2025-09-17|Magistral Medium 1.2|developer_model_release|closed_candidate|301|260:262|Official note date Sep 17; Epoch Sep 18.
mistral-large4-preview|mistral|2026-10-06|Mistral Large 4|api_preview|later_open_revision_reported||101:103|Initial public preview; improved open-weight revision October 29 in CP10.
cohere-command-a-plus|cohere|2026-05-20|Command A+|api_release|weight_status_uncertain|127|208:230|Standard API availability and Apache 2.0 license stated; weight-download day not established.
deepseek-v2-0628|deepseek|2024-06-28|DeepSeek-V2-0628|api_snapshot|weight_status_uncertain||253:255|Existing alias upgraded; no evidence for downloadable exact snapshot in this source.
deepseek-v25|deepseek|2024-09-05|DeepSeek-V2.5|api_snapshot|open_weight_family||223:226|Merged chat/coder alias update, not proprietary model launch.
deepseek-v25-1210|deepseek|2024-12-10|DeepSeek-V2.5-1210|api_snapshot|weight_status_uncertain||216:218|Alias update, exact checkpoint weight release unverified.
deepseek-v3-api|deepseek|2024-12-26|DeepSeek-V3|api_snapshot|open_weight_family||212:214|API update same day as prior open release; not separate independent shock.
deepseek-r1-api|deepseek|2025-01-20|DeepSeek-R1|api_release|open_weight_family||207:210|API debut same day as registered weight release.
deepseek-v3-0324-api|deepseek|2025-03-24|DeepSeek-V3-0324|api_snapshot|open_weight_family||184:186|API changelog date March 24 vs legacy weight date March 25.
deepseek-r1-0528-api|deepseek|2025-05-28|DeepSeek-R1-0528|api_snapshot|open_weight_family||167:169|API update corroborates registered open release.
deepseek-v31-api|deepseek|2025-08-21|DeepSeek-V3.1|api_snapshot|open_weight_family||157:159|API update same day as open event.
deepseek-v31-terminus-api|deepseek|2025-09-22|DeepSeek-V3.1-Terminus|api_snapshot|open_weight_family||151:153|API alias update same day as open event.
deepseek-v32exp-api|deepseek|2025-09-29|DeepSeek-V3.2-Exp|api_snapshot|open_weight_family||145:147|API alias update same day as open event.
deepseek-v32-api|deepseek|2025-12-01|DeepSeek-V3.2 / Speciale|api_snapshot|open_weight_family||137:143|Alias update; Speciale temporary endpoint.
deepseek-v4-api|deepseek|2026-04-24|DeepSeek-V4 Pro / Flash|api_preview|open_weight_family||132:135|New API endpoints, same day as registered open preview.
deepseek-v4-flash-beta|deepseek|2026-07-31|DeepSeek-V4 Flash 0731|api_preview|open_weight_family||113:115|Public beta with revised post-training.
deepseek-v4-pro-ga|deepseek|2026-08-13|DeepSeek-V4 Pro|api_ga|open_weight_family||91:93|GA upgrade.
deepseek-v4-vision|deepseek|2026-08-21|DeepSeek-V4 Flash Vision Exp|api_preview|weight_status_uncertain||75:77|Experimental API model; exact weights not established.
deepseek-v41flash-api|deepseek|2026-09-10|DeepSeek-V4.1 Flash|api_release|open_weight_family||46:70|API release and price reduction; same-day open release.
deepseek-v41flash1017-api|deepseek|2026-10-17|DeepSeek-V4.1 Flash 1017|api_snapshot|open_weight_family||26:30|API and hosted update with unchanged price, same-day open release.
""".strip()
ORG={'openai':'OpenAI','anthropic':'Anthropic','xai_new':'xAI','google_vertex':'Google','google_lifecycle':'Google','mistral':'Mistral AI','cohere':'Cohere','deepseek':'DeepSeek'}
rows=[]
def add(id,org,date,model,stage,weights,ids,url,source_id,span,raw_hash,line_hash,note,basis):
 dt.date.fromisoformat(date)
 assert date>='2024-06-01' and date<='2026-12-06'
 rows.append({'event_id':id,'organization':org,'model_family':model,'event_date':date,'access_stage':stage,'weight_status_at_event':weights,'candidate_context_ids':ids,'source_url':url,'source_id':source_id,'source_line_range':span,'raw_source_sha256':raw_hash,'source_line_sha256':line_hash,'date_basis':basis,'evidence_note':note,'review_status':'source_reported_not_independent_first_access'})
for line in R.splitlines():
 id,k,date,model,stage,weights,ids,span,note=line.split('|')
 receipt=receipts[k];a,b=map(int,span.split(':'));lines=(CACHE/(k+'.txt')).read_text().splitlines()
 assert 1<=a<=b<=len(lines) and receipt['status']==200
 excerpt='\n'.join(lines[a-1:b]);assert excerpt.strip()
 add(id,ORG[k],date,model,stage,weights,ids,receipt['final_url'],k,span,receipt['sha256'],sha(excerpt.encode()),note,'frozen_official_changelog_or_lifecycle')
# Web-reviewed pages whose original text was not captured locally. Explicitly
# distinguish these from byte-archived sources. Do not assume GA unless stated.
WEB=[
('google-gemini15-flash8b','Google','2024-10-03','Gemini 1.5 Flash 8B','api_stable_release','closed_candidate','','https://ai.google.dev/gemini-api/docs/changelog','Stable 8B model released.'),
('google-gemini-exp1114','Google','2024-11-14','Gemini Experimental 1114','api_preview','closed_candidate','693','https://ai.google.dev/gemini-api/docs/changelog','Experimental API release Nov 14, Epoch Nov 15.'),
('google-gemini20-flash-exp','Google','2024-12-11','Gemini 2.0 Flash Experimental','api_preview','closed_candidate','','https://ai.google.dev/gemini-api/docs/changelog','Public API preview, distinct from Feb GA.'),
('google-gemini20-thinking','Google','2024-12-19','Gemini 2.0 Flash Thinking','api_preview','closed_candidate','628','https://ai.google.dev/gemini-api/docs/changelog','Public preview.'),
('google-gemini25pro-exp','Google','2025-03-25','Gemini 2.5 Pro Experimental','api_preview','closed_candidate','508','https://ai.google.dev/gemini-api/docs/changelog','Public experimental release; Vertex channel later.'),
('google-gemini25pro-paid','Google','2025-04-04','Gemini 2.5 Pro billed preview','api_paid_preview','closed_candidate','508','https://ai.google.dev/gemini-api/docs/changelog','Billing-enabled preview with free experimental endpoint still available.'),
('google-gemini3-pro','Google','2025-11-18','Gemini 3 Pro','api_preview','closed_candidate','246','https://ai.google.dev/gemini-api/docs/changelog','First Gemini 3 API preview.'),
('qwen25max-api','Qwen','2025-01-28','Qwen2.5-Max','api_available_by_date','closed_candidate','589','https://qwenlm.github.io/blog/qwen2.5-max/','Official post confirms API available; dated model ID Jan 25 does not establish exact launch.'),
('qwen3max-api','Qwen','2025-09-24','Qwen3-Max-Instruct','api_release','closed_candidate','313','https://qwen.ai/blog?_bhlid=43a72e4137f2c6bb06934240f9d1cae26303d657&from=research.latest-advancements-list&id=241398b9cd6353de490b0f82806c7848c5d2777d','Official release and API access; September 5 preview and Thinking under training distinct.'),
('qwen37max-api','Qwen','2026-05-20','Qwen3.7-Max','api_release','proprietary_explicit','129','https://qwen.ai/blog?id=qwen3.7&locale=en','Developer explicitly calls model proprietary and announces Model Studio API access.'),
('qwen38max-api','Qwen','2026-08-03','Qwen3.8-Max','api_release','later_open_revision_reported','93','https://qwen.ai/blog?id=qwen3.8','Available via QwenCloud; weights promised the following week. Exact equivalence with Aug 12 released checkpoint not assumed.'),
('qwen4max-ann','Qwen','2026-11-16','Qwen4-Max','announcement_only','weight_status_uncertain','7','https://qwen.ai/blog/qwen4-max','Official publication date; actual API availability not verified in accessible source excerpt.'),
('amazon-nova-premier','Amazon','2025-04-30','Amazon Nova Premier','api_ga','proprietary_explicit','449','https://aws.amazon.com/about-aws/whats-new/2025/04/amazon-nova-premier-complex-tasks-model-distillation/','AWS explicitly describes proprietary model and GA in Bedrock.'),
('amazon-nova2-lite','Amazon','2025-12-02','Amazon Nova 2 Lite','api_release','closed_candidate','','https://aws.amazon.com/about-aws/whats-new/2025/12/nova-2-foundation-models-amazon-bedrock/','Bedrock available; separate from Nova 2 Pro preview.'),
('amazon-nova2-pro','Amazon','2025-12-02','Amazon Nova 2 Pro','api_limited_preview','closed_candidate','235','https://aws.amazon.com/about-aws/whats-new/2025/12/nova-2-foundation-models-amazon-bedrock/','Preview for Nova Forge customers, not GA.'),
]
for id,o,d,m,s,w,ids,u,note in WEB:add(id,o,d,m,s,w,ids,u,'web_review_only','','','',note,'official_web_review_no_raw_archive')
rows.sort(key=lambda r:(r['event_date'],r['event_id']))
assert len(rows)==len({r['event_id'] for r in rows})
base=read('data/collection_17/updated_event_register.csv')
# Ensure unique event IDs. Do not drop distinct lifecycle channels but explicitly
# mark same organization/date clusters for any later aggregate market analysis.
assert not {x['event_id'] for x in rows}&{x['event_id'] for x in base}
def normalize(s):return {'Nvidia':'NVIDIA','Google DeepMind':'Google','DeepMind':'Google','Alibaba':'Qwen','Meta AI':'Meta','Moonshot':'Moonshot AI'}.get(s,s)
base_open={(normalize(r['organization']),r['event_date']) for r in base if r['cohort']=='open_weight'}
base_service={(normalize(r['organization']),r['event_date']) for r in base if r['cohort']=='api_hosted'}
for r in rows:
 key=(normalize(r['organization']),r['event_date'])
 r['same_org_day_as_existing_open']=key in base_open
 r['same_org_day_as_existing_service']=key in base_service
 r['org_day_cluster']=key[0]+'|'+key[1]
# A separate candidate queue keeps the access type reported by Epoch AI as well as
# the independent evidence review. A linked family is context, not exact variant match.
c=read('data/collection_06/epoch_candidate_ledger.csv.gz')
by={r['source_row']:r for r in c}
assert all(i in by for r in rows for i in r['candidate_context_ids'].split(';') if i)
linked=collections.defaultdict(list)
for r in rows:
 for i in r['candidate_context_ids'].split(';'):
  if i:linked[i].append(r['event_id'])
q=[]
for r in c:
 if r['accessibility_epoch'] not in ('API access','Hosted access (no API)','Limited access'):continue
 q.append({'source_row':r['source_row'],'organization':r['organization'],'model':r['model'],'epoch_publication_date':r['publication_date_epoch'],'epoch_accessibility':r['accessibility_epoch'],'epoch_open_weights_flag':r['open_weights_epoch'],'new_reviewed_event_context_ids':';'.join(linked[r['source_row']]),'new_review_status':'linked_family_context_reviewed' if linked[r['source_row']] else 'not_reviewed_in_this_pass','source_urls_json':r['source_urls_json']})
assert len(q)==284
# Annotate existing service events conservatively. Epoch accessibility is not
# by itself a sufficient weight-access classification. Open weight family is an
# existing known exception; KwooLa unresolved; Inkling explicitly closed then open.
old=[]
for r in base:
 if r['cohort']!='api_hosted':continue
 status='open_weight_family' if r['organization']=='DeepSeek' else 'weight_status_uncertain' if r['event_id']=='kwoola-api' else 'later_open_revision_reported' if r['event_id']=='tml-inkling2-small-hosted' else 'closed_candidate'
 old.append({'event_id':r['event_id'],'organization':r['organization'],'model_family':r['model_family'],'event_date':r['event_date'],'access_stage':r['event_kind'],'weight_status_at_event':status,'source_url':r['source_url'],'classification_basis':'prior curated service evidence plus conservative family classification; absence of identified public weights not proof','org_day_cluster':normalize(r['organization'])+'|'+r['event_date']})
assert len(old)==30
new_service=[r for r in rows if r['access_stage']!='announcement_only']
# Keep announcement-only separate, and include lifecycle records such as channel expansions.
weight=collections.Counter(r['weight_status_at_event'] for r in new_service)
all_service=old+new_service
closed=[r for r in all_service if r['weight_status_at_event'] in ('closed_candidate','proprietary_explicit')]
out=[write('reviewed_service_events.csv',rows),write('prior_service_weight_status.csv',old),write('closed_access_candidate_queue.csv.gz',q)]
(OUT/'source_receipts.json').write_text(json.dumps(list(receipts.values()),indent=2)+'\n')
man={'baseline_open_weight_records':106,'baseline_service_records':30,'new_reviewed_lifecycle_records':len(rows),'new_service_or_developer_release_records':len(new_service),'new_announcement_only_records':len(rows)-len(new_service),'total_service_or_developer_release_records':len(all_service),'new_weight_status_counts':dict(weight),'total_service_weight_status_counts':dict(collections.Counter(r['weight_status_at_event'] for r in all_service)),'closed_candidate_or_explicit_proprietary_records':len(closed),'closed_candidate_or_explicit_proprietary_org_day_clusters':len({r['org_day_cluster'] for r in closed}),'closed_access_epoch_candidates':len(q),'closed_access_candidates_linked_to_new_review_context':sum(bool(r['new_reviewed_event_context_ids']) for r in q),'new_service_records_same_org_day_as_existing_open':sum(r['same_org_day_as_existing_open'] for r in new_service),'new_service_records_same_org_day_as_existing_service':sum(r['same_org_day_as_existing_service'] for r in new_service),'new_record_org_day_clusters':len({r['org_day_cluster'] for r in new_service}),'new_source_basis_counts':dict(collections.Counter(r['date_basis'] for r in rows)),'source_receipts_sha256':sha((OUT/'source_receipts.json').read_bytes()),'outputs':out,'limits':'Non-exhaustive purposive review; service release, preview, snapshot, access expansion, announcement and GA are not independent shocks. Closed_candidate is an operational category with no public weights identified, not a definitive license audit. Explicit proprietary stated only when source explicitly says so. Family contextual links are not exact candidate verification. Prior event and price panels unchanged.'}
(OUT/'manifest.json').write_text(json.dumps(man,indent=2)+'\n');print(json.dumps(man,indent=2))
