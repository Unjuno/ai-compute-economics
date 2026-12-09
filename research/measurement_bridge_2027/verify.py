"""CP60 offline arithmetic and provenance consistency audit.

This checks committed summaries, not the external raw archive. For full replay
run analyze.py separately with the exact pinned public upstream archive.
"""
import csv
import hashlib
import json
import math
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
HERE=Path(__file__).resolve().parent

def need(ok,label):
    if not ok: raise ValueError(label)
def near(a,b,label):
    need(math.isfinite(a) and math.isfinite(b) and math.isclose(a,b,rel_tol=1e-10,abs_tol=1e-9),label)
def pct(a,b):
    need(a>0 and b>0,"positive endpoint")
    return 100*(b/a-1)
def main():
    receipt=json.loads((HERE/"replay_receipt.json").read_text())
    result=json.loads((HERE/"result.json").read_text())
    design=json.loads((HERE/"design.json").read_text())
    for name in ("analyze.py","result.json"):
        need(hashlib.sha256((HERE/name).read_bytes()).hexdigest()==receipt["file_sha256"][name],name+" SHA256")
    need(receipt["byte_identical_replays"]==2,"recorded replay count")
    need(result["archive"]["sha256"]==design["inputs"]["zhu_archive"]["sha256"],"archive pin")
    need(result["archive"]["verified_payloads"]==85,"manifest count")
    need(result["panel"]["raw_rows"]==21791,"panel rows")
    b=(ROOT/design["inputs"]["project_panel"]["path"]).read_bytes()
    need(hashlib.sha1(f"blob {len(b)}\0".encode()+b).hexdigest()==result["project_blob"]==design["inputs"]["project_panel"]["git_blob"],"project blob")
    weekly={r["week_ending"]:r for r in csv.DictReader(b.decode().splitlines())}
    monthly={}
    for date,r in sorted(weekly.items()): monthly[date[:7]]=r
    comparisons=result["source_comparison"];levels=comparisons["monthly_levels"]
    months=[f"{year:04d}-{month:02d}" for year in (2025,2026) for month in range(1,13) if f"{year:04d}-{month:02d}"<="2026-08"]
    need([r["month"] for r in levels]==months,"monthly calendar")
    token_keys=("token_raw","token_sensitivity","token_dynamic")
    checks=0
    for row in levels:
        src=monthly[row["month"]]
        need(row["project_week_ending"]==src["week_ending"],"monthly endpoint")
        for key in token_keys:
            near(row[key],float(src[key]),"project monthly value");checks+=1
    for section,end in (("main","2026-07"),("august_sensitivity","2026-08")):
        last=next(r for r in levels if r["month"]==end)
        for key,v in comparisons[section].items():
            near(v["start"],levels[0][key],section+" start")
            near(v["end"],last[key],section+" end")
            near(v["change_pct"],pct(v["start"],v["end"]),section+" relative");checks+=3
    paid=comparisons["paid_context"]
    for key,v in paid["project"].items():
        near(v["start"],float(weekly[paid["start_week_ending"]][key]),"paid start")
        near(v["end"],float(weekly[paid["end_week_ending"]][key]),"paid end")
        near(v["change_pct"],pct(v["start"],v["end"]),"paid relative");checks+=3
    p=paid["openrouter_paid_usd_per_million"]
    near(p["change_pct"],pct(p["start"],p["end"]),"external paid unit value")
    near(paid["rounded_price_times_quantity"],paid["reported_token_multiple"]*p["end"]/p["start"],"rounded spend identity")
    need(paid["gpu_cross_regime_change"]=="WITHHELD" and paid["gpu_start_regime"]!=paid["gpu_end_regime"],"GPU regime guard")
    checks+=3
    task=comparisons["upstream_task_common_window"]
    need(task["first_month"]=="2026-03" and task["last_month"]=="2026-07" and task["n_months"]==5,"task period")
    for key in ("e2","e3b"):
        v=task[key];near(v["change_pct"],pct(v["start"],v["end"]),"task relative");checks+=1
    chain=result["independent_matched_chain"]
    need(set(chain)=={"1:1","3:1","10:1"},"blend membership")
    supports=[]
    for k,v in chain.items():
        links=v["links"];need([x["month"] for x in links]==months[1:-1],"adjacent chain dates")
        need(all(x["n_matched"]>0 and 0<x["n_providers"]<=x["n_matched"] for x in links),"positive support")
        supports.append([(x["month"],x["n_matched"],x["n_providers"]) for x in links])
        for weight in ("endpoint_equal","provider_equal"):
            near(v[weight+"_pct"],100*math.expm1(math.fsum(x["log_"+weight] for x in links)),"chain aggregate");checks+=1
    need(all(x==supports[0] for x in supports),"same support across blends")
    fit=result["independent_quality_fits"]
    nfit=0
    for name,v in fit.items():
        if not isinstance(v,dict) or v.get("status")!="DESCRIPTIVE":continue
        nfit+=1
        g=v["gram"];dd,dq,qq,dy,qy=(g[k] for k in ("dd","dq","qq","dy","qy"))
        need(dd>0 and qq>0 and dd*qq-dq*dq>1e-12*dd*qq,"nonsingular")
        # Independently solve by eliminating quality from the time equation.
        t=(dy-dq*qy/qq)/(dd-dq*dq/qq)
        beta=(qy-dq*t)/qq
        near(v["time_only_log"],dy/dd,"time only "+name)
        near(v["quality_adjusted_log"],t,"time coefficient "+name)
        near(v["quality_coefficient"],beta,"quality coefficient "+name)
        near(v["time_only_pct"],100*math.expm1(dy/dd),"time change")
        near(v["quality_adjusted_pct"],100*math.expm1(t),"quality change")
        need(v["n_start"]>=10 and v["n_end"]>=10 and len(v["providers"])>=2,"quality support")
        need(sum(x["start"] for x in v["provider_month_counts"])==v["n_start"] and sum(x["end"] for x in v["provider_month_counts"])==v["n_end"],"provider counts")
        need(v["fwl_check_abs_error"]<1e-9,"recorded FWL check");checks+=8
    need(nfit==9,"fit count")
    for a,b in (("same_subset_theta_z","same_subset_theta_alt_z"),("same_subset_theta_for_eci","same_subset_eci")):
        for field in ("n_start","n_end","providers","provider_month_counts"):
            need(fit[a][field]==fit[b][field],"same quality comparison subset")
        near(fit[a]["time_only_log"],fit[b]["time_only_log"],"same subset unadjusted");checks+=1
    low,high=fit["theta_overlap_bounds"]
    need(low<=high and all(low<=a<=b<=high for a,b in fit["theta_overlap"]["quality_range_by_month"]),"overlap support")
    for m,v in result["panel"]["quality_and_task_support"].items():
        need(0<=v["task_token_proxy_measured_in_row"]<=v["positive_task_token_proxy"]<=v["strict_joined_endpoints"]<=result["panel"]["monthly_filter_counts"][m]["eligible_unique"],"task coverage")
        checks+=1
    need(fit["main"]["quality_coefficient"]>0 and fit["theta_overlap"]["quality_coefficient"]<0,"recorded model sensitivity")
    print(f"PASS CP60: {checks} arithmetic/support checks; {nfit} fits; project input and output pins. External raw replay is a separate check.")
if __name__=="__main__":main()
