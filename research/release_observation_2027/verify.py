"""CP62 saved-result arithmetic checks; raw replay is separate."""
import argparse, json, math
from pathlib import Path

def need(x,m):
    if not x:raise ValueError(m)
def near(x,y,m):
    need(math.isclose(x,y,rel_tol=1e-10,abs_tol=1e-9),m)
def pct(x):return 100*math.expm1(x)
def mean(x):return math.fsum(x)/len(x)
def median(x):
    x=sorted(x);return (x[(len(x)-1)//2]+x[len(x)//2])/2
def main():
    p=argparse.ArgumentParser();p.add_argument("--result",type=Path,default=Path(__file__).with_name("result.json"));p.add_argument("--cp61",type=Path,default=Path(__file__).resolve().parents[1]/"measurement_decomposition_2027"/"result.json");x=p.parse_args()
    r=json.loads(x.result.read_text());old=json.loads(x.cp61.read_text());a=r["analysis"];agg=a["aggregate"];c=r["cohort_month_audit"]
    checks=0;parts={};entry={};gone={};prev=356
    def acc(d,k,v):d[k]=d.get(k,0)+v
    need(len(a["monthly"])==18,"18 links")
    for t in a["monthly"]:
        need(t["n_start"]==prev,"chain count continuity");prev=t["n_end"]
        need(t["n_common"]+t["n_new"]==t["n_end"] and t["n_common"]+t["n_gone"]==t["n_start"],"counts")
        need(sum(t["entry_counts"].values())==t["n_new"] and sum(t["exit_counts"].values())==t["n_gone"],"partition")
        near(math.fsum(t["log_parts"].values()),t["overall_log"],"monthly sum")
        for k,v in t["entry_counts"].items():acc(entry,k,v)
        for k,v in t["exit_counts"].items():acc(gone,k,v)
        for k,v in t["log_parts"].items():acc(parts,k,v)
        checks+=4
    need(prev==1487 and entry==agg["entry_counts"] and gone==agg["exit_counts"],"aggregate counts")
    need(set(parts)==set(agg["log_parts"]),"part names")
    for k,v in parts.items():near(v,agg["log_parts"][k],"part sum");checks+=1
    near(math.fsum(parts.values()),agg["overall_log"],"telescoping sum")
    near(pct(parts["matched"]),agg["matched_chain_pct"],"chain return")
    near(pct(agg["overall_log"]),agg["overall_pct"],"overall return")
    near(agg["overall_pct"],old["endpoint_composition"]["3:1"]["overall_pct"],"CP61 overall")
    near(agg["matched_chain_pct"],old["matched_price_3to1"]["chain_pct"],"CP61 chain")
    checks+=5
    need(sum(a["model_timing_classes"].values())==a["first_observed_model_ids"],"first ID classes")
    need(a["first_observed_model_ids"]==1878 and a["first_observed_endpoint_keys"]==1878,"first IDs")
    models=a["near_release_models"];need(len(models)==224 and len({t["source_model_id"] for t in models})==224,"near cohort")
    for label,flag in (("source_open_weights",True),("source_not_open_weights",False)):
        rs=[m for m in models if m["open_weights"] is flag];g=a["near_release_groups"][label]
        need(len(rs)==g["models"] and sum(m["n_initial_keys"] for m in rs)==g["initial_keys"],"cohort sizes")
        for k in ("relative_incumbent_log","followup_1","followup_3"):
            ys=[m[k] for m in rs if m[k] is not None];v=g[k]
            need(len(ys)==v["n_models"],"cohort support");near(pct(mean(ys)),v["geometric_mean_relative_pct"],"cohort mean");near(pct(median(ys)),v["median_model_log_relative_pct"],"cohort median");checks+=3
    st=list(c["same_month_price"].values())+[c[k] for k in ("same_month_relative_incumbent","same_month_followup_1","same_month_followup_3")]
    for s in st:
        rows=s["strata"];ys=[m["open_minus_not_open_log"] for m in rows]
        need(len(rows)==s["common_strata"] and sum(y<0 for y in ys)==s["negative_strata"],"stratum count")
        need(sum(m["open_n"] for m in rows)==s["open_n"] and sum(m["not_open_n"] for m in rows)==s["not_open_n"],"stratum support")
        near(pct(mean(ys)),s["equal_stratum_open_vs_not_open_pct"],"stratum mean")
        near(pct(median(ys)),s["median_stratum_pct"],"stratum median")
        loo=[pct(mean(ys[:i]+ys[i+1:])) for i in range(len(ys))]
        near(min(loo),s["loo_pct_range"][0],"loo low");near(max(loo),s["loo_pct_range"][1],"loo high");checks+=6
    for v in (c["strict_quality_full"],c["strict_quality_global_overlap"]["fit"],c["strict_quality_within_stratum_overlap"]):
        g=v["gram"];dd,dq,qq,dy,qy=(g[k] for k in ("dd","dq","qq","dy","qy"));det=dd*qq-dq*dq
        need(det>0,"nonsingular")
        q=(dd*qy-dq*dy)/det;d=(qq*dy-dq*qy)/det
        near(q,v["quality_slope"],"quality slope");near(pct(d),v["quality_adjusted_pct"],"adjusted")
        near(pct(dy/dd),v["unadjusted_pct"],"unadjusted");checks+=4
    print(f"PASS CP62: {checks} arithmetic/support checks, including CP61 aggregate agreement; no inference claim.")
if __name__=="__main__":main()
