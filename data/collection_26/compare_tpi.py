"""External TPI aggregate comparison, both histories; raw external records remain local."""
from pathlib import Path
import csv,gzip,json,hashlib,math,statistics as st,sys
ROOT=Path(__file__).resolve().parents[2];OUT=Path(__file__).resolve().parent
cache=Path(sys.argv[1])
sha=lambda b:hashlib.sha256(b).hexdigest()
a=json.loads((ROOT/'data/collection_23/tpi_overlap_diagnostic.json').read_text())
raw=(cache/'TPISnapshot.json').read_bytes();assert sha(raw)==a['tpi_snapshot_cache_sha256']
external={r['week_ending']:float(r['tpi_value']) for r in json.loads(raw) if '2026-05-15'<=r['week_ending']<='2026-11-27'}
ds=sorted(external);assert len(ds)==29
def logrets(v):return [100*math.log(b/a) for a,b in zip(v,v[1:])]
def sign(x):return 1 if x>1e-9 else -1 if x< -1e-9 else 0
er=logrets([external[d] for d in ds])
rows=list(csv.DictReader(gzip.open(OUT/'other_cadence_indices.csv.gz','rt')))
result=[]
for h in ('legacy_path','first_parent'):
 q={r['catalog_date']:r for r in rows if r['history']==h and r['frequency']=='weekly_friday' and float(r['input_share'])==.7}
 assert sorted(q)==ds
 for col in ('matched_provider_index','matched_key_index','dynamic_provider_index','dynamic_key_index'):
  v=[float(q[d][col]) for d in ds];lr=logrets(v)
  res={'history':h,'series':col,'n_common_levels':29,'n_return_intervals':28,'litellm_cumulative_change_pct':100*(v[-1]/v[0]-1),'difference_litellm_minus_tpi_cumulative_pp':100*(v[-1]/v[0]-external[ds[-1]]/external[ds[0]]),'pearson_log_return_descriptive':st.correlation(lr,er),'same_sign_including_both_zero':sum(sign(a)==sign(b) for a,b in zip(lr,er)),'opposite_nonzero_sign':sum(sign(a)*sign(b)==-1 for a,b in zip(lr,er)),'one_zero_one_nonzero':sum((sign(a)==0)!=(sign(b)==0) for a,b in zip(lr,er)),'mean_abs_return_difference_log_pp':st.fmean(abs(a-b) for a,b in zip(lr,er))}
  if h=='legacy_path':
   old=next(x for x in a['comparisons'] if x['litellm_series']==col.replace('dynamic_','all_'))
   for k in ('litellm_cumulative_change_pct','difference_litellm_minus_tpi_cumulative_pp','pearson_log_return_descriptive','mean_abs_return_difference_log_pp'):assert math.isclose(res[k],old[k],abs_tol=1e-7)
  result.append(res)
o={'source':'https://tokenpriceindex.com/data','tpi_cache_sha256':sha(raw),'index_source_sha256':sha((OUT/'other_cadence_indices.csv.gz').read_bytes()),'common_dates':29,'input_share':.7,'first':ds[0],'last':ds[-1],'results':result,'limits':'Only aggregate external TPI comparisons; historical membership, correction booking and intra-day capture unknown. No raw TPI values published; no causal analysis or series splicing. Same 28 adjacent intervals, not independent observations.'}
(OUT/'tpi_history_comparison.json').write_text(json.dumps(o,indent=2)+'\n')
print(json.dumps(o,indent=2))
