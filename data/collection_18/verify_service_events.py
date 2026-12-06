"""Verify frozen service records and optional locally cached source bytes."""
import csv,gzip,hashlib,io,json,collections,datetime as dt,re,sys
from pathlib import Path
p=Path(__file__).resolve().parent;root=p.parents[1];m=json.loads((p/'manifest.json').read_text())
def sha(b):return hashlib.sha256(b).hexdigest()
def read(f):
 b=f.read_bytes()
 if f.suffix=='.gz':b=gzip.decompress(b)
 return list(csv.DictReader(io.StringIO(b.decode())))
for x in m['outputs']:
 f=p/x['file'];assert sha(f.read_bytes())==x['sha256'] and len(read(f))==x['rows']
r=read(p/'reviewed_service_events.csv');old=read(p/'prior_service_weight_status.csv');q=read(p/'closed_access_candidate_queue.csv.gz')
base=read(root/'data/collection_17/updated_event_register.csv')
assert len(r)==112==len({x['event_id'] for x in r})
assert not {x['event_id'] for x in r}&{x['event_id'] for x in base}
assert len(old)==30 and {x['event_id'] for x in old}=={x['event_id'] for x in base if x['cohort']=='api_hosted'}
assert len(q)==284==len({x['source_row'] for x in q})
ids={x['source_row'] for x in read(root/'data/collection_06/epoch_candidate_ledger.csv.gz')}
assert sha((p/'source_receipts.json').read_bytes())==m['source_receipts_sha256']
rc={x['source_id']:x for x in json.loads((p/'source_receipts.json').read_text())}
cache=Path(sys.argv[1]) if len(sys.argv)>1 else None
for x in r:
 d=dt.date.fromisoformat(x['event_date']);assert dt.date(2024,6,1)<=d<=dt.date(2026,12,6)
 assert x['source_url'].startswith('https://')
 assert set(filter(None,x['candidate_context_ids'].split(';')))<=ids
 if x['source_id']=='web_review_only':
  assert not x['raw_source_sha256'] and not x['source_line_sha256']
 else:
  s=rc[x['source_id']];assert s['status']==200 and x['source_url']==s['final_url']
  assert x['raw_source_sha256']==s['sha256'] and re.fullmatch(r'[a-f0-9]{64}',x['source_line_sha256'])
  a,b=map(int,x['source_line_range'].split(':'));assert 1<=a<=b<=s['text_lines']
  if cache:
   raw=gzip.decompress((cache/(x['source_id']+'.html.gz')).read_bytes())
   txt=(cache/(x['source_id']+'.txt')).read_bytes()
   assert sha(raw)==s['sha256'] and sha(txt)==s['normalized_text_sha256']
   assert sha('\n'.join(txt.decode().splitlines()[a-1:b]).encode())==x['source_line_sha256']
new=[x for x in r if x['access_stage']!='announcement_only']
assert len(new)==111
assert dict(collections.Counter(x['weight_status_at_event'] for x in old+new))==m['total_service_weight_status_counts']
closed=[x for x in old+new if x['weight_status_at_event'] in ('closed_candidate','proprietary_explicit')]
assert len(closed)==118 and len({x['org_day_cluster'] for x in closed})==110
assert sum(bool(x['new_reviewed_event_context_ids']) for x in q)==85
print('PASS: 112 new records, 30 prior service annotations, 284 candidates, receipt/line links and 118 closed-candidate/proprietary records')
if cache:print('PASS: archived raw HTML/text/line-span hashes independently checked')
