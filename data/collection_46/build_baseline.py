"""Rebuild the actual CP46 ad-hoc capture summary offline; never fetch data."""
from pathlib import Path
import argparse
import hashlib
import json

HERE = Path(__file__).resolve().parent

def sha(b):
    return hashlib.sha256(b).hexdigest()

def encoded(x):
    return (json.dumps(x, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()

def build():
    entries = json.loads((HERE / "source_receipts.json").read_bytes())["receipts"]
    receipts = [e["receipt"] for e in entries]
    sources = []
    blobs = {}
    for entry, r in zip(entries, receipts):
        assert sha(encoded(r)) == entry["receipt_sha256"]
        assert r["kind"] == "ad_hoc" and r["week_label_utc"] is None
        for request in r["requests"]:
            if request["body_sha256"]:
                blobs[request["body_sha256"]] = request["bytes"]
        sources.append({"source": r["source"], "receipt_sha256": entry["receipt_sha256"],
                        "status": r["status"], "started_utc": r["started_utc"],
                        "finished_utc": r["finished_utc"], "available_to_analysis_utc": r["available_to_analysis_utc"],
                        "metadata": r["metadata"]})
    summary = {"schema_version": 1, "checkpoint": 46,
               "scope": "Actual ad-hoc baseline plus implemented prospective protocol; no scheduled week has closed",
               "ad_hoc_receipts": len(receipts),
               "captured_complete_sources": sum(r["status"] == "captured" and r["metadata"]["coverage"] == "complete" for r in receipts),
               "raw_distinct_payloads": len(blobs), "raw_payload_bytes": sum(blobs.values()),
               "scheduled_weekly_receipts": 0, "pilot_completed_weeks": 0, "prospective_predictions": 0,
               "first_week_ending_utc": "2026-12-13", "last_week_ending_utc": "2027-12-05", "planned_weeks": 52,
               "sources": sorted(sources, key=lambda x: x["source"]),
               "gate": {"implementation_and_baseline": "PASS", "four_week_pilot": "PENDING_FUTURE_OBSERVATIONS",
                        "real_time_forecast_validation": "NOT_STARTED", "causal_identification": "NOT_ESTABLISHED"},
               "limits": "Code/hash/schema checks do not attest external clocks or true economic prices. AWS/LiteLLM raw source bytes are outside this public collection; optional cache verifies them. BTC values are provider estimates; no ASIC-to-GPU or hashrate-to-electricity conversion."}
    inputs = []
    for path in [HERE / "source_receipts.json", HERE / "coinmetrics_btc_baseline.json", *sorted((HERE / "captured_software").glob("*")), *sorted((HERE / "captured_configs").glob("*"))]:
        b = path.read_bytes()
        inputs.append({"file": str(path.relative_to(HERE)), "bytes": len(b), "sha256": sha(b)})
    body = encoded(summary)
    manifest = {"schema_version": 1, "inputs": inputs, "outputs": [{"file": "baseline_summary.json", "bytes": len(body), "sha256": sha(body)}],
                "reproduction": "Offline factual summary from retained immutable receipt bodies and licensed BTC payload; no reacquisition"}
    return {"baseline_summary.json": body, "baseline_manifest.json": encoded(manifest)}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    for name, body in build().items():
        path = HERE / name
        if args.check:
            if path.read_bytes() != body:
                raise SystemExit("MISMATCH " + name)
        else:
            path.write_bytes(body)
    print(json.dumps({"status": "PASS", "outputs": 2, "mode": "check" if args.check else "build"}))

if __name__ == "__main__":
    main()
