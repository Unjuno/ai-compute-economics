"""CP67: finite-sample joint-latency support and robust conditional cost envelope.
No queueing assumption, raw per-request latency, measured bill or quality claim.
Uses two pinned third-party H100 summaries and CP66 pinned price scenarios."""
import argparse, csv, hashlib, json, math, statistics as st
from pathlib import Path
CP66_BLOB="439e84588781e99fc278aff361684000a50ce0aa"
PINS={"results/h100.json":"60742d92ac18a40b5c37e8760bcd34f2bc6788c5",
      "results/h100-run1.json":"5af26ead8b885bd68c7cbbb1d4090480a917721b",
      "measurement.py":"c50ceea5695bc30a24725e2a4ed136d72526b1e8",
      "load.py":"9ac1cb48ce362e087c075bfdacea21088589e507",
      "main.py":"daff6712779d3ca701e687c5d490bcdcd22f06d7",
      "engines.py":"174a15440ab5b1a6dc979a0b396fcc167fd27672"}
REV="6f181fd8a8833158c7c5322b4b6d9340c8bc8774"
SLOS={"strict":[100.,2000.],"interactive":[300.,2500.],"relaxed":[1500.,4000.],"batch_like":[3000.,6000.]}
DUTY=(.1,.25,.5,1.)
WINDOWS=(1,10,100,None)
REQUIRED=.98
def need(x,msg):
    if not x:raise ValueError(msg)
def read(path,sha):
    b=Path(path).read_bytes()
    need(hashlib.sha1(f"blob {len(b)}\0".encode()+b).hexdigest()==sha,"git blob "+str(path))
    return b
def marginal(n,values,threshold):
    # source nearest-rank quantile rounded to 0.1 ms. Use a strict rounding guard.
    lower,upper=0,n
    for fraction,reported in values:
        k=math.ceil(n*fraction)
        if reported+0.05<=threshold:lower=max(lower,k)
        elif reported-0.05>threshold:upper=min(upper,k-1)
    need(0<=lower<=upper<=n,"marginal support")
    return [lower,upper]
def joint(n,a,b):
    return [max(0,a[0]+b[0]-n),min(a[1],b[1])]
def bounds(run,slo):
    n=run["completed_requests"];need(n==200 and run["failed_requests"]==0,"fixed sample")
    a=marginal(n,[(.50,run["ttft_p50_ms"]),(.99,run["ttft_p99_ms"])],slo[0])
    b=marginal(n,[(.50,run["latency_p50_ms"]),(.99,run["latency_p99_ms"])],slo[1])
    z=joint(n,a,b);need(z[0]<=z[1],"joint support")
    return {"ttft_count_bounds":a,"e2e_count_bounds":b,"joint_count_bounds":z,
            "joint_fraction_bounds":[v/n for v in z],"joint_good_requests_per_active_second_bounds":[v/run["wall_clock_s"] for v in z]}
def cost_bound(run,b,g,f,K):
    # Conditional repeated identical warm measurement windows plus one paid startup.
    # Startup measured but warmup time absent from source aggregate.
    s=run["startup_s"];t=run["wall_clock_s"]
    a=g/3600*(t/f+(s/K if K is not None else 0))
    L,U=b["joint_count_bounds"]
    return [a/U if U else None,a/L if L else None]
def api_bill(run,T):
    return (run["mean_prompt_tokens"]*T["input"]+run["mean_output_tokens"]*T["output"])/1e6
def minimum_windows(run,b,g,f,T):
    # Sufficient comparison using lower bound on joint compliant requests and
    # hypothetical API cost for one average-length, compliant request.
    L=b["joint_count_bounds"][0]
    if not L:return None
    api=api_bill(run,T)
    slack=3600*L*api/g-run["wall_clock_s"]/f
    if slack<=0:return None
    return max(1,math.ceil(run["startup_s"]/slack))
def precision(e):
    return "FP16" if e in ("vllm","sglang","tensorrt-llm") else "Q8_0"
def wrun(raw):
    d=json.loads(raw);out={}
    need(d["settings"]["requests"]==200 and d["settings"]["warmup"]==20,"source settings")
    need(d["settings"]["gpu_hourly_cost"]==3.49,"reported rate")
    for r in d["runs"]:
        k=(r["engine"],r["concurrency"]);need(k not in out,"duplicate run")
        need(r["completed_requests"]==200 and r["failed_requests"]==0 and r["output_tokens"]==51200,"source counts")
        need(r["tokens_counted_from"]==["usage"],"usage")
        out[k]={f:r[f] for f in ("engine","concurrency","completed_requests","failed_requests","wall_clock_s","output_tokens","mean_output_tokens","mean_prompt_tokens","output_tokens_per_s","startup_s","ttft_p50_ms","ttft_p99_ms","latency_p50_ms","latency_p99_ms","inter_token_latency_p50_ms")}
        need(out[k]["startup_s"]>0 and out[k]["wall_clock_s"]>0,"positive durations")
        for t,u in (("ttft_p50_ms","ttft_p99_ms"),("latency_p50_ms","latency_p99_ms")):need(r[t]<=r[u],"percentile order")
    return d,out
def evaluate(raw,rep,cp):
    d0,a=wrun(rep);d1,b=wrun(raw)
    need(set(a)==set(b) and len(a)==15,"paired cells")
    T=cp["llama_3_1_8b_july_named_tariffs"];need(len(T)==10,"tariff keys")
    prices={"july_available":cp["price_months"]["2026-07"]["H100 SXM"]["available"],
      "benchmark_week_available":cp["near_benchmark_week_offer"]["2026-09-27"]["available"],"source_hourly_rate":d1["settings"]["gpu_hourly_cost"]}
    # verify the CP66 second-run summary actually corresponds to these source bytes.
    v={(r["engine"],r["concurrency"]):r for r in cp["winder_two_runs"]["rows"]}
    for k in b:
        for field in ("output_tokens","completed_requests","failed_requests","ttft_p99_ms"):
            need(v[k][field]==b[k][field],"CP66 crosscheck "+field)
        need(v[k]["output_tok_s"]==b[k]["output_tokens_per_s"],"CP66 rate")
    cells=[]
    for k in sorted(a):
        paired=k!=("tensorrt-llm",50)
        runs=[a[k],b[k]]
        z={"engine":k[0],"concurrency":k[1],"precision":precision(k[0]),"pair_comparable":paired,
           "runs":runs,"slo_bounds":{}}
        for name,slo in SLOS.items():
            bs=[bounds(r,slo) for r in runs]
            # If changed configuration, the pair must not be used as repeated evidence.
            z["slo_bounds"][name]={"per_run":bs,"paired_lower_count":min(v["joint_count_bounds"][0] for v in bs) if paired else None,
              "paired_upper_count":min(v["joint_count_bounds"][1] for v in bs) if paired else None,
              "passes_both_lower_98pct":paired and all(v["joint_count_bounds"][0]>=196 for v in bs)}
        cells.append(z)
    # Keep separate precision categories. No cross-precision quality comparison.
    frontier={};config_costs=[]
    for s in SLOS:
        frontier[s]={}
        for group in ("FP16","Q8_0"):
            pool=[x for x in cells if x["precision"]==group and x["pair_comparable"]]
            passing=[x for x in pool if x["slo_bounds"][s]["passes_both_lower_98pct"]]
            summary={"paired_candidate_count":len(pool),"passing_configs":[[x["engine"],x["concurrency"]] for x in passing],
                "maximum_joint_lower_fraction":max(x["slo_bounds"][s]["paired_lower_count"] for x in pool)/200,
                "optimization":[]}
            for name,g in prices.items():
                for f in DUTY:
                    for K in WINDOWS:
                        candidates=[]
                        for x in passing:
                            bs=x["slo_bounds"][s]["per_run"]
                            cs=[cost_bound(r,z,g,f,K) for r,z in zip(x["runs"],bs)]
                            worst=max(c[1] for c in cs)
                            best=max(c[0] for c in cs) # optimistic bound on maximum across repeats
                            # API is assumed to deliver one compliant request for
                            # the average input/output length of each respective run.
                            guaranteed=[];possible=[]
                            for t in T:
                                api=[api_bill(r,t) for r in x["runs"]]
                                if all(c[1]<=q for c,q in zip(cs,api)):guaranteed.append(t["label"])
                                if all(c[0]<=q for c,q in zip(cs,api)):possible.append(t["label"])
                            need(set(guaranteed)<=set(possible),"cost bounds")
                            candidates.append({"engine":x["engine"],"concurrency":x["concurrency"],
                                "worst_repeat_rental_cost_per_good_request_bounds":[best,worst],
                                "guaranteed_no_more_expensive_than_api_labels":guaranteed,
                                "not_ruled_out_by_lower_cost_bound_api_labels":possible})
                        candidates.sort(key=lambda x:(x["worst_repeat_rental_cost_per_good_request_bounds"][1],x["engine"],x["concurrency"]))
                        # Different objective: cover most tariffs robustly. Compare with cost minimizer.
                        by_cover=sorted(candidates,key=lambda x:(-len(x["guaranteed_no_more_expensive_than_api_labels"]),x["worst_repeat_rental_cost_per_good_request_bounds"][1],x["engine"],x["concurrency"]))
                        summary["optimization"].append({"price":name,"paid_active_fraction":f,"repeated_windows_per_start":K,
                            "cost_minimizer":candidates[0] if candidates else None,"tariff_coverage_maximizer":by_cover[0] if by_cover else None})
                        for c in candidates:config_costs.append({"slo":s,"precision":group,"price":name,"paid_active_fraction":f,"repeated_windows_per_start":K,**c})
            frontier[s][group]=summary
    # At fixed price and assumed duty, compute minimum number of benchmark-size
    # windows per paid startup for a robust sufficient cost comparison.
    startup=[]
    for x in cells:
        if not x["pair_comparable"]:continue
        for s in SLOS:
            if not x["slo_bounds"][s]["passes_both_lower_98pct"]:continue
            bs=x["slo_bounds"][s]["per_run"]
            for f in DUTY:
                vals={}
                for t in T:
                    per=[minimum_windows(r,z,prices["source_hourly_rate"],f,t) for r,z in zip(x["runs"],bs)]
                    vals[t["label"]]=max(per) if all(y is not None for y in per) else None
                startup.append({"engine":x["engine"],"concurrency":x["concurrency"],"precision":x["precision"],"slo":s,"paid_active_fraction":f,
                    "minimum_windows_per_start_by_api_label":vals})
    # Compact lossless scenario table: one row per eligible config/scenario;
    # API-label lists encoded with bits in the explicit label order.
    labels=[t["label"] for t in T]
    def mask(xs):return sum(1<<labels.index(x) for x in xs)
    columns=["slo","precision","price","paid_active_fraction","repeated_windows_per_start","engine","concurrency","lower_cost","upper_cost","sufficient_api_mask","possible_api_mask"]
    compact=[];index={}
    for x in config_costs:
        k=tuple(x[z] for z in columns[:7]);need(k not in index,"scenario identity")
        index[k]=len(compact)
        compact.append([*k,*x["worst_repeat_rental_cost_per_good_request_bounds"],mask(x["guaranteed_no_more_expensive_than_api_labels"]),mask(x["not_ruled_out_by_lower_cost_bound_api_labels"])])
    for s,z in frontier.items():
        for group,v in z.items():
            rows=[]
            for o in v["optimization"]:
                prefix=(s,group,o["price"],o["paid_active_fraction"],o["repeated_windows_per_start"])
                def ref(x):return index[prefix+(x["engine"],x["concurrency"])] if x is not None else None
                rows.append([*prefix[2:],ref(o["cost_minimizer"]),ref(o["tariff_coverage_maximizer"])])
            v["optimization"]=rows
    return {"source_run_dates":[d0["started"],d1["started"]],"price_scenarios":prices,"tariffs":T,"cells":cells,"frontier":frontier,
            "optimization_columns":["price","paid_active_fraction","repeated_windows_per_start","cost_minimizer_index","coverage_maximizer_index"],
            "scenario_columns":columns,"api_mask_label_order":labels,"scenario_rows":compact,"startup_amortization":startup}
def main():
    p=argparse.ArgumentParser();p.add_argument("--source-dir",type=Path,required=True);p.add_argument("--cp66",type=Path,required=True);p.add_argument("--output",type=Path,required=True);x=p.parse_args()
    b={k:read(x.source_dir/k,v) for k,v in PINS.items()}
    cp=json.loads(read(x.cp66,CP66_BLOB));need(cp["checkpoint"]=="66","CP66")
    src=b["measurement.py"].decode();need("math.ceil(fraction * len(self._samples))" in src and "round(seconds * 1000, 1)" in src,"quantile contract")
    l=b["load.py"].decode();need(l.index("await self._issue(client, self._warmup")<l.index("started = time.perf_counter()",l.index("await self._issue(client, self._warmup")),"warmup excluded")
    z={"schema_version":1,"checkpoint":"67","scope":"Finite recorded joint-SLO bounds and conditional rental cost scenarios; no future statistical guarantee or real invoice.",
        "source_revision":REV,"source_files":{k:{"git_blob":v,"sha256":hashlib.sha256(b[k]).hexdigest(),"bytes":len(b[k])} for k,v in PINS.items()},
        "cp66_git_blob":CP66_BLOB,"slo_ms":SLOS,"required_joint_empirical_lower_fraction":REQUIRED,
        "paid_active_fraction_grid":DUTY,"windows_grid":WINDOWS,"model":"Llama 3.1 8B Instruct, 1 H100 SXM 80GB, two Winder runs",
        "limits":["Latency p50/p99 are marginal nearest-rank values rounded to 0.1ms, not paired per-request records","Bounds on joint compliant request count use union bound; no joint latency distribution inferred","98% is a finite-sample threshold, not 99% joint success or future SLO coverage","Repeating windows is a hypothetical stationary workload; source warmup, network and operational costs omitted","API comparator assumes a compliant average-length request at July named rate; no real API SLO or quality measurement","FP16 and Q8_0 are not interchangeable precision/quality categories; TRT concurrency 50 changed configuration and excluded from repeated comparison"],
        "analysis":evaluate(b["results/h100.json"],b["results/h100-run1.json"],cp)}
    x.output.write_text(json.dumps(z,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False)+"\n")
if __name__=="__main__":main()
