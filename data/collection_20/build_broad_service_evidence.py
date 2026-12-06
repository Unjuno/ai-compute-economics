"""Review additional developer release sources, keeping event scope and evidence strength separate.
Raw HTML for archived sources resides in earlier local caches; no third-party text republished.
Run from pinned checkout: python3 data/collection_20/build_broad_service_evidence.py CACHE_ROOT
"""
import csv,gzip,io,json,hashlib,collections,datetime as dt,sys
from pathlib import Path
from html.parser import HTMLParser
ROOT=Path(__file__).resolve().parents[2];OUT=Path(__file__).resolve().parent
CACHE=Path(sys.argv[1])
def sha(b):return hashlib.sha256(b).hexdigest()
def read(n):
 p=ROOT/n
 with (gzip.open(p,'rt',encoding='utf-8') if p.suffix=='.gz' else p.open(encoding='utf-8')) as f:return list(csv.DictReader(f))
def write(name,rows):
 s=io.StringIO(newline='');w=csv.DictWriter(s,list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows);b=s.getvalue().encode()
 if name.endswith('.gz'):b=gzip.compress(b,mtime=0)
 (OUT/name).write_bytes(b);return {'file':name,'rows':len(rows),'sha256':sha(b),'bytes':len(b)}
class Text(HTMLParser):
 def __init__(self):super().__init__(convert_charrefs=True);self.skip=0;self.parts=[]
 def handle_starttag(self,t,a):
  if t in ('script','style','svg','noscript'):self.skip+=1
  if t in ('h1','h2','h3','h4','p','li','tr','section','article','br','td'):self.parts.append('\n')
 def handle_endtag(self,t):
  if t in ('script','style','svg','noscript'):self.skip=max(0,self.skip-1)
  if t in ('h1','h2','h3','h4','p','li','tr','section','article','td'):self.parts.append('\n')
 def handle_data(self,d):
  if not self.skip:self.parts.append(d)
receipts={}
for n,cache in [(9,'announcement_evidence_cache'),(11,'additional_developer_cache')]:
 for x in read(f'data/collection_{n:02d}/announcement_page_receipts.csv.gz'):
  if x['status']=='200' and x['raw_sha256']:receipts[x['source_url']]=(n,cache,x['raw_sha256'])
c={x['source_row']:x for x in read('data/collection_06/epoch_candidate_ledger.csv.gz')}
# id|developer|date|model|stage|weight status|scope|date basis|disposition|candidate ids|url|body lines|summary
# primary = eligible language-model market release (NOT proof of causal effect);
# sensitivity = stage/identity/date less certain or specialized product, kept separate.
# announcement_only / out_of_scope are not availability shocks.
R="""
meta-muse-spark|Meta|2026-04-08|Muse Spark|hosted_release_private_api_preview|closed_candidate|text_multimodal|visible_article_date|primary|156|https://ai.meta.com/blog/introducing-muse-spark-msl/|10:14|Consumer availability, private API preview; public API not inferred.
meta-muse-spark11|Meta|2026-07-09|Muse Spark 1.1|api_preview|closed_candidate|text_multimodal|visible_article_date|primary|99|https://ai.meta.com/blog/introducing-muse-spark-meta-model-api/|9:12|Public API preview and hosted thinking model.
meta-muse-spark12|Meta|2026-08-05|Muse Spark 1.2|api_release|closed_candidate|text_multimodal|visible_article_date|primary|82|https://research.meta.ai/blog/introducing-muse-code-and-muse-spark-1-2|19:52|Model API and Muse Code access.
meta-muse-spark13|Meta|2026-09-02|Muse Spark 1.3|api_release|closed_candidate|text_multimodal|visible_article_date|primary|65|https://research.meta.ai/blog/introducing-muse-spark-1-3|19:75|Model API release; future open version described separately.
meta-muse-wonder|Meta|2026-10-12|Muse Wonder|api_release|closed_candidate|text_multimodal|visible_article_date|primary|31|https://research.meta.ai/blog/muse-wonder|20:23|Model API and Muse Code availability.
meta-muse-wonder-full|Meta|2026-10-12|Muse Wonder Full|hosted_subscriber_release|closed_candidate|text_multimodal|visible_article_date|primary|32|https://research.meta.ai/blog/muse-wonder|20:23|Subscriber-only hosted access; no public API claim; same developer/day.
meta-muse-ember|Meta|2026-11-09|Muse Ember|api_release|closed_candidate|text_multimodal|visible_article_date|primary|11|https://research.meta.ai/blog/muse-ember|19:137|Model API available; token tariffs listed.
seed20|ByteDance|2026-02-14|Seed 2.0 Pro/Lite/Mini/Code|api_release|closed_candidate|text_multimodal|visible_article_date|primary|195;197;198|https://seed.bytedance.com/en/blog/seed2-0-%E6%AD%A3%E5%BC%8F%E5%8F%91%E5%B8%83|6:19|Full family available via Volcano Engine; Pro/Code also hosted.
seed21|ByteDance|2026-06-23|Seed 2.1 Pro/Turbo|service_release|closed_candidate|text_multimodal|visible_article_date|primary|108;109|https://seed.bytedance.com/en/blog/seed2-1-officially-released-advancing-ai-productivity|6:15|Doubao and Volcano Engine access; API stage not independently distinguished.
seed16|ByteDance|2025-06-25|Seed 1.6|api_available_by_date|closed_candidate|text_multimodal|dated_developer_page|sensitivity|387;391;392;393|https://seed.bytedance.com/en/seed1_6/||Official June 25 model page states API available; earlier Epoch dates not proven erroneous.
seed18|ByteDance|2025-12-18|Seed 1.8|developer_model_release|closed_candidate|text_multimodal|dated_developer_page|sensitivity|219|https://seed.bytedance.com/en/blog/official-release-of-seed1-8-a-generalized-agentic-model||Developer announces model and links Volcano Engine trial; precise paid API stage unverified.
cursor-composer1|Cursor|2025-10-29|Composer|developer_model_release|closed_candidate|coding|visible_article_date|sensitivity|260|https://cursor.com/blog/composer|33:44|Developer release post; exact access start not stated.
cursor-composer15|Cursor|2026-02-09|Composer 1.5|developer_model_release|closed_candidate|coding|visible_article_date|sensitivity|202|https://cursor.com/blog/composer-1-5|33:42|Developer release post and price link; exact access start not independently established.
cursor-composer2|Cursor|2026-03-19|Composer 2|hosted_release|derived_open_base_weights_uncertain|coding|dated_developer_page|sensitivity|169|https://cursor.com/blog/composer-2||Available in Cursor; derived model weights not established.
cursor-composer25|Cursor|2026-05-18|Composer 2.5|hosted_release|derived_open_base_weights_uncertain|coding|visible_article_date|sensitivity|130|https://cursor.com/blog/composer-2-5|33:47|Available in Cursor; underlying Kimi K2.5 open checkpoint is not the released derivative.
cognition-swe16|Cognition|2026-04-07|SWE-1.6|hosted_ga|closed_candidate|coding|visible_article_date|primary|158|https://cognition.com/blog/swe-1-6|17:32|General availability in Windsurf, free period; earlier preview separate.
cognition-swe2|Cognition|2026-09-10|SWE-2|hosted_release|closed_candidate|coding|visible_article_date|primary|54|https://cognition.com/blog/swe-2|17:69|Devin Desktop and CLI access; other channels rolling out.
ms-mai-code1|Microsoft|2026-06-02|MAI Code 1 Flash|hosted_rollout|closed_candidate|coding|article_metadata_date|primary|121|https://microsoft.ai/news/introducingmai-code-1-flash/|134:158|Copilot rollout on launch date; updated article June 8, metadata June 2.
ms-mai-code11|Microsoft|2026-08-11|MAI Code 1.1 Flash|hosted_available_by_date|weight_status_uncertain|coding|article_metadata_date|sensitivity|78|https://microsoft.ai/news/mai-code-1-1-flash-br-better-faster-at-a-quarter-of-the-cost/|134:146|Article dated August 11; later October 7 update includes local download. Do not backdate weights or assert exact August access.
ms-mai-code11-download|Microsoft|2026-10-07|MAI Code 1.1 Flash local quantized model|weights_download_available_by_date|downloadable_license_uncertain|coding|dated_article_update|sensitivity|78|https://microsoft.ai/news/mai-code-1-1-flash-br-better-faster-at-a-quarter-of-the-cost/|134:138|October 7 update states downloadable local weights; exact license and first availability unverified.
ms-mai-cyber11|Microsoft|2026-10-27|MAI Cyber 1.1 Flash|hosted_limited_access|closed_candidate|specialized_security|article_metadata_date|sensitivity|18|https://microsoft.ai/news/mai-cyber-1-1-flash/|144:145|Available in MDASH for verified customers.
xiaomi-mimo-v2-pro|Xiaomi|2026-03-18|MiMo-V2-Pro|api_release|closed_candidate|text_multimodal|visible_article_date|primary|171|https://mimo.xiaomi.com/mimo-v2-pro|3:53|Public API availability and tiered pricing.
writer-x4|Writer|2024-10-09|Palmyra X4|hosted_release|closed_candidate|text|visible_article_date|primary|738|https://writer.com/engineering/actions-with-palmyra-x-004/|22:32|Hosted Control Center and Ask Writer access.
writer-x5|Writer|2025-04-28|Palmyra X5|api_release|closed_candidate|text|visible_article_date|primary|460|https://writer.com/engineering/long-context-palmyra-x5/|21:24|Writer and Bedrock availability.
perplexity-sonar-pro-ga|Perplexity|2025-01-25|Sonar Pro|api_ga|closed_candidate|text_search|dated_developer_page|primary|593|https://www.perplexity.ai/api-platform/resources/introducing-the-sonar-pro-api-by-perplexity||Official article dates GA January 25; distinguish from January 21 family announcement.
perplexity-deep-research|Perplexity|2025-02-14|Deep Research|hosted_release|weight_status_uncertain|agent_system|company_press_release_event_date|sensitivity|577|https://prtimes.jp/main/html/rd/p/000000001.000157647.html||Company-issued March 3 release reports February 14 launch; product/system event not a proven new base-model release.
inception-mercury2|Inception Labs|2026-02-20|Mercury 2|api_release|closed_candidate|text|epoch_date_body_availability|sensitivity|189|https://www.inceptionlabs.ai/blog/introducing-mercury-2|13:54|Official launch body confirms API availability, but exact day retained from Epoch and not independently confirmed.
inception-mercury25|Inception Labs|2026-09-08|Mercury 2.5|api_release|closed_candidate|text|epoch_date_body_availability|sensitivity|57|https://www.inceptionlabs.ai/blog/introducing-mercury-2-5|13:44|Official availability plus company press release syndicated September 8; archived page itself lacks explicit date.
inception-mercury3|Inception Labs|2026-10-16|Mercury 3|api_release|closed_candidate|text|epoch_date_body_availability|sensitivity|25|https://www.inceptionlabs.ai/blog/introducing-mercury-3|11:46|Official availability body, date from Epoch; independent date verification pending.
openai-cua|OpenAI|2025-01-23|Computer-Using Agent (Operator)|hosted_research_preview|closed_candidate|agent_system|visible_article_date|sensitivity|594|https://openai.com/index/computer-using-agent/|16:72|Research preview through hosted Operator, API future at publication.
openai-codex1|OpenAI|2025-05-16|codex-1|hosted_release|closed_candidate|coding|visible_article_date|primary|429|https://openai.com/index/introducing-codex/|16:19|Hosted Codex access; distinct from codex-mini API.
openai-codex-spark|OpenAI|2026-02-12|GPT-5.3-Codex-Spark|hosted_research_preview|closed_candidate|coding|visible_article_date|primary|201|https://openai.com/index/introducing-gpt-5-3-codex-spark/|16:50|ChatGPT Pro Codex research preview; not unrestricted API.
google-gemini25-computer-use|Google|2025-10-07|Gemini 2.5 Computer Use|api_preview|closed_candidate|agent_specialized|article_metadata_date|sensitivity|281|https://blog.google/technology/google-deepmind/gemini-computer-use-model/|226:265|Public API preview of specialized derivative.
google-gemini-robotics-er15|Google|2025-09-25|Gemini Robotics-ER 1.5|api_release|closed_candidate|robotics_specialized|visible_article_date|sensitivity|293|https://deepmind.google/discover/blog/gemini-robotics-15-brings-ai-agents-into-the-physical-world/|18:28|ER model via Gemini API; full Robotics 1.5 only select partners.
upstage-solar-pro-preview|Upstage|2024-09-11|Solar Pro Preview|open_model_api_preview_reported|open_weight_family|text|visible_article_date|sensitivity|775|https://www.upstage.ai/news/solar-pro-preview|23:30|Developer describes open-source preview and free API; exact weight-download first day not established.
voyage-code3|Voyage AI|2024-12-04|voyage-code-3|api_release|weight_status_uncertain|embedding|article_metadata_date|out_of_scope|667|https://blog.voyageai.com/2024/12/04/voyage-code-3/|71:73|Embedding model available; excluded from generative-token basket analysis.
voyage-3-large|Voyage AI|2025-01-07|voyage-3-large|api_release|weight_status_uncertain|embedding|article_metadata_date|out_of_scope|617|https://blog.voyageai.com/2025/01/07/voyage-3-large/|51:60|Embedding model, separate modality.
voyage35|Voyage AI|2025-05-20|voyage-3.5 / lite|api_release|weight_status_uncertain|embedding|article_metadata_date|out_of_scope|424|https://blog.voyageai.com/2025/05/20/voyage-3-5/|46:50|Embedding model, separate modality.
cohere-embed4|Cohere|2025-04-15|Embed 4|api_release|weight_status_uncertain|embedding|article_metadata_date|out_of_scope|476|https://cohere.com/blog/embed-4|247:250|Embedding service separate from generative-token basket.
cohere-rerank35|Cohere|2024-12-02|Rerank 3.5|api_release|weight_status_uncertain|reranker|article_metadata_date|out_of_scope|673|https://cohere.com/blog/rerank-3pt5|243:243|Ranking service separate from generation.
""".strip()
rows=[]
for line in R.splitlines():
 id,org,d,model,stage,weights,scope,basis,disp,ids,url,span,note=line.split('|')
 dt.date.fromisoformat(d);assert all(i in c for i in ids.split(';') if i)
 raw_hash='';text_hash='';span_hash='';source_table='official_web_review_no_raw_archive'
 if span:
  n,cache,raw_hash=receipts[url];b=gzip.decompress((CACHE/cache/(sha(url.encode())[:24]+'.html.gz')).read_bytes());assert sha(b)==raw_hash
  t=Text();t.feed(b.decode(errors='replace'));ls=[' '.join(x.split()) for x in ''.join(t.parts).splitlines() if x.strip()]
  lo,hi=map(int,span.split(':'));assert 1<=lo<=hi<=len(ls)
  text_hash=sha('\n'.join(ls).encode());span_hash=sha('\n'.join(ls[lo-1:hi]).encode());source_table=f'collection_{n:02d}'
 rows.append({'event_id':id,'organization':org,'event_date':d,'model_family':model,'access_stage':stage,'weight_status_at_event':weights,'model_scope':scope,'date_basis':basis,'analysis_disposition':disp,'candidate_context_ids':ids,'source_url':url,'source_table':source_table,'raw_source_sha256':raw_hash,'normalized_text_sha256':text_hash,'source_line_range':span,'source_line_sha256':span_hash,'evidence_note':note})
rows.sort(key=lambda r:(r['event_date'],r['event_id']))
assert len(rows)==len({r['event_id'] for r in rows})
base=read('data/collection_17/updated_event_register.csv');cp18=read('data/collection_18/reviewed_service_events.csv')
assert not {r['event_id'] for r in rows}&{r['event_id'] for r in base+cp18}
# Candidate-level contextual coverage, not independent historical availability confirmation.
q=read('data/collection_18/closed_access_candidate_queue.csv.gz')
by=collections.defaultdict(list)
for r in rows:
 for i in r['candidate_context_ids'].split(';'):
  if i:by[i].append(r['event_id'])
for r in q:
 r['collection20_context_ids']=';'.join(by[r['source_row']])
 r['context_reviewed_in_18_or_20']=bool(r['new_reviewed_event_context_ids'] or r['collection20_context_ids'])
prior=sum(bool(r['new_reviewed_event_context_ids']) for r in q);after=sum(r['context_reviewed_in_18_or_20'] for r in q)
# Only primary and sensitivity language events enter a broad descriptive view.
# Out-of-scope and unknown-family/by-date events stay separate.
eligible=[r for r in rows if r['analysis_disposition'] in ('primary','sensitivity')]
manifest={'new_records':len(rows),'analysis_disposition_counts':dict(collections.Counter(r['analysis_disposition'] for r in rows)),'organizations':dict(collections.Counter(r['organization'] for r in rows)),'new_service_or_download_related_records':len(eligible),'new_source_body_hash_records':sum(bool(r['raw_source_sha256']) for r in rows),'new_web_only_records':sum(not r['raw_source_sha256'] for r in rows),'epoch_access_candidates':len(q),'context_coverage_cp18':prior,'context_coverage_cp18_or_20':after,'new_context_candidates':after-prior,'limits':'Candidate context only; not exact variant-level coverage. Some sources confirm availability but not independently the day (Epoch date), and stages/weights may be uncertain. Only explicit primary rows may enter narrow analysis; scope categories and source-date basis must be preserved. No direct causal estimate.'}
manifest['outputs']=[write('additional_service_review.csv',rows),write('access_candidate_context_queue.csv.gz',q)]
(OUT/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n');print(json.dumps(manifest,indent=2))
