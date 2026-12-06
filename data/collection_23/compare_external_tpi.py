"""Use only the frozen CP22 TPI cache for aggregate comparison, not redistribution.
External raw values remain local; no TPI release-effect analysis or splicing.
"""
import csv,gzip,hashlib,json,math,statistics as st,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];OUT=Path(__file__).resolve().parent
cache=Path(sys.argv[1])
sha=lambda b:hashlib.sha256(b).hexdigest()
audit=json.loads((ROOT/'data/collection_22/tpi_audit.json').read_text())
raw=(cache/'TPISnapshot.json').read_bytes()
assert sha(raw)==audit['acquisition']['TPISnapshot']['sha256']
all_tpi=json.loads(raw)
tpi={x['week_ending']:float(x['tpi_value']) for x in all_tpi if '2026-05-15'<=x['week_ending']<='2026-11-27'}
assert len(tpi)==29 and all(math.isfinite(v) and v>0 for v in tpi.values())
rows=[x for x in csv.DictReader(gzip.open(OUT/'catalog_decomposition.csv.gz','rt')) if x['frequency']=='weekly_friday' and float(x['input_share'])==.7]
dates=sorted(tpi);assert dates==[x['catalog_date'] for x in rows]
def signs(a,eps=1e-9):return 1 if a>eps else -1 if a< -eps else 0
def logrets(a):return [100*math.log(b/c) for c,b in zip(a,a[1:])]
ext=[tpi[d] for d in dates];er=logrets(ext)
# Publish only derived aggregate comparisons; no external per-date values/returns.
fields=('matched_provider_index','matched_key_index','all_provider_index','all_key_index')
comparisons=[]
for f in fields:
 v=[float(x[f]) for x in rows];lr=logrets(v)
 comparisons.append({'litellm_series':f,'n_common_levels':len(v),'n_return_intervals':len(lr),'litellm_cumulative_change_pct':100*(v[-1]/v[0]-1),'difference_litellm_minus_tpi_cumulative_pp':100*(v[-1]/v[0]-ext[-1]/ext[0]),'pearson_log_return_descriptive':st.correlation(lr,er) if st.pstdev(lr)>0 and st.pstdev(er)>0 else None,'same_sign_including_both_zero':sum(signs(a)==signs(b) for a,b in zip(lr,er)),'opposite_nonzero_sign':sum(signs(a)*signs(b)==-1 for a,b in zip(lr,er)),'one_zero_one_nonzero':sum((signs(a)==0)!=(signs(b)==0) for a,b in zip(lr,er)),'mean_abs_return_difference_log_pp':st.fmean(abs(a-b) for a,b in zip(lr,er))})
m={'status':'date_aligned_descriptive_comparison_only','source_url':'https://tokenpriceindex.com/data','methodology_url':'https://tokenpriceindex.com/methodology','tpi_snapshot_cache_sha256':sha(raw),'litellm_decomposition_sha256':sha((OUT/'catalog_decomposition.csv.gz').read_bytes()),'common_friday_labels':len(dates),'first':dates[0],'last':dates[-1],'formal_weekly_intervals':len(er),'input_share':.7,'comparisons':comparisons,'limitations':['TPI is variable-member equal-model basket; LiteLLM exact keys and provider labels can differ from models/organizations.','Same Friday date label, not synchronized intraday capture or effective tariff time.','TPI historical membership and correction booking unresolved; comparison is not historical validation or event-effect estimation.','Earlier 20 irregular TPI dates and December 4 outside frozen CP05 history excluded.','TPI raw observations remain outside public repo (CC BY-NC 4.0 source); only aggregate diagnostic statistics published. Correlations are descriptive with temporal dependence.']}
(OUT/'tpi_overlap_diagnostic.json').write_text(json.dumps(m,indent=2)+'\n')
print(json.dumps(m,indent=2))
