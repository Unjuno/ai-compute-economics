"""CP66: observed third-party throughput joined to hypothetical rental cost.
No inference executed. Explicit July price scenario; benchmark dates retained."""
import argparse, collections as C, csv, gzip, hashlib, io, json, math, re, statistics as st, sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"measurement_bridge_2027"))
import analyze as a
GPU_PIN="01ccaca135f21f581c2ab6161d47f5225fa27d3c"
SOURCES={
"LambdaLabsML/benchmark_v0.md":("LambdaLabsML/vllm-benchmark","3d11da2a5d69b51ddeac2a703396d2e0fc35a902","f381b91b34399253ae4006ad7cd82d780e89ea2c"),
"winderai/results/h100.json":("winderai/llm-inference-benchmark","6f181fd8a8833158c7c5322b4b6d9340c8bc8774","60742d92ac18a40b5c37e8760bcd34f2bc6788c5"),
"winderai/results/h100-run1.json":("winderai/llm-inference-benchmark","6f181fd8a8833158c7c5322b4b6d9340c8bc8774","5af26ead8b885bd68c7cbbb1d4090480a917721b"),
"winderai/README.md":("winderai/llm-inference-benchmark","6f181fd8a8833158c7c5322b4b6d9340c8bc8774","80bf9c7c39466c229138016da83e9b20f0c13ccd"),
"spheronai/data/catalog.csv":("spheronai/gpu-benchmarks","323d10ae9b291b48a40df8a0ef9730b5418d16a1","c129654199819ab31d414eb65448d66c5f4d5a56"),
"spheronai/README.md":("spheronai/gpu-benchmarks","323d10ae9b291b48a40df8a0ef9730b5418d16a1","02ca433909b4cb01b980a210c87ae66d2eaf5cd1")}
PROVIDERS=("amazon-bedrock","azure","cerebras","coreweave","databricks","deepinfra","friendli-ai","groq","novita","scaleway")
DUTY=(.1,.25,.5,1.)
def need(x,msg):
    if not x:raise ValueError(msg)
def read(p,pin):
    b=Path(p).read_bytes();need(hashlib.sha1(f"blob {len(b)}\0".encode()+b).hexdigest()==pin,"blob pin "+str(p));return b
def cost(g,n,t,f=1.):
    need(min(g,n,t,f)>0 and f<=1,"cost domain");return 1e6*g*n/(3600*t*f)
def stats(v):
    return {"n":len(v),"min":min(v),"median":st.median(v),"max":max(v)}
def gpu_prices(path):
    rows=list(csv.DictReader(io.StringIO(gzip.decompress(read(path,GPU_PIN)).decode())));out={};week={}
    for r in rows:
        g=r["gpu_name"];m=r["period_start"][:7]
        if g not in ("H100 SXM","A100 SXM4"):continue
        if r["frequency"]=="monthly" and m in ("2026-04","2026-05","2026-06","2026-07"):
            need(r["complete_calendar_count"]=="True" and r["stratum_source_instances"]=="vastai-exporter:8622","monthly regime")
            out.setdefault(m,{})[g]={k:float(r[k+"_offer_usd_per_gpu_hour"]) for k in ("rented","available")}
        elif g=="H100 SXM" and r["frequency"]=="weekly" and r["period_end"] in ("2026-09-27","2026-11-22"):
            need(r["complete_calendar_count"]=="True" and r["stratum_source_instances"]=="vastai-exporter:8622","weekly regime")
            week[r["period_end"]]={k:float(r[k+"_offer_usd_per_gpu_hour"]) for k in ("rented","available")}
    need(len(out)==4 and len(week)==2,"price support");return out,week
def tariff_panel(archive):
    f=a.read_archive(archive);p,_=a.filter_panel(a.load_panel(f));out=[]
    for pr in PROVIDERS:
        match=[(k,r) for k,r in p["2026-07"].items() if k[0]==pr+"_llama-3-1-instruct-8b"]
        need(len(match)==1,"exact source ID "+pr)
        k,r=match[0]
        need(k[1]=="default","effort")
        out.append({"label":pr,"source_key":list(k),"input":r["price_input_per_mtok"],"output":r["price_output_per_mtok"]})
    return out
def lambda_analysis(b,prices):
    ls=b.decode().splitlines();idx=[i for i,s in enumerate(ls) if s.startswith("|") and "Meta-Llama-3.1-8B-FP8" in s]
    tables=[]
    for i in idx:
        head=[x.strip() for x in ls[i].strip().strip("|").split("|")][1:]
        vals={}
        for s in ls[i+2:i+10]:
            if not s.startswith("|"):break
            f=[x.strip() for x in s.strip().strip("|").split("|")]
            if len(f)!=9 or not re.fullmatch(r"[1248]x[AH]100-80GB-SXM",f[0]):break
            vals[f[0]]=f[1:]
        if len(vals)==8 and all("/" in x or x=="N/A" for v in vals.values() for x in v):tables.append((head,vals))
    need(len(tables)==1,"unique published performance table")
    models,vals=tables[0];pairs=[]
    for n in (1,2,4,8):
        for j,m in enumerate(models):
            h=vals[f"{n}xH100-80GB-SXM"][j];a0=vals[f"{n}xA100-80GB-SXM"][j]
            if "N/A" in (h,a0):continue
            ht,hl=map(float,h.split("/"));at,al=map(float,a0.split("/"))
            d={"model":m,"gpu_count":n,"total_output_tok_s":{"H100":ht,"A100":at},"reported_intertoken_ms":{"H100":hl,"A100":al},"speed_ratio":ht/at,"latency_ratio":hl/al,"price_scenarios":{}}
            for month,pp in sorted(prices.items()):
                s={}
                for state in ("available","rented"):
                    gh,ga=pp["H100 SXM"][state],pp["A100 SXM4"][state]
                    ch,ca=cost(gh,n,ht),cost(ga,n,at)
                    need(abs(ch/ca-(gh/ga)/(ht/at))<1e-12,"relative cost")
                    s[state]={"H100_cost":ch,"A100_cost":ca,"H100_to_A100_cost":ch/ca,"hourly_price_ratio":gh/ga}
                d["price_scenarios"][month]=s
            pairs.append(d)
    need(len(pairs)==24,"paired table cells")
    summary={}
    for month in prices:
        summary[month]={}
        for state in ("available","rented"):
            rat=[r["price_scenarios"][month][state]["H100_to_A100_cost"] for r in pairs]
            summary[month][state]={"h100_cheaper":sum(x<1 for x in rat),"cost_ratio":stats(rat)}
    return {"scope":"published table, vLLM 0.5.4, 320 requests, TP GPU count, 80GB SXM, exact context and prompt lengths not identified from table; clocks not recorded; not rerun","pairs":pairs,"n":len(pairs),"speed_ratio":stats([r["speed_ratio"] for r in pairs]),"h100_lower_reported_itl":sum(r["latency_ratio"]<1 for r in pairs),"price_scenarios":summary}
def api_comparison(tput,n,g,ratio,tariffs):
    T=[{"label":r["label"],"api_usd_per_million_output":ratio*r["input"]+r["output"]} for r in tariffs]
    base=cost(g,n,tput)
    f=[{"label":x["label"],"required_active_fraction":base/x["api_usd_per_million_output"]} for x in T]
    counts={str(d):sum(x["required_active_fraction"]<=d for x in f) for d in DUTY}
    return {"hourly_price":g,"rental_cost_active":base,"api_range":stats([x["api_usd_per_million_output"] for x in T]),"provider_thresholds":f,"counts_at_assumed_paid_active_fraction":counts}
def winder_analysis(raw,repeat,prices,week,tariffs):
    d0=json.loads(raw);d1=json.loads(repeat)
    need(d0["settings"]["requests"]==d1["settings"]["requests"]==200,"requests")
    E={r["engine"]:r for r in d0["engines"]};old={(r["engine"],r["concurrency"]):r for r in d1["runs"]}
    rows=[]
    for r in d0["runs"]:
        key=(r["engine"],r["concurrency"]);z=old[key];n=1
        need(r["completed_requests"]==z["completed_requests"]==200 and r["failed_requests"]==z["failed_requests"]==0,"successful runs")
        need(r["tokens_counted_from"]==["usage"] and r["mean_output_tokens"]==256,"output accounting")
        speed=r["output_tokens_per_s"];check=r["output_tokens"]/r["wall_clock_s"]
        need(abs(speed-check)/speed<.0001,"throughput wall time identity")
        ratio=r["mean_prompt_tokens"]/r["mean_output_tokens"]
        rr={"engine":r["engine"],"release":E[r["engine"]]["release"],"weights":E[r["engine"]]["weights"],"concurrency":r["concurrency"],"output_tok_s":speed,"first_run_output_tok_s":z["output_tokens_per_s"],"change_from_first_run_pct":100*(speed/z["output_tokens_per_s"]-1),"first_run_configuration_comparable":key!=("tensorrt-llm",50),"input_tokens_mean":r["mean_prompt_tokens"],"output_tokens_mean":r["mean_output_tokens"],"input_output_ratio":ratio,"completed_requests":r["completed_requests"],"failed_requests":r["failed_requests"],"wall_seconds":r["wall_clock_s"],"output_tokens":r["output_tokens"],"startup_seconds":r["startup_s"],"ttft_p99_ms":r["ttft_p99_ms"],"itl_p50_ms":r["inter_token_latency_p50_ms"],"e2e_p99_ms":r["latency_p99_ms"]}
        for name,g in (("july_available",prices["2026-07"]["H100 SXM"]["available"]),("measurement_week_available",week["2026-09-27"]["available"]),("reported_runpod_rate",d0["settings"]["gpu_hourly_cost"])):
            rr[name]=api_comparison(speed,n,g,ratio,tariffs)
        rr["one_run_plus_startup_rental_cost_per_million_at_reported_rate"]=1e6*d0["settings"]["gpu_hourly_cost"]*(r["wall_clock_s"]+r["startup_s"])/(3600*r["output_tokens"])
        rows.append(rr)
    need(len(rows)==15 and len(old)==15,"runs")
    eng={}
    for e in E:
        z={r["concurrency"]:r for r in rows if r["engine"]==e};need(set(z)=={1,10,50},"load levels")
        eng[e]={"speed_ratio_50_vs_1":z[50]["output_tok_s"]/z[1]["output_tok_s"],"ttft_p99_ratio_50_vs_1":z[50]["ttft_p99_ms"]/z[1]["ttft_p99_ms"],"itl_p50_ratio_50_vs_1":z[50]["itl_p50_ms"]/z[1]["itl_p50_ms"]}
    return {"source_run":d0["started"],"repeat_run":d1["started"],"gpu_count":1,"gpu_description":d0["machine"]["gpu"],"cpu":d0["machine"]["cpu"],"clock":"not recorded; stated 700 W power limit is not measured clock or power","warmup_requests":d0["settings"]["warmup"],"measurement_requests":200,"rows":rows,"engine_load_effects":eng,"repeat_relative_change_abs_pct_excluding_changed_trt50":stats([abs(r["change_from_first_run_pct"]) for r in rows if r["first_run_configuration_comparable"]])}
def spheron_analysis(b,prices,week,tariffs):
    raw=list(csv.DictReader(io.StringIO(b.decode())));rows=[]
    for r in raw:
        if r["gpu"]!="H100 SXM" or r["model"]!="Llama-3.1-8B-Instruct":continue
        need(r["date"]=="2026-11-21" and r["precision"]=="BF16" and r["gpu_count"]=="1","source filter")
        n=float(r["input_tokens"]);o=float(r["output_tokens"]);t=float(r["output_tok_s"])
        z={"row_id":r["row_id"],"date":r["date"],"engine":r["engine"],"engine_version":r["engine_version"],"precision":r["precision"],"gpu_count":1,"workload":r["workload"],"input_tokens_reported":n,"output_tokens_reported":o,"concurrency":int(r["concurrency"]),"output_tok_s":t,"ttft_p50_ms":float(r["ttft_p50_ms"]),"ttft_p95_ms":float(r["ttft_p95_ms"]),"req_s":float(r["req_s"])}
        z["july_available"]=api_comparison(t,1,prices["2026-07"]["H100 SXM"]["available"],n/o,tariffs)
        z["measurement_week_available"]=api_comparison(t,1,week["2026-11-22"]["available"],n/o,tariffs)
        rows.append(z)
    need(len(rows)==9,"Spheron rows")
    return {"source_catalog_rows":len(raw),"scope":"same-prompt repeated workload; cache can raise throughput; exact engine version and clocks not recorded; input/output lengths as published, not all usage verified; different workload from Winder","rows":rows,"a100_80gb_sxm_matches":sum(r["gpu"]=="A100 80GB SXM" for r in raw)}
def main():
    p=argparse.ArgumentParser();p.add_argument("--source-dir",type=Path,required=True);p.add_argument("--archive",type=Path,required=True);p.add_argument("--gpu",type=Path,required=True);p.add_argument("--output",type=Path,required=True);x=p.parse_args()
    b={k:read(x.source_dir/k,v[2]) for k,v in SOURCES.items()};P,W=gpu_prices(x.gpu);T=tariff_panel(x.archive)
    result={"schema_version":1,"checkpoint":"66","scope":"Observed third-party output throughput and historical offer/tariff recombinations; no own GPU run, billing, quality-equivalence or current tariff claim.","input_receipts":{k:{"repo":v[0],"commit":v[1],"git_blob":v[2],"sha256":hashlib.sha256(b[k]).hexdigest(),"bytes":len(b[k])} for k,v in SOURCES.items()},"gpu_git_blob":GPU_PIN,"archive_sha256":a.ZIP_SHA,"price_months":P,"near_benchmark_week_offer":W,"llama_3_1_8b_july_named_tariffs":T,"paid_active_fraction_grid":list(DUTY),"lambda_paired_hardware":lambda_analysis(b["LambdaLabsML/benchmark_v0.md"],P),"winder_two_runs":winder_analysis(b["winderai/results/h100.json"],b["winderai/results/h100-run1.json"],P,W,T),"spheron_workload_sensitivity":spheron_analysis(b["spheronai/data/catalog.csv"],P,W,T),
    "limits":["Historical July tariff remains fixed for all scenarios, not measured at September/November benchmark dates; benchmark timing is explicit","A100 SXM4 marketplace price not isolated to 80GB; multi-GPU topology and bundle price not matched","Only named Llama 3.1 8B Instruct catalogue IDs, not proof of identical served weights, quantization, tokenizer, quality or service conditions","External benchmark output rates are not our local measurements; active-duty scaling is illustrative, not workload arrival simulation","Cold start sensitivity omits warmup and other billing; actual total cost, SLO, cash margin and success-adjusted cost unknown","No license asserted for Lambda raw data; only factual derived comparison; Winder MIT and Spheron CC BY 4.0 data attribution, upstream terms retained"]}
    x.output.write_text(json.dumps(result,sort_keys=True,separators=(",",":"),allow_nan=False,ensure_ascii=False)+"\n")
if __name__=="__main__":main()
