"""Reproduce CP48 overlay outputs from fixed targets, receipts and manual reviews."""
import argparse
from collections import Counter
import csv
import hashlib
import io
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
INPUTS = ["source_receipts.json", "evidence_reviews.json", "schema.json", "../collection_47/design.json", "../collection_47/cp48_targets.json"]


def dump(value):
    return (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode()


def csv_bytes(rows, fields):
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=fields, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return stream.getvalue().encode()


def build():
    source = json.loads((ROOT / "source_receipts.json").read_bytes())
    reviews = json.loads((ROOT / "evidence_reviews.json").read_bytes())
    schema = json.loads((ROOT / "schema.json").read_bytes())
    targets = json.loads((ROOT / "../collection_47/cp48_targets.json").read_bytes())
    receipt = {row["request_id"]: row for row in source["attempts"]}
    target = {row["rank"]: row for row in targets["targets"]}
    assert len(reviews["reviews"]) == len(target) == 12
    cases, assertions = [], []
    for row in reviews["reviews"]:
        selected = target[row["candidate_rank"]]
        assert set(schema["required_review_fields"]) <= row.keys()
        assert row["candidate_source_row"] == selected["source_row"]
        assert row["model"] == selected["model"] and row["organization"] == selected["organization"]
        assert row["original_claimed_date"] == selected["candidate_date"]
        assert row["predeclared_urls"] == selected["urls"]
        assert row["decision"] in schema["allowed_decisions"] and row["legacy_event_override"] is False
        for rid in row["source_request_ids"]:
            assert receipt[rid]["requested_url"] in row["predeclared_urls"]
        cases.append({
            "candidate_rank": row["candidate_rank"], "candidate_source_row": row["candidate_source_row"],
            "organization": row["organization"], "model": row["model"],
            "original_claimed_date": row["original_claimed_date"], "decision": row["decision"],
            "stage_assertions": len(row["assertions"]), "reason": row["reason"],
            "exact_immutable_revision": "UNRESOLVED", "tariff_effective_day": row["tariff_effective_day"],
            "source_request_ids": "|".join(row["source_request_ids"]),
            "remaining_uncertainty": row["remaining_uncertainty"], "legacy_event_override": "false",
        })
        for pos, event in enumerate(row["assertions"], 1):
            assert set(schema["required_assertion_fields"]) <= event.keys()
            assert event["stage"] in schema["allowed_stages"]
            assert event["date_role"] in schema["allowed_date_roles"]
            rid = event["support_request_id"]
            assert rid in row["source_request_ids"]
            assertions.append({
                "assertion_id": f"cp48-{row['candidate_source_row']}-{pos}",
                "candidate_source_row": row["candidate_source_row"], "organization": row["organization"],
                "candidate_model": row["model"], **event,
                "source_url": receipt[rid]["requested_url"],
                "source_retrieved_utc": receipt[rid]["finished_utc"],
                "source_body_sha256": "", "source_body_unavailable_reason": receipt[rid]["source_body_unavailable_reason"],
            })
    summary = {
        "checkpoint": 48, "locked_design_commit": reviews["locked_design_commit"],
        "audit_date_jst": reviews["reviewed_date_jst"],
        "delivery_status": "PASS_BOUNDED_SOURCE_STAGE_AUDIT",
        "selected_candidates": len(target), "reviewed_candidates": len(cases),
        "decision_counts": dict(sorted(Counter(row["decision"] for row in cases).items())),
        "stage_assertions": len(assertions),
        "stage_counts": dict(sorted(Counter(row["stage"] for row in assertions).items())),
        "retrieval_attempts": source["attempt_count"], "maximum_attempts": source["maximum_attempts"],
        "distinct_requested_urls": source["unique_requested_urls"],
        "candidate_url_assignments": targets["candidate_url_assignments"],
        "raw_original_http_bodies_acquired": source["raw_original_http_bodies_acquired"],
        "tool_capture_records_hashed": len(source["attempts"]),
        "capture_start_utc": min(row["started_utc"] for row in source["attempts"]),
        "capture_end_utc": max(row["finished_utc"] for row in source["attempts"]),
        "exact_immutable_revisions_established": 0, "tariff_effective_days_certified": 0,
        "causal_ready_events_added": 0, "legacy_events_overridden": 0,
        "interpretation": "A dated official assertion can separate channels and dates; it does not certify first universal access, original website vintage, immutable weights, tariff timing or a causal treatment.",
        "selection_limit": "Twelve predeclared date-mismatch candidates from the existing register; neither a random nor exhaustive market sample.",
        "representation_limit": "Hashes refer to saved web-tool JSON responses, not original HTML; selected views may be incomplete or rewritten. No original raw body redistributed.",
    }
    outputs = {"reviewed_candidates.csv": csv_bytes(cases, list(cases[0])), "stage_assertions.csv": csv_bytes(assertions, list(assertions[0])), "summary.json": dump(summary)}
    manifest = {
        "schema_version": 1, "locked_design_commit": reviews["locked_design_commit"],
        "inputs": [{"path": name, "bytes": (ROOT / name).stat().st_size, "sha256": hashlib.sha256((ROOT / name).read_bytes()).hexdigest()} for name in INPUTS],
        "outputs": [{"path": name, "bytes": len(body), "sha256": hashlib.sha256(body).hexdigest()} for name, body in outputs.items()],
        "environment": "Python 3.11+ standard library; offline, no model execution, GPU, numerical rate conversion, paid API or credentials.",
        "verification": "verify_stage_audit.py does not import builder/recorder. Optional cache check hashes the web responses and checks cited line locators, not original HTML.",
        "no_frozen_parent_mutation": True,
    }
    outputs["manifest.json"] = dump(manifest)
    return outputs


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    outputs = build()
    for name, body in outputs.items():
        path = ROOT / name
        if args.check:
            assert path.exists() and path.read_bytes() == body, "Regenerated output differs: " + name
        else:
            path.write_bytes(body)
    print(json.dumps({"status": "PASS", "outputs": len(outputs), "mode": "check" if args.check else "build"}))


if __name__ == "__main__":
    main()
