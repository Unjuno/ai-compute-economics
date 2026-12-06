"""Verify frozen index arithmetic, event mappings, coverage and source identity."""
import csv,gzip,io,json,hashlib,collections,math,datetime as dt
from pathlib import Path
p=Path(__file__).resolve().parent;root=p.parents[1]
m=json.loads((p/'manifest.json').read_text());data={}
for name,h in m['input_hashes'].items():assert hashlib.sha256((root/name).read_bytes()).hexdigest()==h
for f in m['outputs']:
 b=(p/f['file']).read_bytes();assert hashlib.sha256(b).hexdigest()==f['sha256']
 if f['file'].endswith('.gz'):b=gzip.decompress(b)
 r=list(csv.DictReader(io.StringIO(b.decode())));assert len(r)==f['rows'];data[f['file']]=r
D=dt.date.fromisoformat
close=lambda a,b:math.isclose(float(a),float(b),rel_tol=1e-11,abs_tol=1e-10)
for f,n in [('weekly_token_index.csv',131),('month_start_token_index.csv',30)]:
 r=data[f];assert len(r)==n*4
 for alpha in ('0.0','0.5','0.75','1.0'):
  rows=[x for x in r if x['input_share']==alpha];assert len(rows)==n
  assert rows[0]['link_status']=='base' and close(rows[0]['provider_balanced_index'],100)
  for a,b in zip(rows,rows[1:]):
   assert D(b['asof_date'])>D(a['asof_date'])
   assert b['previous_asof_date']==a['asof_date']
   assert b['link_status']=='matched' and int(b['matched_keys'])>=20 and int(b['matched_provider_labels'])>=3
   assert close(float(a['provider_balanced_index'])*(1+float(b['provider_balanced_link_pct'])/100),b['provider_balanced_index'])
   assert sum(int(b[k]) for k in ('cut_keys','rise_keys','unchanged_keys'))==int(b['matched_keys'])
events=data['aligned_event_register.csv']
assert len(events)==117==len({x['event_id'] for x in events})
assert collections.Counter(x['cohort'] for x in events)=={'open_weight':94,'api_hosted':22,'by_date_only':1}
for e in events:
 d=D(e['event_date']);assert D(e['week_ending'])==d+dt.timedelta(days=6-d.weekday())
weeks=data['weekly_price_event_panel.csv'];assert len(weeks)==131==len({x['week_ending'] for x in weeks})
assert sum(int(x['open_event_records']) for x in weeks)==92
assert sum(int(x['api_hosted_event_records']) for x in weeks)==22
assert sum(bool(int(x['open_event_records'])) for x in weeks)==68
assert sum(bool(int(x['api_hosted_event_records'])) for x in weeks)==20
w={x['week_ending']:x for x in weeks}
for x in data['paired_weekly_event_windows.csv.gz']:
 a,b=x['baseline_week_ending'],x['target_week_ending'];h=int(x['horizon_weeks_after_event_week'])
 path=[str(D(a)+dt.timedelta(days=7*i)) for i in range(h+2)]
 assert path[-1]==b and D(a)+dt.timedelta(days=7)==D(x['event_week_ending'])
 tg=all(d in w for d in path)
 gkey='gpu_h100_'+x['gpu_source']+'_index';gg=all(d in w and bool(w[d][gkey]) for d in path)
 assert (x['token_window_available']=='True')==tg
 assert (x['gpu_window_available']=='True')==gg
 assert (x['paired']=='True')==(tg and gg)
 if tg:assert close(x['token_change_pct'],100*(float(w[b]['token_index_75'])/float(w[a]['token_index_75'])-1))
 else:assert not x['token_change_pct']
 if gg:assert close(x['gpu_change_pct'],100*(float(w[b][gkey])/float(w[a][gkey])-1))
 else:assert not x['gpu_change_pct']
for s in m['windows_summary']:
 rows=[x for x in data['paired_weekly_event_windows.csv.gz'] if x['cohort']==s['cohort'] and x['gpu_source']==s['gpu_source'] and int(x['horizon_weeks_after_event_week'])==s['horizon_weeks_after_event_week']]
 pp=[x for x in rows if x['paired']=='True']
 assert len(rows)==s['event_weeks'] and len(pp)==s['paired_weeks'] and sum(int(x['event_records']) for x in pp)==s['records_in_paired_weeks']
mt=data['mittal_month_start_alignment.csv'];assert len(mt)==108
assert len({x['month_start'] for x in mt})==27
assert len({x['gpu_segment'] for x in mt})==4
for x in mt:assert D(x['month_start'])-D(x['token_asof_prior_month_end'])==dt.timedelta(days=1)
print('PASS: input/output hashes; 130 weekly and 29 monthly links per scenario; 117 event records; complete windows; 108 monthly alignments')
