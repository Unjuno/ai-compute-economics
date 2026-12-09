"""CP56 offline synthetic integration rehearsal; never a market capture.

Only temporary private stores, injected fetch functions, a child-process test
clock, and the existing production-path readers are used. No live HTTP calls,
persistent synthetic receipts, or forecast publication. Python 3.12 / Node 22.
"""
import datetime as dt
import json
import math
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import tempfile
import urllib.error

from src import prospective as p
from src import prospective_gpu as g

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
DESIGN = json.loads((HERE / "design.json").read_text())
ASOF = p.parse_time(DESIGN["as_of_fixture_utc"])
WEEKS = p.planned_weeks()
SOURCES = ("aws_bedrock_us_east_1", "coinmetrics_btc", "litellm_catalog", "gpu_market_h100_a100")
SERIES = ("token", "h100", "a100", "btc")
MARKER = "CP56_SYNTHETIC_ONLY"
checks = 0

def require(condition, message):
    global checks
    checks += 1
    if not condition:
        raise AssertionError(message)

class Clock:
    def __init__(self, instant):
        self.instant = instant
    def __call__(self):
        current = self.instant
        self.instant += dt.timedelta(seconds=2)
        return current

def week_start(week):
    return dt.date.fromisoformat(week) - dt.timedelta(days=6)

def clock_for(week, hours=8):
    return Clock(p.week_window(week)[0] + dt.timedelta(seconds=1, hours=hours))

def fake_fetch(*bodies):
    # Every request must consume the next predeclared local payload; no fallback.
    pending = iter(bodies)
    def fetch(url, spec):
        body = next(pending)
        if isinstance(body, Exception):
            raise body
        return p.encode(body), {"http_status": 200, "response_url": url}
    return fetch

def aws_payload():
    version = "20261201000000"
    start = "2026-12-01T00:00:00Z"
    return (
        {"offerCode": "AmazonBedrock", "currentVersion": version, "versions": {
            version: {"offerVersionUrl": f"/offers/v1.0/aws/AmazonBedrock/{version}/index.json",
                      "versionEffectiveBeginDate": start, "versionEffectiveEndDate": ""}}},
        {"offerCode": "AmazonBedrock", "version": version, "publicationDate": start,
         "products": {"fixture": {"sku": "fixture", "attributes": {"regionCode": "us-east-1"}}},
         "terms": {"OnDemand": {"fixture": {"offer": {"effectiveDate": start, "priceDimensions": {
             "rate": {"pricePerUnit": {"USD": "0.01"}, "unit": "1K tokens"}}}}}}}
    )

def btc_payload(week, factor, partial=False):
    first = week_start(week)
    return {"data": [
        {"asset": "btc", "time": (first + dt.timedelta(days=i)).isoformat() + "T00:00:00.000000000Z",
         "HashRate": str(1000000000 * factor), "PriceUSD": str(60000 * factor)}
        for i in range(7) if not (partial and i == 2)]}

def token_payload(week, factor, changed=False):
    commit_time = week_start(week).isoformat() + "T00:00:00Z"
    return (
        [{"sha": format(factor, "040x"), "commit": {"committer": {"date": commit_time}}}],
        {"fixture/model": {"mode": "chat", "litellm_provider": "fixture",
          "input_cost_per_token": factor * 0.000001, "output_cost_per_token": factor * 0.000002,
          "supported_modalities": ["text"], "supported_output_modalities": ["text"],
          "supported_endpoints": ["/v1/chat/completions"], "currency": "USD",
          "source": "https://example.invalid/" + MARKER,
          "max_input_tokens": 8192 if changed else 4096}}
    )

def gpu_payload(week, factor, changed=False):
    result = {k: {"status": "success", "data": {"resultType": "matrix", "result": []}} for k in ("count", "p50")}
    stamps = [int(dt.datetime.combine(week_start(week) + dt.timedelta(days=i+1), dt.time(), p.UTC).timestamp()) for i in range(7)]
    metrics = g.source_config()["metrics"]
    for model in ("A100 SXM4", "H100 SXM"):
        for rented in ("yes", "no"):
            for bundle, count, price in (("1-3", 10, 2), ("4-7", 30, 4)):
                label = {"gpu_name": model, "rented": rented, "verified": "yes", "datacenter": "yes",
                         "gpu_count_range": bundle, "job": "fixture",
                         "instance": "fixture-v2" if changed and model == "H100 SXM" and rented == "yes" else "fixture-v1"}
                for kind, value in (("count", count), ("p50", price * factor)):
                    result[kind]["data"]["result"].append(
                        {"metric": {**label, "__name__": metrics[kind]}, "values": [[stamp, str(value)] for stamp in stamps]})
    return result["count"], result["p50"]

def snapshot(*stores):
    return {(i, str(f.relative_to(store))): p.digest(f.read_bytes())
            for i, store in enumerate(stores) for f in store.rglob("*") if f.is_file()}

def test_env(temp):
    # Fixed simulated evaluation time only for the isolated test child. Do not
    # add a clock override or a fixture option to the actual audit/collectors.
    bindir = temp / "fixture-bin"
    bindir.mkdir()
    code = (
        "import sys, runpy\n"
        "from src import prospective as p\n"
        "assert sys.argv[1:3] == ['-m','research.prospective_support_2027.cache_bridge']\n"
        f"p.now_utc = lambda: p.parse_time({DESIGN['as_of_fixture_utc']!r})\n"
        "sys.argv = [sys.argv[2], *sys.argv[3:]]\n"
        "runpy.run_module('research.prospective_support_2027.cache_bridge',run_name='__main__')\n"
    )
    shim = bindir / "python3"
    shim.write_text("#!/bin/sh\nexec " + shlex.quote(sys.executable) + " -c " + shlex.quote(code) + ' "$@"\n')
    shim.chmod(0o700)
    return {**os.environ, "PATH": str(bindir) + os.pathsep + os.environ.get("PATH", ""),
            "PYTHONPATH": str(ROOT), "PYTHONDONTWRITEBYTECODE": "1"}

def run_audit(core, gpu, env):
    return subprocess.run([shutil.which("node"), "research/prospective_support_2027/audit.mjs",
                           "--stores", str(core), str(gpu)], cwd=ROOT, env=env,
                          text=True, capture_output=True, timeout=90, check=False)

def seed_stores(core, gpu, mixed):
    receipts = {}
    for i, week in enumerate(WEEKS[:7], 1):
        aws = fake_fetch(urllib.error.URLError(MARKER)) if mixed and i == 4 else fake_fetch(*aws_payload())
        r = [
            p.capture(core, SOURCES[0], week, fetch=aws, clock=clock_for(week)),
            p.capture(core, SOURCES[1], week, fetch=fake_fetch(btc_payload(week, i, mixed and i == 3)), clock=clock_for(week)),
            p.capture(core, SOURCES[2], week, fetch=fake_fetch(*token_payload(week, i, mixed and i >= 4)), clock=clock_for(week)),
            g.capture(gpu, week, fetch=fake_fetch(*gpu_payload(week, i, mixed and i >= 5)),
                      clock=clock_for(week), wait=lambda _: None),
        ]
        for source, receipt in zip(SOURCES, r):
            require(receipt["source"] == source and receipt["kind"] == "weekly", "fixture receipt identity")
            expected = "failed" if mixed and i == 4 and source == SOURCES[0] else "captured"
            require(receipt["status"] == expected and receipt["timeliness"] == "on_time",
                    f"fixture capture {source} week {i}: {receipt.get('error_code')}")
            receipts[source, week] = receipt
    if mixed:
        for i in (2, 3):
            week = WEEKS[i]
            created = p.close_missing(core, week, clock=Clock(p.week_window(week)[1] + dt.timedelta(seconds=2)))
            require(len(created) == 1 and created[0]["source"] == SOURCES[1 if i == 2 else 0], "missing closure")
            require(not p.close_missing(core, week, clock=Clock(p.week_window(week)[1] + dt.timedelta(seconds=5))), "idempotent closure")
        require(p.verify(core)["receipts"] == 23 and g.verify(gpu)["receipts"] == 7, "mixed receipt count")
    else:
        week = WEEKS[1]
        duplicate = p.capture(core, SOURCES[1], week, fetch=fake_fetch(btc_payload(week, 99)), clock=clock_for(week, 9))
        require(duplicate["status"] == "captured" and duplicate["receipt_sha256"] != receipts[SOURCES[1], week]["receipt_sha256"], "later duplicate")
        future = p.capture(core, SOURCES[1], WEEKS[7], fetch=fake_fetch(btc_payload(WEEKS[7], 8)), clock=clock_for(WEEKS[7]))
        require(p.parse_time(future["finished_utc"]) > ASOF, "future receipt fixture")
        require(p.verify(core)["receipts"] == 23 and g.verify(gpu)["receipts"] == 7, "complete receipt count")
    return receipts

def close_numeric(a, b):
    return math.isclose(a, b, rel_tol=1e-8, abs_tol=1e-7)

def verify_report(report, receipts, mixed):
    case = DESIGN["scenarios"][int(mixed)]["expected"]
    slots = {(r["source"], r["week_label"]): r for r in report["slots"]}
    links = {(r["series"], r["to_week"]): r for r in report["link_details"]}
    windows = {r["target_index"]: r for r in report["windows"]}
    require(len(report["slots"]) == len(slots) == 208, "slot partition")
    require(len(report["link_details"]) == len(links) == 204, "link partition")
    require(len(windows) == len(report["windows"]) == 47, "window partition")
    require(p.parse_time(report["as_of_utc"]) == ASOF, "fixed test time")
    require(report["production_enabled"] is False and report["production_predictions"] == 0 and report["actual_paired_forecasts"] == 0, "production stop")
    missing = {(SOURCES[1], WEEKS[2]), (SOURCES[0], WEEKS[3])} if mixed else set()
    for source in SOURCES:
        for i, week in enumerate(WEEKS):
            row = slots[source, week]
            expected = "missed" if (source, week) in missing else "complete" if i < 7 else "planned"
            require(row["state"] == expected, f"slot state {source} {week}")
            if expected == "complete":
                require(row["receipt_sha256"] == receipts[source, week]["receipt_sha256"], "earliest receipt binding")
            else:
                require(row["receipt_sha256"] is None and row["finished_utc"] is None, "unselected receipt fields")
            require(row["missing_receipt_recorded"] == ((source, week) in missing), "closure flag")
            expected_attempts = (2 if (source, week) in missing or
                                (not mixed and source == SOURCES[1] and i == 1) else 1) if i < 7 else 0
            require(row["attempts"] == expected_attempts, "as-of attempt count")
    for state in ("complete", "missed", "planned"):
        require(sum(x["state"] == state for x in slots.values()) == case[state], "slot count " + state)
    require(report["operational_pilot_slots_complete"] == case["pilot_complete"] and report["operational_pilot_complete"] is (not mixed), "pilot completeness")
    source_for = dict(token=SOURCES[2], h100=SOURCES[3], a100=SOURCES[3], btc=SOURCES[1])
    for series in SERIES:
        for i in range(1, 52):
            week = WEEKS[i]
            link = links[series, week]
            expected = "PENDING" if i >= 7 else "CANDIDATE"
            reason = None
            if mixed and series == "btc" and i in (2,3):
                expected, reason = "WITHHELD", "SELECTED_SOURCE_SLOT_MISSED"
            elif mixed and series == "token" and i == 3:
                expected, reason = "WITHHELD", "EMPTY_STRICT_CATALOGUE_SUPPORT"
            elif mixed and series == "h100" and i == 4:
                expected, reason = "WITHHELD", "SOURCE_LABELS_CHANGED"
            require(link["status"] == expected and link["from_week"] == WEEKS[i-1], "adjacent link state")
            if reason:
                require(reason in link["reasons"], "specific exclusion")
            if expected == "CANDIDATE":
                require(link["receipt_sha256"] == [receipts[source_for[series], WEEKS[i-1]]["receipt_sha256"],
                                                   receipts[source_for[series], week]["receipt_sha256"]], "link exact provenance")
                expected_log = 100 * math.log((i+1)/i)
                v = link["values"]
                if series == "token":
                    require(v["strict"]["n"] == v["strict"]["providers"] == 1 and close_numeric(v["strict"]["log_pp"], expected_log), "strict token arithmetic")
                elif series == "btc":
                    require(close_numeric(v["hashrate_log_pp"], expected_log) and close_numeric(v["btc_usd_log_pp"], expected_log), "BTC arithmetic")
                else:
                    require(close_numeric(v["log_pp"], expected_log) and close_numeric(v["from_price"], 3.5*i) and close_numeric(v["to_price"], 3.5*(i+1)), "GPU arithmetic")
    for state, key in (("CANDIDATE","candidate_links"),("WITHHELD","withheld_links"),("PENDING","pending_links")):
        require(sum(x["status"] == state for x in links.values()) == case[key], "link count " + state)
    for j, w in windows.items():
        expected = "WITHHELD" if mixed and j in (6,7) else "DIAGNOSTIC_SUPPORT_ONLY" if j in (6,7) else "PENDING"
        require(w["common_status"] == expected, "common target " + str(j))
        if j in (6,7):
            states = {x["outcome"]: x["status"] for x in w["outcomes"]}
            individual = {k: "DIAGNOSTIC_SUPPORT_ONLY" for k in ("token","h100","a100")}
            if mixed:
                if j == 6:
                    individual = {k:"WITHHELD" for k in individual}
                else:
                    individual["h100"] = "WITHHELD"
            require(states == individual, "per-outcome target status")
    for status,key in (("DIAGNOSTIC_SUPPORT_ONLY","common_supported"),("WITHHELD","common_withheld"),("PENDING","common_pending")):
        require(sum(w["common_status"] == status for w in windows.values()) == case[key], "common count " + status)
    # Routine calendar excludes target 6. Independently recompute summary counts.
    for row, first in zip(report["calendar_support"], (6,7)):
        require(row["targets"] == 53-first, "calendar target total")
        a = [w for j,w in windows.items() if j >= first]
        for k in ("common","token","h100","a100"):
            states = [w["common_status"] if k == "common" else next(x["status"] for x in w["outcomes"] if x["outcome"] == k) for w in a]
            r = row["counts"][k]
            n = states.count("DIAGNOSTIC_SUPPORT_ONLY")
            q = states.count("PENDING")
            require((r["supported"],r["pending"],r["withheld"],r["maximum_possible"],r["forty_impossible"]) ==
                    (n,q,states.count("WITHHELD"),n+q,n+q<40), "calendar counts")
    return case

def main():
    require(shutil.which("node") is not None, "Node required")
    summaries = {}
    with tempfile.TemporaryDirectory(prefix="cp56-synthetic-only-") as directory:
        temp = Path(directory)
        require(ROOT not in temp.resolve().parents, "fixture outside repo")
        env = test_env(temp)
        for mixed in (False, True):
            base = temp / ("mixed" if mixed else "complete")
            core, gpu = base/"core", base/"gpu"
            core.mkdir(parents=True); gpu.mkdir()
            receipts = seed_stores(core, gpu, mixed)
            before = snapshot(core, gpu)
            process = run_audit(core, gpu, env)
            require(process.returncode == 0, "CP54g synthetic integration: " + process.stderr[-2500:])
            require(str(temp) not in process.stdout and MARKER not in process.stdout and
                    '"receipt_file"' not in process.stdout and '"raw_blob_files"' not in process.stdout, "public output private paths or raw content")
            report = json.loads(process.stdout)
            summaries["mixed" if mixed else "complete"] = verify_report(report, receipts, mixed)
            require(snapshot(core,gpu) == before, "audit must not mutate fixture stores")
            if mixed:
                sha = receipts[SOURCES[1], WEEKS[0]]["requests"][0]["body_sha256"]
                blob = core / "blobs" / (sha + ".json")
                blob.write_bytes(blob.read_bytes() + b" ")
                failed = run_audit(core, gpu, env)
                require(failed.returncode != 0 and not failed.stdout.strip(), "corrupt private blob rejected")
                require("blob_hash_size_mismatch" in failed.stderr, "specific corruption rejection")
                summaries["corrupted_blob"] = "REJECTED"
    print(json.dumps({"checkpoint":"56","scope":"SYNTHETIC_OFFLINE_ONLY","checks":checks,
                      "scenarios":summaries,"actual_observations":0,"production_forecasts":0,
                      "live_http_requests":0}, sort_keys=True))
    print("PASS CP56 nonempty cache rehearsal; no actual observations or production forecasts")

if __name__ == "__main__":
    main()
