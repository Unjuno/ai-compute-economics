"""CP38: validate curated public evidence table and independently recompute selected arithmetic.
No external requests, no claims of raw-source verification. Python 3.11+ stdlib.
"""
import csv
import datetime as dt
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent

def read(name):
    with (HERE / name).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))

def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def main():
    m = json.loads((HERE / "manifest.json").read_text())
    for x in m["files"]:
        p = HERE / x["file"]
        assert p.stat().st_size == x["bytes"] and sha(p) == x["sha256"], x["file"]
    src = read("sources.csv")
    data = read("milestones.csv")
    gates = read("identification_gates.csv")
    s = json.loads((HERE / "summary.json").read_text())
    by = {r["record_id"]: r for r in data}
    sources = {r["source_id"]: r for r in src}
    assert len(by) == len(data) == s["records"]
    assert len(sources) == len(src) == s["source_documents"]
    assert sorted({r["issuer"] for r in src}) == s["issuers"]
    assert len({r["facility_id"] for r in gates}) == len(gates) == s["facility_gates"]
    assert set(r["facility_id"] for r in gates) <= set(r["facility_id"] for r in data)
    assert all(r["identification_ready"] == "no" for r in gates)
    assert s["identification_ready_sites"] == 0
    for r in src:
        assert r["url"].startswith("https://") and r["raw_bytes_preserved"] == "no"
        assert dt.date.fromisoformat(r["doc_date_low"]) <= dt.date.fromisoformat(r["doc_date_high"])
    for r in data:
        assert r["issuer"] == sources[r["source_id"]]["issuer"]
        lo, hi = (dt.date.fromisoformat(r[k]) for k in ("event_date_low","event_date_high"))
        assert lo <= hi
        assert r["status"] in s["status_counts"]
        if r["status"] != "plan_or_commitment":
            assert hi <= dt.date(2026,11,29)
        assert r["unit"] == "none" if not r["value"] else r["unit"] in {"MW","EH/s"} and float(r["value"]) >= 0
    assert {k:sum(r["status"] == k for r in data) for k in s["status_counts"]} == s["status_counts"]
    def num(k):
        return float(by[k]["value"])
    def diff(a,b):
        return num(b)-num(a)
    def dd(a,b):
        return (dt.date.fromisoformat(b)-dt.date.fromisoformat(a)).days
    calc = {
        "lake_mariner_legacy_mining_mw":diff("WULF_BTC_DEC","WULF_BTC_SEP"),
        "lake_mariner_hpc_critical_it_mw":diff("WULF_HPC_DEC","WULF_HPC_SEP"),
        "denton_billing_mw":diff("DENTON_APR","DENTON_NOV"),
        "marble_billing_mw":diff("MARBLE_APR","MARBLE_NOV"),
        "moses_lake_cessation_to_construction_days_low":dd(by["KEEL_WA_STOP"]["event_date_low"],by["KEEL_WA_BUILD"]["event_date_low"]),
        "moses_lake_cessation_to_construction_days_high":dd(by["KEEL_WA_STOP"]["event_date_high"],by["KEEL_WA_BUILD"]["event_date_high"]),
        "rockdale_amd_initial_it_mw":num("RIOT_AMD1")+num("RIOT_AMD2"),
        "rockdale_deployed_hash_eh_s":round(diff("RIOT_HASH25_rockdale","RIOT_HASH26_rockdale"),1),
        "corsicana_deployed_hash_eh_s":round(diff("RIOT_HASH25_corsicana","RIOT_HASH26_corsicana"),1),
        "kentucky_deployed_hash_eh_s":round(diff("RIOT_HASH25_kentucky_aggregate","RIOT_HASH26_kentucky_aggregate"),1)
    }
    assert calc == s["descriptive_differences"]
    assert calc["rockdale_amd_initial_it_mw"] == num("RIOT_AMD_TOTAL")
    print(json.dumps({"status":"PASS","records":len(data),"sources":len(src),"facility_gates":len(gates),"arithmetic":calc,"scope":"schema, hashes and arithmetic only; not independent original-source or causal validation"},indent=2))

if __name__ == "__main__":
    main()
