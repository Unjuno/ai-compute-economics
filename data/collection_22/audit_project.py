"""Independent, standard-library audit of the frozen CP21 conclusions for CP22.
Does not infer actual transactions, tariff-effective dates, or causal effects.
Run from any cwd: python3 data/collection_22/audit_project.py
"""
from pathlib import Path
import collections,csv,datetime as dt,gzip,hashlib,json,math,statistics
ROOT=Path(__file__).resolve().parents[2]
OUT=Path(__file__).resolve().parent
def read(name):
    p=ROOT/name
    with (gzip.open(p,"rt",encoding="utf-8") if p.suffix==".gz" else p.open(encoding="utf-8")) as f:
        return list(csv.DictReader(f))
def digest(p): return hashlib.sha256(p.read_bytes()).hexdigest()
m=json.loads((ROOT/"data/collection_21/manifest.json").read_text())
for rel,sha in m["input_hashes"].items(): assert digest(ROOT/rel)==sha,rel
for x in m["outputs"]: assert digest(ROOT/"data/collection_21"/x["file"])==x["sha256"],x["file"]
events=read("data/collection_21/harmonized_event_register.csv.gz")
b=read("data/collection_21/baseline_windows.csv.gz")
c=read("data/collection_21/common_support_contrasts.csv.gz")
old=read("data/collection_20/additional_service_review.csv")
roles=collections.Counter(x["broad_role"] for x in events)
assert len(events)==289 and len({x["event_id"] for x in events})==289
assert dict(roles)==m["broad_role_counts"]
orgs=sorted({x["organization"] for x in old})
assert len(orgs)==14 and len(old)==40
selected=[x for x in b if x["gpu_source"]=="gpu_economy_h100_reconstructed" and x["window_periods"]=="5"]
groups={}
for group in ["open_only_weight_class","closed_only_weight_class","mixed_open_closed"]:
    rows=[x for x in selected if x["group"]==group]
    groups[group]={"n":len(rows),
      "median_gpu_percent":statistics.median(float(x["gpu_return_pct"]) for x in rows),
      "median_token_percent":statistics.median(float(x["token_return_pct"]) for x in rows),
      "with_later_registered_events":sum(int(x["later_registered_records"])>0 for x in rows)}
assert [groups[g]["n"] for g in groups]==[15,25,41]
assert sum(x["with_later_registered_events"] for x in groups.values())==81
o=[x for x in selected if x["group"]=="open_only_weight_class"]
cl=[x for x in selected if x["group"]=="closed_only_weight_class"]
qs=sorted({x["quarter"] for x in o}&{x["quarter"] for x in cl})
contrasts=[x for x in c if x["gpu_source"]=="gpu_economy_h100_reconstructed" and x["window_periods"]=="5" and x["comparison_mode"]=="weight_class"]
baseline=next(x for x in contrasts if x["specification"]=="broad_75")
for measure,out in [("gpu_return_pct","equal_quarter_gpu_median_diff_pp"),("token_return_pct","equal_quarter_token_median_diff_pp")]:
    value=statistics.mean(
       statistics.median(float(x[measure]) for x in o if x["quarter"]==q)
       -statistics.median(float(x[measure]) for x in cl if x["quarter"]==q)
       for q in qs)
    assert math.isclose(value,float(baseline[out]),abs_tol=1e-10)
hu=[x for x in b if x["gpu_source"]=="huang_realized_h100_sxm" and x["window_periods"]=="1"]
hu_counts=dict(collections.Counter(x["group"] for x in hu))
assert len(hu)==24 and hu_counts.get("open_only_weight_class",0)==0
slugs={"nvidia-a100","nvidia-h100","nvidia-h200","nvidia-b200","amd-mi300x"}
gd=[x for x in read("data/collection_03/gpu_getdeploying_weekly.csv.gz")
    if x["gpu_slug"] in slugs and x["billing_type"]=="ON_DEMAND"
    and not x["reservation_months"] and x["date"]<"2026-11-30"
    and int(x["provider_count"])>=3 and float(x["provider_median_price"])>0]
timing={}
for slug in sorted(slugs):
    rows=[x for x in gd if x["gpu_slug"]==slug]
    timing[slug]={"n":len(rows),
      "monday_single_capture_before_transition_week":sum(x["date"]<"2026-07-27" for x in rows),
      "transition_week_2026_07_27":sum(x["date"]=="2026-07-27" for x in rows),
      "weekly_aggregate_from_2026_08_03":sum(x["date"]>="2026-08-03" for x in rows),
      "timing_interpretation":"CP21 label is Sunday; pre-transition measurement is Monday; later values are period aggregates. Not Sunday spot closes."}
assert len(gd)==260
audit={
 "checkpoint":22,"audit_as_of_jst":"2026-12-06",
 "parent_commit":"f08da337bf805a4bd9043e021126a9c95044b343",
 "purpose":"Final information research and decision limits, not a new effect estimate",
 "cp20_organizations":{"records":len(old),"count":len(orgs),"names":orgs,"prior_prose_count":15,"correction":"14 developers"},
 "cp21":{"event_records":len(events),"broad_roles":dict(roles),"gpu_source_series":len(m["source_points"]),
   "baseline_window_rows":len(b),"computed_sensitivity_rows":m["all_window_rows"],
   "window_count_is_not_independent_sample_size":True,
   "h100_reconstructed_five_week_groups":groups,
   "baseline_common_quarters":qs,"saved_sensitivity_contrasts":contrasts,
   "baseline_contrast_recomputed":True,"other_sensitivity_contrasts":"read from hash-verified CP21 outputs; not newly independently rerun",
   "rented_machine_proxy_h100_monthly_return_windows":len(hu),"rented_machine_proxy_groups":hu_counts},
 "getdeploying_timing_audit":timing,
 "interpretive_corrections":[
  "Huang monthly price is a mean of daily count-weighted stratum medians; not the pooled transacted median.",
  "Rented-machine offer-price proxy is the supported interpretation; invoices and historical deployed exporter versions not verified.",
  "GetDeploying Sunday labels cannot be interpreted as Sunday observation timestamps.",
  "Core vs broad and minus-one-day sensitivity reverse the token cohort contrast; no robust directional or causal claim."],
 "source_hashes":{rel:digest(ROOT/rel) for rel in [
   "data/collection_20/additional_service_review.csv",
   "data/collection_21/harmonized_event_register.csv.gz",
   "data/collection_21/baseline_windows.csv.gz",
   "data/collection_21/common_support_contrasts.csv.gz",
   "data/collection_03/gpu_getdeploying_weekly.csv.gz"]},
 "verification_scope":"Frozen input/output hashes, developer counts, group medians, overlap counts, baseline quarter contrast, timing-regime counts. Not every source price or causal identification."
}
(OUT/"project_audit.json").write_text(json.dumps(audit,ensure_ascii=False,indent=2)+"\n")
print(json.dumps({"status":"PASS","organizations":len(orgs),"events":len(events),"getdeploying_points":len(gd),"five_week_registered_overlap_windows":81,"timing":timing},ensure_ascii=False))
