"""CP66 saved-result verifier (stdlib only).
Checks price scenario arithmetic, support, ratios, thresholds; external raw replay separate."""
import argparse,csv,gzip,hashlib,json,math,statistics
from pathlib import Path
def need(v,m):
    if not v:raise ValueError(m)
def near(a,b,m):
    need(math.isclose(a,b,rel_tol=1e-10,abs_tol=1e-9),m)
def stat(xs,s):
    need(len(xs)==s["n"],"support")
    for k,v in (("min",min(xs)),("max",max(xs)),("median",statistics.median(xs))):near(v,s[k],k)
def main():
    ap=argparse.ArgumentParser();ap.add_argument("--gpu",type=Path,required=True);ap.add_argument("--result",type=Path,default=Path(__file__).with_name("result.json"));x=ap.parse_args()
    r=json.loads(x.result.read_text());need(r["checkpoint"]=="66","checkpoint")
    b=x.gpu.read_bytes();need(hashlib.sha1(f"blob {len(b)}\0".encode()+b).hexdigest()==r["gpu_git_blob"],"GPU blob")
    G=r["price_months"];W=r["near_benchmark_week_offer"];ncheck=0
    for s in csv.DictReader(gzip.decompress(b).decode().splitlines()):
        m=s["period_start"][:7];g=s["gpu_name"]
        if s["frequency"]=="monthly" and m in G and g in G[m]:z=G[m][g]
        elif s["frequency"]=="weekly" and g=="H100 SXM" and s["period_end"] in W:z=W[s["period_end"]]
        else:continue
        need(s["complete_calendar_count"]=="True" and s["stratum_source_instances"]=="vastai-exporter:8622","price source")
        for k in ("rented","available"):near(z[k],float(s[k+"_offer_usd_per_gpu_hour"]),"price level");ncheck+=1
    L=r["lambda_paired_hardware"];pairs=L["pairs"];need(len(pairs)==24 and len({(p["model"],p["gpu_count"]) for p in pairs})==24,"hardware support")
    for p in pairs:
        n=p["gpu_count"];t=p["total_output_tok_s"];l=p["reported_intertoken_ms"]
        near(p["speed_ratio"],t["H100"]/t["A100"],"speed");near(p["latency_ratio"],l["H100"]/l["A100"],"latency");ncheck+=2
        for m,s in p["price_scenarios"].items():
            for state,v in s.items():
                for g in ("H100","A100"):
                    sku="H100 SXM" if g=="H100" else "A100 SXM4"
                    near(v[g+"_cost"]*3600*t[g]/(1e6*n),G[m][sku][state],"rental cost");ncheck+=1
                near(v["H100_to_A100_cost"],v["H100_cost"]/v["A100_cost"],"relative cost")
                near(v["H100_to_A100_cost"]*p["speed_ratio"],v["hourly_price_ratio"],"relative identity");ncheck+=2
    stat([p["speed_ratio"] for p in pairs],L["speed_ratio"])
    need(sum(p["latency_ratio"]<1 for p in pairs)==L["h100_lower_reported_itl"],"latency direction")
    for m,ss in L["price_scenarios"].items():
        for k,v in ss.items():
            z=[p["price_scenarios"][m][k]["H100_to_A100_cost"] for p in pairs];stat(z,v["cost_ratio"])
            need(sum(i<1 for i in z)==v["h100_cheaper"],"cheap count");ncheck+=1
    T=r["llama_3_1_8b_july_named_tariffs"];need(len(T)==10 and len({t["label"] for t in T})==10,"tariffs")
    grid=r["paid_active_fraction_grid"]
    def cmp(v,t,g,ratio):
        nonlocal ncheck
        near(v["hourly_price"],g,"hourly")
        c=g/3600*1e6/t;near(c,v["rental_cost_active"],"active cost")
        ts={z["label"]:ratio*z["input"]+z["output"] for z in T};stat(list(ts.values()),v["api_range"])
        d={z["label"]:z["required_active_fraction"] for z in v["provider_thresholds"]};need(set(d)==set(ts),"provider support")
        for k,f in d.items():near(f*ts[k],c,"duty threshold");ncheck+=1
        need(v["counts_at_assumed_paid_active_fraction"]=={str(f):sum(d0<=f for d0 in d.values()) for f in grid},"duty counts");ncheck+=1
    w=r["winder_two_runs"];need(len(w["rows"])==15,"Winder support")
    for v in w["rows"]:
        need(v["completed_requests"]==200 and v["failed_requests"]==0 and v["output_tokens"]==51200,"request accounting")
        near(v["input_output_ratio"],v["input_tokens_mean"]/v["output_tokens_mean"],"ratio")
        need(abs(v["output_tok_s"]-v["output_tokens"]/v["wall_seconds"])/v["output_tok_s"]<1e-4,"throughput")
        near(v["change_from_first_run_pct"],100*(v["output_tok_s"]/v["first_run_output_tok_s"]-1),"repeat")
        for k,g in (("july_available",G["2026-07"]["H100 SXM"]["available"]),("measurement_week_available",W["2026-09-27"]["available"]),("reported_runpod_rate",3.49)):
            cmp(v[k],v["output_tok_s"],g,v["input_output_ratio"])
        near(v["one_run_plus_startup_rental_cost_per_million_at_reported_rate"],3.49*(v["wall_seconds"]+v["startup_seconds"])/3600*1e6/v["output_tokens"],"startup")
        ncheck+=1
    stat([abs(z["change_from_first_run_pct"]) for z in w["rows"] if z["first_run_configuration_comparable"]],w["repeat_relative_change_abs_pct_excluding_changed_trt50"])
    for e,v in w["engine_load_effects"].items():
        d={x["concurrency"]:x for x in w["rows"] if x["engine"]==e};need(set(d)=={1,10,50},"levels")
        for k,f in (("speed_ratio_50_vs_1","output_tok_s"),("ttft_p99_ratio_50_vs_1","ttft_p99_ms"),("itl_p50_ratio_50_vs_1","itl_p50_ms")):near(v[k],d[50][f]/d[1][f],"load ratio");ncheck+=1
    s=r["spheron_workload_sensitivity"];need(len(s["rows"])==9 and s["a100_80gb_sxm_matches"]==0,"Spheron support")
    for v in s["rows"]:
        for k,g in (("july_available",G["2026-07"]["H100 SXM"]["available"]),("measurement_week_available",W["2026-11-22"]["available"])):
            cmp(v[k],v["output_tok_s"],g,v["input_tokens_reported"]/v["output_tokens_reported"])
    print(f"PASS CP66: {ncheck} arithmetic/support groups; raw benchmark acquisition and replay separate.")
if __name__=="__main__":main()
