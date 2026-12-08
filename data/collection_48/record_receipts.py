"""Record metadata for the fixed CP48 web retrievals; no network performed.

The cache holds tool responses, not original HTML. Their hashes must never be
presented as original-page hashes. Whole responses are not redistributed.
"""
import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parent
LOCKED_COMMIT = "bf0f1b2bd5338746b958a1250e61bab787ddcb20"


def encoded(value):
    return (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode()


def canonical_time(value):
    return datetime.strptime(value, "%Y-%m-%d %H:%M:%S UTC").replace(tzinfo=timezone.utc).isoformat()


def record(cache):
    targets = json.loads((ROOT.parent / "collection_47/cp48_targets.json").read_bytes())
    by_rank = {r["rank"]: r for r in targets["targets"]}
    allowed = {url for r in targets["targets"] for url in r["urls"]}
    attempts = []
    for path in sorted(cache.glob("S*.web.json")):
        body = path.read_bytes()
        capture = json.loads(body)
        owner = capture["owner_candidate_rank"]
        url = capture["url"]
        assert url in by_rank[owner]["urls"] and url in allowed
        text = "\n".join(part.get("text", "") for part in capture["result"].get("content", []) if part.get("type") == "text")
        line_numbers = [int(number) for number in re.findall(r"^L(\d+):", text, re.M)]
        total = re.search(r"Total lines: (\d+)", text)
        redirect = re.search(r"Redirected to URL: ([^;\n]+)", text)
        refs = re.findall(r"【(turn\w+(?:view|search)\d+)】", text)
        attempts.append({
            "request_id": capture["request_id"], "owner_candidate_rank": owner,
            "requested_url": url, "redirected_url": redirect.group(1) if redirect else None,
            "method": capture["retrieval"], "requested_line_offset": capture.get("lineno"),
            "started_utc": canonical_time(capture["started_utc"]),
            "finished_utc": canonical_time(capture["finished_utc"]),
            "status": "text_returned" if line_numbers and not capture["result"].get("isError") else "insufficient_or_tool_error",
            "tool_source_refs": refs, "total_source_lines_reported": int(total.group(1)) if total else None,
            "returned_line_count": len(line_numbers),
            "returned_line_min": min(line_numbers) if line_numbers else None,
            "returned_line_max": max(line_numbers) if line_numbers else None,
            "tool_capture_filename": path.name, "tool_capture_bytes": len(body),
            "tool_capture_sha256": hashlib.sha256(body).hexdigest(),
            "source_body_sha256": None,
            "source_body_unavailable_reason": "Web service returned a text extraction, sometimes marked as rewritten; original HTTP body bytes and HTTP status were not supplied.",
            "source_http_status": None,
            "source_original_publication_timestamp": None,
            "representation": "web_tool_response_json_not_original_HTML",
        })
    counts = Counter(x["owner_candidate_rank"] for x in attempts)
    assert all(count <= 2 for count in counts.values())
    assert len(attempts) <= 24 and {x["requested_url"] for x in attempts} <= allowed
    return {
        "schema_version": 1, "locked_design_commit": LOCKED_COMMIT,
        "design_path": "../collection_47/design.json", "target_path": "../collection_47/cp48_targets.json",
        "retrieval_policy": "Fixed URLs only, no discovery or replacement; identical URLs reused across cases. Ownership charges each network/tool page read to one prelisted candidate; reuse of a captured page is not a new request.",
        "attempts": attempts,
        "attempt_count": len(attempts), "maximum_attempts": 24,
        "unique_requested_urls": len({x["requested_url"] for x in attempts}),
        "candidate_request_ownership_counts": {str(k): counts[k] for k in sorted(by_rank)},
        "raw_original_http_bodies_acquired": 0,
        "tool_extractions_published_in_repository": False,
        "source_publication_times": "Recorded as asserted labels in evidence_reviews.json where available; capture time is not publication or access time.",
        "scope_exclusion": "Separate CP49 fair-use lookup, if any, is not part of this event-source audit and is not used as event evidence.",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=ROOT / "source_receipts.json")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    body = encoded(record(args.cache))
    if args.check:
        assert args.output.read_bytes() == body, "CP48 source receipt regeneration differs"
    else:
        if args.output.exists():
            raise SystemExit("Refusing to replace source receipts; use a new output or --check.")
        args.output.write_bytes(body)
    print(json.dumps({"status": "PASS", "mode": "check" if args.check else "record"}))


if __name__ == "__main__":
    main()
