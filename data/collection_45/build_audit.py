"""Rebuild CP45 factual summary from frozen receipts and source-linked decisions."""
import argparse
from collections import Counter
import csv
import hashlib
import io
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
INPUTS = ["source_receipts.json", "source_evidence.json"]


def json_bytes(value):
    return (json.dumps(value, indent=2, ensure_ascii=False) + "\n").encode()


def build():
    receipts = json.loads((ROOT / INPUTS[0]).read_bytes())
    evidence = json.loads((ROOT / INPUTS[1]).read_bytes())
    rows = receipts["requests"]
    by_id = {x["request_id"]: x for x in rows}
    assert len(rows) == len(by_id) == receipts["request_count"]
    providers = evidence["providers"]
    for provider in providers:
        assert set(provider["evidence_request_ids"]) <= by_id.keys()
        for claim in provider["claims"]:
            assert claim["classification"] in {"observed", "documented", "inference", "uncertain"}
            assert claim["support_request_ids"] and set(claim["support_request_ids"]) <= set(provider["evidence_request_ids"])
    azure_ids = ["azure_openai_eastus", "azure_openai_gpt5_eastus"]
    summary = {
        "audit_date_jst": evidence["audit_date_jst"],
        "delivery_status": "PASS_BOUNDED_CAPABILITY_AUDIT",
        "providers_audited": len(providers),
        "anonymous_current_catalogue_provider_families": sum(x["anonymous_snapshot"] == "observed_available" for x in providers),
        "fixed_revision_ready_provider_families": sum(x["fixed_revision_gate"] == "met" for x in providers),
        "certified_historical_vintage_provider_families": sum(x["historical_vintage"] == "certified" for x in providers),
        "formal_http_receipts": len(rows),
        "http_status_counts": dict(sorted(Counter(str(x["http_status"]) for x in rows).items())),
        "receipt_status_counts": dict(sorted(Counter(x["status"] for x in rows).items())),
        "raw_response_bytes": sum(x["bytes"] or 0 for x in rows),
        "capture_start_utc": min(x["started_utc"] for x in rows),
        "capture_end_utc": max(x["finished_utc"] for x in rows),
        "aws": by_id["aws_current_us_east_1"]["observed"],
        "azure": {key: by_id[key]["observed"] for key in azure_ids},
        "azure_total_rows_in_two_exact_filters": sum(by_id[key]["observed"]["item_count"] for key in azure_ids),
        "azure_wrong_service_filter_rows": by_id["azure_wrong_service_filter"]["observed"]["item_count"],
        "google_unauthenticated_api_status": by_id["google_catalog_unauthenticated_probe"]["http_status"],
        "google_catalogue_rows_acquired": 0,
        "claim_classification_counts": dict(sorted(Counter(c["classification"] for p in providers for c in p["claims"]).items())),
        "raw_bodies_redistributed": False,
        "source_read_limit": evidence["documentation_reads"]["method"],
        "interpretation": "Availability and measurement audit only; no historical live-vintage, fixed-revision price effect, invoice rate, forecast or causal claim.",
    }
    fields = ["provider_id", "scope", "audit_status", "anonymous_snapshot", "historical_api", "historical_vintage", "fixed_revision_gate", "invoice_price_gate", "prospective_decision"]
    handle = io.StringIO(newline="")
    writer = csv.DictWriter(handle, fieldnames=fields, lineterminator="\n")
    writer.writeheader()
    writer.writerows({key: p[key] for key in fields} for p in providers)
    outputs = {"summary.json": json_bytes(summary), "source_capabilities.csv": handle.getvalue().encode()}
    manifest = {
        "schema_version": 1,
        "inputs": [{"path": name, "bytes": (ROOT / name).stat().st_size, "sha256": hashlib.sha256((ROOT / name).read_bytes()).hexdigest()} for name in INPUTS],
        "outputs": [{"path": name, "bytes": len(body), "sha256": hashlib.sha256(body).hexdigest()} for name, body in outputs.items()],
        "environment": "Python 3.11+ standard library; no network, credentials, hardware benchmark or floating-point price conversion.",
        "raw_sources": "Optional local capture cache; hashes and byte counts in source_receipts.json. Full source bodies not published.",
        "independent_check": "verify_audit.py; --cache additionally checks exact acquired bodies and catalogue metadata independently.",
        "limitations": "Checks reproduce records and structural invariants, not source truth, legal permission, completeness of history, causal identification or model revision equivalence.",
    }
    outputs["manifest.json"] = json_bytes(manifest)
    return outputs


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    outputs = build()
    bad = []
    for name, content in outputs.items():
        path = ROOT / name
        if args.check:
            if not path.exists() or path.read_bytes() != content:
                bad.append(name)
        else:
            path.write_bytes(content)
    if bad:
        raise SystemExit("CP45 regenerated files differ: " + ", ".join(bad))
    print(json.dumps({"mode": "check" if args.check else "build", "outputs": len(outputs), "status": "PASS"}))


if __name__ == "__main__":
    main()
