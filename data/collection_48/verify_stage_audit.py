"""Independent CP48 target, attempt, schema and extraction consistency checks."""
import argparse
from collections import Counter
import csv
from datetime import date, datetime
import hashlib
import io
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parent


def read(name):
    return json.loads((ROOT / name).read_bytes())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path)
    args = parser.parse_args()
    manifest = read("manifest.json")
    for entry in manifest["inputs"] + manifest["outputs"]:
        path = (ROOT / entry["path"]).resolve()
        assert path.is_relative_to(ROOT.parent)
        body = path.read_bytes()
        assert len(body) == entry["bytes"]
        assert hashlib.sha256(body).hexdigest() == entry["sha256"]
    targets = read("../collection_47/cp48_targets.json")["targets"]
    design = read("../collection_47/design.json")
    schema = read("schema.json")
    reviews = read("evidence_reviews.json")
    sources = read("source_receipts.json")
    summary = read("summary.json")
    candidates = {row["rank"]: row for row in targets}
    requests = {row["request_id"]: row for row in sources["attempts"]}
    assert len(candidates) == len(reviews["reviews"]) == 12
    assert len(requests) == sources["attempt_count"] == summary["retrieval_attempts"] <= 24
    assert len(requests) == len(sources["attempts"])
    assert summary["locked_design_commit"] == manifest["locked_design_commit"] == reviews["locked_design_commit"] == sources["locked_design_commit"] == "bf0f1b2bd5338746b958a1250e61bab787ddcb20"
    allowed_urls = {url for row in targets for url in row["urls"]}
    assert len(allowed_urls) == 18 == summary["distinct_requested_urls"]
    assert {row["requested_url"] for row in requests.values()} == allowed_urls
    ownership = Counter(row["owner_candidate_rank"] for row in requests.values())
    assert all(1 <= ownership[rank] <= 2 for rank in candidates)
    assert sources["candidate_request_ownership_counts"] == {str(rank): ownership[rank] for rank in sorted(candidates)}
    for request in requests.values():
        owner = candidates[request["owner_candidate_rank"]]
        assert request["requested_url"] in owner["urls"]
        assert any(request["requested_url"].startswith(prefix) for prefix in design["priority"]["allowed_source_prefixes"][owner["organization"]])
        assert request["source_body_sha256"] is None and request["source_http_status"] is None
        assert request["source_body_unavailable_reason"]
        assert request["representation"] == "web_tool_response_json_not_original_HTML"
        assert len(request["tool_capture_sha256"]) == 64
        start, finish = [datetime.fromisoformat(request[k]) for k in ["started_utc", "finished_utc"]]
        assert start.tzinfo is not None and finish >= start
    case_rows = list(csv.DictReader(io.StringIO((ROOT / "reviewed_candidates.csv").read_text())))
    stage_rows = list(csv.DictReader(io.StringIO((ROOT / "stage_assertions.csv").read_text())))
    assert len(case_rows) == len(candidates) == summary["reviewed_candidates"]
    assert len(stage_rows) == sum(len(r["assertions"]) for r in reviews["reviews"]) == summary["stage_assertions"]
    assert len({r["assertion_id"] for r in stage_rows}) == len(stage_rows)
    assert summary["decision_counts"] == dict(Counter(r["decision"] for r in reviews["reviews"]))
    assert summary["stage_counts"] == dict(Counter(a["stage"] for r in reviews["reviews"] for a in r["assertions"]))
    for row in reviews["reviews"]:
        original = candidates[row["candidate_rank"]]
        assert row["candidate_source_row"] == original["source_row"]
        assert row["organization"] == original["organization"] and row["model"] == original["model"]
        assert row["original_claimed_date"] == original["candidate_date"] and row["predeclared_urls"] == original["urls"]
        assert set(schema["required_review_fields"]) <= row.keys()
        assert row["decision"] in schema["allowed_decisions"]
        assert row["legacy_event_override"] is False and row["tariff_effective_day"] == "UNRESOLVED"
        assert row["exact_revision_or_unresolved"].startswith("UNRESOLVED")
        assert row["source_retrieved_utc"] == max(requests[s]["finished_utc"] for s in row["source_request_ids"])
        for rid in row["source_request_ids"]:
            assert requests[rid]["requested_url"] in original["urls"]
        if row["decision"] == "UNCERTAIN_INSUFFICIENT_EVIDENCE":
            assert not row["assertions"]
        for assertion in row["assertions"]:
            assert set(schema["required_assertion_fields"]) <= assertion.keys()
            assert assertion["stage"] in schema["allowed_stages"] and assertion["date_role"] in schema["allowed_date_roles"]
            assert assertion["support_request_id"] in row["source_request_ids"]
            date.fromisoformat(assertion["asserted_day"])
            assert assertion["exact_immutable_revision"] == "UNRESOLVED"
            if assertion["event_timestamp_utc"]:
                stamp = datetime.fromisoformat(assertion["event_timestamp_utc"])
                assert stamp.tzinfo is not None and stamp.date().isoformat() == assertion["asserted_day"]
            if args.cache:
                receipt = requests[assertion["support_request_id"]]
                text = "\n".join(c.get("text", "") for c in json.loads((args.cache / receipt["tool_capture_filename"]).read_bytes())["result"]["content"])
                for line in re.findall(r"L(\d+)", assertion["evidence_locator"]):
                    assert re.search(r"^L" + line + r":", text, re.M), "Cited line absent: " + assertion["evidence_locator"]
    raw_count = 0
    if args.cache:
        for receipt in requests.values():
            body = (args.cache / receipt["tool_capture_filename"]).read_bytes()
            assert len(body) == receipt["tool_capture_bytes"]
            assert hashlib.sha256(body).hexdigest() == receipt["tool_capture_sha256"]
            obj = json.loads(body)
            assert obj["url"] == receipt["requested_url"]
            assert obj["owner_candidate_rank"] == receipt["owner_candidate_rank"]
            raw_count += 1
    assert all(summary[k] == 0 for k in ["exact_immutable_revisions_established", "tariff_effective_days_certified", "causal_ready_events_added", "legacy_events_overridden", "raw_original_http_bodies_acquired"])
    print(json.dumps({"status": "PASS", "reviews": len(case_rows), "assertions": len(stage_rows), "requests": len(requests), "optional_tool_capture_hashes_checked": raw_count, "original_HTML_hashes_checked": 0, "scope": "budget, frozen-target identities, schema, provenance and record consistency; source interpretation remains a research judgment"}))


if __name__ == "__main__":
    main()
