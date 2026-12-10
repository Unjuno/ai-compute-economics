"""Independent CP67 saved-result verification (stdlib; no external network)."""
import argparse, hashlib, json, math, itertools
from pathlib import Path
def need(x,msg):
    if not x:raise ValueError(msg)
def close(a,b,msg):
    need(math.isclose(a,b,rel_tol=1e-11,abs_tol=1e-14),msg)
def main():
    p=argparse.ArgumentParser();p.add_argument("--cp66",type=Path,default=Path(__file__).resolve().parents[1]/"benchmark_cost_bridge_2027"/"result.json");p.add_argument("--result",type=Path,default=Path(__file__).with_name("result.json"));x=p.parse_args()
    r=json.loads(x.result.read_text());a=r["analysis"];b=x.cp66.read_bytes()
    need(hashlib.sha1(f"blob {len(b)}\0".encode()+b).hexdigest()==r["cp66_git_blob"],"CP66 pin")
    cp=json.loads(b);need(a["tariffs"]==cp["llama_3_1_8b_july_named_tariffs"],"tariff pin")
    close(a["price_scenarios"]["july_available"],cp["price_months"]["2026-07"]["H100 SXM"]["available"],"July price")
    close(a["price_scenarios"]["benchmark_week_available"],cp["near_benchmark_week_offer"]["2026-09-27"]["available"],"week price")
    close(a["price_scenarios"]["source_hourly_rate"],3.49,"source rate")
    cells={(c["engine"],c["concurrency"]):c for c in a["cells"]};need(len(cells)==15,"cell count")
    need(sum(c["pair_comparable"] for c in cells.values())==14,"repeat count")
    cp_rows={(c["engine"],c["concurrency"]):c for c in cp["winder_two_runs"]["rows"]}
    labels=a["api_mask_label_order"];need(labels==[v["label"] for v in a["tariffs"]],"mask label order")
    checks=0
    def possible_counts(n,median,p99,threshold):
        # Independently enumerate integer counts compatible with order-statistic inequalities.
        return [k for k in range(n+1) if all(
           (k>=rank if obs+.05<=threshold else k<rank if obs-.05>threshold else True)
           for rank,obs in ((n//2,median),((99*n+99)//100,p99)))]
    for key,c in cells.items():
        need(c["pair_comparable"]==(key!=("tensorrt-llm",50)),"config scope")
        need(c["precision"]==("FP16" if key[0] in ("vllm","sglang","tensorrt-llm") else "Q8_0"),"precision")
        need(len(c["runs"])==2,"repeat size")
        for i,z in enumerate(c["runs"]):
            need(z["completed_requests"]==200 and z["failed_requests"]==0 and z["output_tokens"]==51200,"run counts")
            close(z["output_tokens_per_s"],cp_rows[key]["first_run_output_tok_s"] if i==0 else cp_rows[key]["output_tok_s"],"throughput pin")
        for name,t in r["slo_ms"].items():
            s=c["slo_bounds"][name];ls=[];us=[]
            for z,v in zip(c["runs"],s["per_run"]):
                aa=possible_counts(200,z["ttft_p50_ms"],z["ttft_p99_ms"],t[0]);bb=possible_counts(200,z["latency_p50_ms"],z["latency_p99_ms"],t[1])
                need(aa and bb,"count support")
                need(v["ttft_count_bounds"]==[min(aa),max(aa)] and v["e2e_count_bounds"]==[min(bb),max(bb)],"marginal counts")
                lo=max(0,min(aa)+min(bb)-200);hi=min(max(aa),max(bb));ls.append(lo);us.append(hi)
                need(v["joint_count_bounds"]==[lo,hi],"joint")
                for i,j in enumerate((lo,hi)):
                    close(v["joint_fraction_bounds"][i],j/200,"fraction")
                    close(v["joint_good_requests_per_active_second_bounds"][i],j/z["wall_clock_s"],"goodput")
                checks+=1
            need(s["paired_lower_count"]==(min(ls) if c["pair_comparable"] else None),"paired lower")
            need(s["paired_upper_count"]==(min(us) if c["pair_comparable"] else None),"paired upper")
            need(s["passes_both_lower_98pct"]==(c["pair_comparable"] and min(ls)>=196),"SLO selection")
    rows=a["scenario_rows"];need(len(rows)==1488,"scenario count")
    index={tuple(z[:7]):i for i,z in enumerate(rows)};need(len(index)==len(rows),"unique scenario")
    def api(z,t):return (z["mean_prompt_tokens"]*t["input"]+z["mean_output_tokens"]*t["output"])/1e6
    def rental(z,g,f,K,k):return (g*(z["wall_clock_s"]/f+(0 if K is None else z["startup_s"]/K))/3600)/k
    for z in rows:
        s,precision,pname,f,K,e,n,lo,hi,sm,pm=z;c=cells[e,n]
        need(c["precision"]==precision and c["slo_bounds"][s]["passes_both_lower_98pct"],"eligibility")
        pairs=list(zip(c["runs"],c["slo_bounds"][s]["per_run"]));g=a["price_scenarios"][pname]
        l=[];h=[]
        for u,v in pairs:
            L,U=v["joint_count_bounds"];l.append(rental(u,g,f,K,U));h.append(rental(u,g,f,K,L))
        close(lo,max(l),"lower");close(hi,max(h),"upper")
        sm2=pm2=0
        for i,t in enumerate(a["tariffs"]):
            v=[api(u,t) for u,_ in pairs]
            if all(x<=y for x,y in zip(h,v)):sm2|=1<<i
            if all(x<=y for x,y in zip(l,v)):pm2|=1<<i
        need((sm,pm)==(sm2,pm2) and sm&pm==sm,"API masks");checks+=1
    opts=0
    for s,z in a["frontier"].items():
        for precision,v in z.items():
            pool=[c for c in cells.values() if c["precision"]==precision and c["pair_comparable"]];eligible=[c for c in pool if c["slo_bounds"][s]["passes_both_lower_98pct"]]
            need(v["paired_candidate_count"]==len(pool),"candidate count")
            need(v["passing_configs"]==[[c["engine"],c["concurrency"]] for c in eligible],"passing set")
            close(v["maximum_joint_lower_fraction"],max(c["slo_bounds"][s]["paired_lower_count"] for c in pool)/200,"best joint count")
            need(len(v["optimization"])==48,"optimization grid")
            for pname,f,K,best,cover in v["optimization"]:
                candidates=[index[s,precision,pname,f,K,c["engine"],c["concurrency"]] for c in eligible]
                if not candidates:need(best is None and cover is None,"empty optimum")
                else:
                    order=lambda i:(rows[i][8],rows[i][5],rows[i][6])
                    need(best==min(candidates,key=order),"cost optimum")
                    need(cover==min(candidates,key=lambda i:(-rows[i][9].bit_count(),*order(i))),"coverage optimum")
                opts+=1
    need(opts==384,"scenario grid")
    for z in a["startup_amortization"]:
        c=cells[z["engine"],z["concurrency"]];s=z["slo"];f=z["paid_active_fraction"];g=a["price_scenarios"]["source_hourly_rate"]
        pairs=list(zip(c["runs"],c["slo_bounds"][s]["per_run"]));need(c["slo_bounds"][s]["passes_both_lower_98pct"],"startup support")
        for t in a["tariffs"]:
            K=z["minimum_windows_per_start_by_api_label"][t["label"]]
            def pass_at(k):
                return all(rental(u,g,f,k,v["joint_count_bounds"][0])<=api(u,t)+1e-15 for u,v in pairs)
            if K is None:
                need(not pass_at(None),"no finite threshold")
            else:
                need(K>=1 and pass_at(K) and (K==1 or not pass_at(K-1)),"minimal startup threshold")
            checks+=1
    print(f"PASS CP67: {checks+opts} verification groups; finite-sample counts, every cost scenario, optimization and startup thresholds.")
if __name__=="__main__":main()
