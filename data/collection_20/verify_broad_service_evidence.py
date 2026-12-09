"""Check frozen source receipts, stage/scope classifications and context counts."""
from pathlib import Path
import csv,gzip,io,json,hashlib,collections,datetime as dt,re
p=Path(__file__).resolve().parent;root=p.parents[1];m=json.loads((p/'manifest.json').read_text())
def read(f):
 b=f.read_bytes()
 if f.suffix=='.gz':b=gzip.decompress(b)
 return list(csv.DictReader(io.StringIO(b.decode())))
sha=lambda b:hashlib.sha256(b).hexdigest()
for f in m['outputs']:
 q=p/f['file'];assert sha(q.read_bytes())==f['sha256'] and len(read(q))==f['rows']
r=read(p/'additional_service_review.csv');q=read(p/'access_candidate_context_queue.csv.gz')
assert len(r)==40==len({x['event_id'] for x in r})
assert dict(collections.Counter(x['analysis_disposition'] for x in r))==m['analysis_disposition_counts']=={'primary':18,'sensitivity':17,'out_of_scope':5}
old=read(root/'data/collection_17/updated_event_register.csv')+read(root/'data/collection_18/reviewed_service_events.csv')
assert not {x['event_id'] for x in r}&{x['event_id'] for x in old}
ids={x['source_row'] for x in read(root/'data/collection_06/epoch_candidate_ledger.csv.gz')}
receipts={}
for n in (9,11):
 for x in read(root/f'data/collection_{n:02d}/announcement_page_receipts.csv.gz'):
  if x['status']=='200':receipts[x['source_url']]=(f'collection_{n:02d}',x['raw_sha256'])
by=collections.defaultdict(set)
for x in r:
 assert dt.date.fromisoformat(x['event_date']) and set(x['candidate_context_ids'].split(';'))<=ids
 for i in x['candidate_context_ids'].split(';'):by[i].add(x['event_id'])
 if x['raw_source_sha256']:
  assert (x['source_table'],x['raw_source_sha256'])==receipts[x['source_url']]
  assert re.fullmatch(r'[0-9a-f]{64}',x['normalized_text_sha256']) and re.fullmatch(r'[0-9a-f]{64}',x['source_line_sha256'])
 else:assert x['source_table']=='official_web_review_no_raw_archive' and not x['source_line_range']
assert sum(bool(x['raw_source_sha256']) for x in r)==35
assert len(q)==284==len({x['source_row'] for x in q})
for x in q:
 assert set(filter(None,x['collection20_context_ids'].split(';')))==by[x['source_row']]
 assert (x['context_reviewed_in_18_or_20']=='True')==bool(x['new_reviewed_event_context_ids'] or x['collection20_context_ids'])
assert sum(x['context_reviewed_in_18_or_20']=='True' for x in q)==130
print('PASS: 40 new reviewed records, source links, stage/scope groups, 284 candidate rows, 130 linked contexts')
