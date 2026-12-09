"""Independent CP29 verification from frozen raw price runs/evidence.
Optional cache checks full boundary graph, exact raw bytes and metadata flags.
Does not prove market rates, source author correctness or causal identification.
"""
from pathlib import Path
import argparse,csv,gzip,io,json,hashlib,math,collections,statistics as st,datetime as dt
import numpy as np
ROOT=Path(__file__).resolve().parents[2];OUT=Path(__file__).resolve().parent
ap=argparse.ArgumentParser();ap.add_argument('--cache-root',type=Path);args=ap.parse_args()
D=dt.date.fromisoformat;DAY=dt.timedelta(days=1);W=7*DAY
sha=lambda b:hashlib.sha256(b).hexdigest()
def read(n):
 b=(ROOT/n).read_bytes()
 if n.endswith('.gz'):b=gzip.decompress(b)
 return list(csv.DictReader(io.StringIO(b.decode())))
def loc(n):return read('data/collection_29/'+n)
def j(n):return json.loads((OUT/n).read_text())
def near(a,b,tol=4e-7):assert math.isclose(float(a),float(b),abs_tol=tol,rel_tol=1e-9),(a,b)
def yes(x):return x=='True'
def key(r):return r['week_ending'],r['model_key']
bm,em,am=[j(n) for n in ('boundary_manifest.json','evidence_manifest.json','analysis_manifest.json')]
for m in (bm,em,am):
 for n,h in m['input_hashes'].items():assert sha((ROOT/n).read_bytes())==h,n
 for f in m['outputs']:
  b=(OUT/f['file']).read_bytes();assert sha(b)==f['sha256'] and len(b)==f['bytes'] and len(loc(f['file']))==f['rows']
A={key(r):r for r in read('data/collection_28/extended_repricing_ledger.csv.gz')}
B={key(r):r for r in loc('repricing_evidence_29.csv.gz')}
assert len(A)==len(B)==712 and set(A)==set(B)
for k,r in A.items():assert all(B[k][f]==v for f,v in r.items())
bound=loc('first_parent_boundaries.csv');assert len(bound)==20
selected=sorted([r for r in A.values() if r['has_any_context']=='False'],key=lambda r:(-abs(float(r['weighted_contribution_log_pp'])),r['week_ending'],r['model_key']))[:20]
assert [key(r) for r in selected]==[key(r) for r in bound]
br={x['commit']:x for x in bm['raw_receipts']};bp={x['graph_pos_ascending']:x['commit'] for x in bm['raw_receipts']}
assert len(br)==len(bp)==88 and all(x['status']=='valid_json' for x in br.values())
pinned={r['week_ending_utc']:r for r in json.loads(gzip.decompress((ROOT/'data/collection_25/first_parent_snapshot_manifest.json.gz').read_bytes()))}
if args.cache_root:
 cache=args.cache_root
 fp=cache/'upstream_first_parent_cache';b=(fp/'first_parent_graph.txt').read_bytes();assert sha(b)==bm['graph_sha256']
 G=list(reversed([x.split() for x in b.decode().splitlines()]));assert len(G)==20546 and all(G[i+1][2]==G[i][0] for i in range(len(G)-1))
 raw={}
 for id,x in br.items():
  b=gzip.decompress((cache/'boundary29_cache'/(id+'.json.gz')).read_bytes());assert sha(b)==x['raw_sha256'] and len(b)==x['bytes']
  raw[id]=json.loads(b);assert G[x['graph_pos_ascending']][0]==id
def value(v,r,s):
 try:return v['litellm_provider']==r['provider'] and v['mode']==r['mode'] and all(math.isclose(float(v[f+'_cost_per_token'])*1e6,float(r[s+'_'+f+'_usd_mtok']),abs_tol=1e-10,rel_tol=1e-10) for f in ('input','output'))
 except (KeyError,TypeError,ValueError):return False
for x in bound:
 r=A[key(x)];d=D(x['week_ending']);lo=br[x['initial_prior_commit']]['graph_pos_ascending'];hi=br[x['initial_current_commit']]['graph_pos_ascending']
 assert x['initial_prior_commit']==pinned[str(d-W)]['source_commit'] and x['initial_current_commit']==pinned[str(d)]['source_commit']
 assert hi-lo==int(x['initial_graph_distance'])
 if args.cache_root:
  assert value(raw[x['initial_prior_commit']].get(x['model_key']),r,'prior') and value(raw[x['initial_current_commit']].get(x['model_key']),r,'current')
 for z in json.loads(x['search_steps_json']):
  mid=(lo+hi)//2;assert mid==z['pos'] and z['matches_current'] is not None
  if args.cache_root:assert value(raw[bp[mid]].get(x['model_key']),r,'current')==z['matches_current']
  if z['matches_current']:hi=mid
  else:lo=mid
 assert hi-lo==1 and bp[lo]==x['boundary_prior_commit'] and bp[hi]==x['boundary_current_commit']
 assert x['status']=='adjacent_boundary_found'
 if args.cache_root:
  assert not value(raw[bp[lo]].get(x['model_key']),r,'current') and value(raw[bp[hi]].get(x['model_key']),r,'current')
  assert value(raw[bp[lo]].get(x['model_key']),r,'prior')==yes(x['exact_weekly_prior_pair_at_boundary'])
assert sum(yes(x['exact_weekly_prior_pair_at_boundary']) for x in bound)==16
ex=loc('boundary_expanded_matches.csv');assert len(ex)==31==len({key(r) for r in ex})
edges={(r['week_ending'],r['boundary_prior_commit'],r['boundary_current_commit']) for r in bound}
for r in ex:
 t=A[key(r)];assert t['has_any_context']=='False' and (r['week_ending'],r['prior_commit'],r['current_commit']) in edges
 for f in ('input','output'):
  near(r['boundary_current_'+f+'_usd_mtok'],t['current_'+f+'_usd_mtok'],1e-8)
  if yes(r['both_weekly_pairs_exact']):near(r['boundary_prior_'+f+'_usd_mtok'],t['prior_'+f+'_usd_mtok'],1e-8)
 if args.cache_root:
  for side,id in [('prior',r['prior_commit']),('current',r['current_commit'])]:
   v=raw[id][r['model_key']];assert v['litellm_provider']==t['provider'] and v['mode']==t['mode']
   for f in ('input','output'):
    near(float(v[f+'_cost_per_token'])*1e6,r['boundary_'+side+'_'+f+'_usd_mtok'],1e-8)
    assert str(v.get(f+'_cost_per_character',''))==r['boundary_'+side+'_character_'+f+'_usd']
assert sum(yes(r['both_weekly_pairs_exact']) for r in ex)==27
# Full enumeration of reuse on exact edges with raw cache, not just examples.
if args.cache_root:
 found=set()
 for d,a,b in edges:
  for k,r in A.items():
   if k[0]!=d or r['has_any_context']!='False':continue
   if value(raw[a].get(k[1]),r,'prior') and value(raw[b].get(k[1]),r,'current'):found.add((k,a,b))
 assert found=={(key(r),r['prior_commit'],r['current_commit']) for r in ex if yes(r['both_weekly_pairs_exact'])}
official={r['source_id']:r for r in j('official_source_receipts.json')};assert len(official)==23
sp=loc('official_source_spans.csv');assert len(sp)==21
if args.cache_root:
 oc=args.cache_root/'official_tariff29_cache'
 for id,r in official.items():
  b=gzip.decompress((oc/(id+'.html.gz')).read_bytes());t=(oc/(id+'.txt')).read_bytes()
  assert len(b)==r['bytes'] and sha(b)==r['sha256'] and sha(t)==r['normalized_text_sha256']
 for r in sp:
  s=official[r['source_id']];ls=(oc/(r['source_id']+'.txt')).read_text().splitlines()
  a,b=map(int,(r['line_start'],r['line_end']));assert sha('\n'.join(ls[a-1:b]).encode())==r['span_sha256'] and r['raw_sha256']==s['sha256']
cases={r['case_id']:r for r in loc('official_tariff_cases.csv')};assert len(cases)==17
links=loc('official_case_key_links.csv');assert len(links)==29 and len({key(r) for r in links})==29
for r in cases.values():assert set(r['source_ids'].split(';'))<=set(official)
for r in links:
 a=A[key(r)];c=cases[r['case_id']]
 assert c['evidence_grade']==r['evidence_grade'] and c['reported_date']==r['reported_date']
 for side in ('prior','current'):
  for f in ('input','output'):
   v=c['catalogue_'+side+'_'+f+'_usd_mtok']
   if v:near(a[side+'_'+f+'_usd_mtok'],v)
 if r['catalog_week_minus_reported_day']:
  z=(D(r['week_ending'])-D(r['reported_date'])).days
  assert z==int(r['catalog_week_minus_reported_day']) and z-6==int(r['min_calendar_day_difference'])
assert sum(yes(r['same_fixed_revision_eligible']) for r in links)==1
assert sum(yes(r['named_standard_rate_eligible']) for r in links)==3
# Reconstruct eligible positive keys from frozen inputs.
P=collections.defaultdict(dict)
for y in (2024,2025,2026):
 for r in read(f'data/collection_25/first_parent_price_runs_{y}.csv.gz'):
  if r['price_status']!='positive_listed':continue
  a,b=D(r['first_week_ending']),D(r['last_week_ending']);k=(r['model_key'],r['provider'],r['mode'])
  v=.75*float(r['input_usd_per_million_tokens'])+.25*float(r['output_usd_per_million_tokens'])
  while a<=b:P[a][k]=v;a+=W
assert len(P)==131 and sum(map(len,P.values()))==167717
F=loc('comparability_flags.csv.gz');assert len(F)==2070
flags={}
def classify(mod,ep,k):
 name,provider,mode=k
 c=provider=='vertex_ai-language-models' and ('gemini-1.5' in name.lower() or name in ('gemini-1.0-pro','gemini-1.0-pro-001','gemini-1.0-pro-002','gemini-pro'))
 n=isinstance(mod,list) and bool(mod) and 'text' not in mod
 e=isinstance(ep,list) and bool(ep) and all(v in ('/v1/realtime','realtime') for v in ep)
 return {s for s,b in [('char',c),('nontext',n),('realtime',e)] if b}
for r in F:
 d=D(r['catalog_date']);k=(r['model_key'],r['provider'],r['mode']);assert k in P[d] and (d,k) not in flags
 s=classify(json.loads(r['output_modalities_json']),json.loads(r['endpoints_json']),k)
 assert s=={x for x,y in [('char','vertex_legacy_character_family'),('nontext','explicit_nontext_output_only'),('realtime','realtime_only_endpoint_list')] if yes(r[y])} and s
 flags[d,k]=s
if args.cache_root:
 actual={};present=0
 for d,v in P.items():
  m=pinned[str(d)];b=gzip.decompress((args.cache_root/'upstream_first_parent_cache/raw'/(m['source_commit']+'.json.gz')).read_bytes());assert sha(b)==m['raw_sha256'];z=json.loads(b)
  for k in v:
   r=z[k[0]];mod,ep=r.get('supported_output_modalities'),r.get('supported_endpoints');s=classify(mod,ep,k)
   present+=isinstance(mod,list) and bool(mod)
   if s:actual[d,k]=s
 assert actual==flags and present==13814
# Exact source flags, no-context accounting, and new selected masks.
ctx={key(r) for r in ex};oc={key(r):r['case_id'] for r in links}
fix28={k for k,r in A.items() if yes(r['combined_fix_neutralization']) or yes(r['additional_fix_sensitivity'])}
newfix={('2026-11-08','azure_ai/jais-30b-chat'),('2026-06-21','command-r7b-12-2024'),('2026-01-25','groq/openai/gpt-oss-20b')}
delay={k for k,r in A.items() if yes(r['delayed_listing_sensitivity'])}
for k,r in B.items():
 d=D(k[0]);v=(k[1],r['provider'],r['mode']);s=flags.get((d,v),set())|flags.get((d-W,v),set())
 s2={'character' if x=='char' else x for x in s}
 assert set(filter(None,r['cp29_scope_flags'].split(';')))==s2
 assert yes(r['cp29_boundary_context'])==(k in ctx) and r['cp29_official_case_id']==oc.get(k,'')
 assert yes(r['cp29_additional_fix_sensitivity'])==(k in newfix)
 assert yes(r['cp29_any_context'])==(yes(r['has_any_context']) or k in ctx or k in oc or bool(s))
 assert yes(r['cp29_new_context'])==(not yes(r['has_any_context']) and yes(r['cp29_any_context']))
assert sum(yes(r['cp29_new_context']) for r in B.values())==46
assert sum(yes(r['cp29_any_context']) for r in B.values())==405
near(em['gross_abs_context_share'],sum(abs(float(r['weighted_contribution_log_pp'])) for r in B.values() if yes(r['cp29_any_context']))/sum(abs(float(r['weighted_contribution_log_pp'])) for r in B.values()))
pending=collections.defaultdict(list)
for r in B.values():
 if not yes(r['cp29_any_context']):pending[r['week_ending'],r['provider']].append(r)
priority=loc('remaining_priority.csv');assert len(priority)==len(pending) and sum(int(x['remaining_keys']) for x in priority)==307
for r in priority:
 a=pending[r['week_ending'],r['provider']];assert int(r['remaining_keys'])==len(a)
 near(r['gross_abs_log_pp'],sum(abs(float(x['weighted_contribution_log_pp'])) for x in a))
assert len(fix28)==146 and len(delay)==42 and not(fix28&newfix or delay&newfix or delay&fix28)
fix=fix28|newfix
modes={'raw':(set(),set()),'fix28':(fix28,set()),'fix29':(fix,set()),'fix29_delay':(fix|delay,set()),'exclude_legacy_character':(set(),{'char'}),'exclude_nontext_realtime':(set(),{'nontext','realtime'}),'exclude_all_flagged':(set(),{'char','nontext','realtime'}),'fix29_exclude_all':(fix,{'char','nontext','realtime'}),'fix29_delay_exclude_all':(fix|delay,{'char','nontext','realtime'})}
Y=collections.defaultdict(dict);cum=collections.defaultdict(float);per={}
Q=loc('comparability_weekly_sensitivity.csv');assert len(Q)==130
for r in Q:
 d=D(r['week_ending']);a,b=P[d-W],P[d];C=a.keys()&b.keys()
 x={k:100*(math.log(b[k])-math.log(a[k])) for k in C}
 def f(k):return flags.get((d,k),set())|flags.get((d-W,k),set())
 def link(ks,mask):
  den=collections.Counter(k[1] for k in ks)
  return sum((0 if (str(d),k[0]) in mask else x[k])/(len(den)*den[k[1]]) for k in ks),len(den)
 assert int(r['matched_keys'])==len(C)
 for name,(mask,exc) in modes.items():
  K={k for k in C if not f(k)&exc};v,n=link(K,mask)
  Y[name][d]=v;cum[name]+=v
  near(r[name+'_log_pp'],v);near(r[name+'_index'],100*math.exp(cum[name]/100));assert int(r[name+'_remaining_keys'])==len(K) and int(r[name+'_remaining_provider_labels'])==n
 for pr in ('openai','anthropic','gemini'):per[pr,d]=link({k for k in C if k[1]!=pr},set())[0]
# Independent QR and explicit calendar-distance kernel; fixed CP24 design.
D0=read('data/collection_24/baseline_design.csv.gz')
for r in loc('comparability_lag_sensitivity.csv'):
 rr=[x for x in D0 if x['sample']==r['sample'] and x['outcome']=='matched_provider'];names=[k for k in rr[0] if k not in ('sample','outcome','week_ending','outcome_log_pp')]
 X=np.asarray([[float(x[k]) for k in names] for x in rr]);ds=[D(x['week_ending']) for x in rr];y=np.array([Y[r['scenario']][d] for d in ds]);n,k=X.shape
 q,R=np.linalg.qr(X,mode='reduced');b=np.linalg.solve(R,q.T@y);e=y-X@b;ri=np.linalg.solve(R,np.eye(k));bread=ri@ri.T;z=X*e[:,None]
 a=np.array([k.startswith('open_lag') for k in names],float);c=np.array([k.startswith('closed_lag') for k in names],float);v=a-c
 near(r['open_log_pp'],a@b);near(r['closed_log_pp'],c@b);near(r['open_minus_closed_log_pp'],v@b);near(r['end_index'],100*math.exp(cum[r['scenario']]/100))
 t=np.array([(d-ds[0]).days//7 for d in ds]);dist=abs(t[:,None]-t[None,:])
 for L in (4,8):
  K=np.maximum(0,1-dist/(L+1));V=n/(n-k)*bread@z.T@K@z@bread
  near(r[f'difference_hac{L}_se'],math.sqrt(max(0,float(v@V@v))))
assert len(loc('comparability_lag_sensitivity.csv'))==18
rates=loc('dated_rate_sample.csv');assert len(rates)==5
for r in rates:
 c=cases[r['case_id']];d=D(r['reported_date']);o=D(r['catalogue_observed_week_ending'])
 assert D(r['reported_week_ending'])==d+(6-d.weekday())*DAY
 assert int(r['catalogue_day_interval_min'])==(o-d).days-6 and int(r['catalogue_day_interval_max'])==(o-d).days
 a=.75*float(c['catalogue_prior_input_usd_mtok'])+.25*float(c['catalogue_prior_output_usd_mtok'])
 b=.75*float(c['catalogue_current_input_usd_mtok'])+.25*float(c['catalogue_current_output_usd_mtok']);near(r['pair_blend75_change_pct'],100*(b/a-1))
assert sum(yes(r['strict_fixed_revision_eligible']) for r in rates)==1 and sum(yes(r['named_standard_rate_eligible']) for r in rates)==3
assert len({(r['provider'],r['reported_date']) for r in rates})==4
E=read('data/collection_21/harmonized_event_register.csv.gz')
G={D(r['period_end']):float(r['gpu_value']) for r in read('data/collection_23/source_period_panel.csv.gz') if r['gpu_source']=='gpu_economy_h100_reconstructed'}
wins=loc('dated_rate_context_windows.csv');assert len(wins)==16
for r in wins:
 a,b=map(D,(r['baseline_week_ending'],r['target_week_ending']));h=int(r['horizon_week_links']);ds=[a+i*W for i in range(1,h+1)];assert ds[-1]==b
 for col,mode in [('token_raw_pct','raw'),('token_scope_fix_sensitivity_pct','fix29_delay_exclude_all')]:near(r[col],100*math.expm1(sum(Y[mode][d] for d in ds)/100))
 near(r['token_other_provider_label_pct'],100*math.expm1(sum(per[r['provider'],d] for d in ds)/100))
 if all(d in G for d in [a,*ds]):near(r['gpu_reconstructed_h100_pct'],100*(G[b]/G[a]-1))
 else:assert not r['gpu_reconstructed_h100_pct']
 e=[x for x in E if str(a+DAY)<=x['event_date']<=str(b) and x['broad_role']!='out_of_scope']
 assert int(r['all_registered_event_records'])==len(e)
 for col,role in [('open_registered_org_days','open_weight_release'),('closed_candidate_registered_org_days','closed_service_candidate')]:assert int(r[col])==len({x['org_day_cluster'] for x in e if x['broad_role']==role})
print('PASS: 20 boundary searches/31 contexts (27 exact pairs); 712 inherited rows; 29 official key links; 2070 scope flags; 405 contexts; 130 index links; 18 QR/HAC4/8 fits; 5 rate cases and 16 context windows')
if args.cache_root:print('PASS: 88 boundary raw files, 23 page bodies and 21 source spans, full first-parent graph and 131 snapshot scope metadata')
