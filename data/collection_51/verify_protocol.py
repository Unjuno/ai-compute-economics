#!/usr/bin/env python3
"""Independent offline fixture audit using exact Fraction arithmetic.

Does not import evaluate.py/build_protocol.py, call a model or access a network.
This audits record consistency and synthetic expectations, not provider truth.
"""
from collections import Counter
from datetime import datetime
from fractions import Fraction
import hashlib
import json
from pathlib import Path

if not __debug__:
    raise RuntimeError("Audit assertions must be enabled; do not use python -O.")

ROOT = Path(__file__).resolve().parent
CLASS = "SYNTHETIC_TEST_ONLY"
EXPECTED = {
    "invoice_retry": "PASS", "all_failed_positive_cost": "PASS", "unknown_revision": "UNCERTAIN",
    "mixed_task_groups": "REJECT", "wrong_input_hash": "REJECT", "unknown_usage": "UNCERTAIN",
    "opaque_api_runtime": "UNCERTAIN", "inapplicable_execution_clock": "REJECT",
    "missing_failed_attempt_cost": "UNCERTAIN", "quoted_cost_separate": "PASS",
    "mixed_cost_basis": "UNCERTAIN", "retry_after_success": "REJECT", "missing_planned_trial": "REJECT",
    "mixed_currency": "REJECT", "tampered_receipt_hash": "REJECT", "timeout_then_success": "PASS"
}
CAUSES = {
    "unknown_revision": "unknown:fixed_revision", "mixed_task_groups": "mixed_task_groups",
    "wrong_input_hash": "task_revision_or_input_hash_mismatch", "unknown_usage": "unknown_actual_usage:",
    "opaque_api_runtime": "unknown:hardware", "inapplicable_execution_clock": "inapplicable_required_field:hardware_clock",
    "missing_failed_attempt_cost": "unknown_attempt_cost:", "mixed_cost_basis": "mixed_cost_evidence_kinds",
    "retry_after_success": "attempt_after_success", "missing_planned_trial": "missing_planned_trial",
    "mixed_currency": "mixed_currency_or_cost_scope", "tampered_receipt_hash": "evidence_hash_mismatch"
}


def read(name):
    return json.loads((ROOT / name).read_text())


def refs(node):
    if isinstance(node, dict):
        if set(node) == {"id", "sha256"}:
            yield node
        else:
            for value in node.values():
                yield from refs(value)
    elif isinstance(node, list):
        for value in node:
            yield from refs(value)


def numeric(actual, expected):
    if expected is None:
        assert actual is None, (actual, expected)
    else:
        assert actual is not None and abs(Fraction(actual) - expected) <= Fraction(1, 10**47), (actual, str(expected))


def main():
    manifest, summary = read("manifest.json"), read("summary.json")
    file_count = 0
    for section in ["input_files", "output_files"]:
        for name, digest in manifest[section].items():
            assert Path(name).name == name, "manifest path must remain in this collection"
            assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == digest, name
            file_count += 1
    fixtures, materials, results = read("fixtures.json"), read("materials_synthetic.json"), read("fixture_results.json")
    assert all(x["artifact_class"] == CLASS for x in [manifest, fixtures, materials, results])
    assert all(x["artifact_class"] == CLASS for x in materials["materials"].values())
    for record in materials["materials"].values():
        if record["kind"] == "json":
            assert json.loads(record["body"])["artifact_class"] == CLASS
    bundles = {row["fixture_id"]: row["bundle"] for row in fixtures["fixtures"]}
    rows = {row["fixture_id"]: row["evaluation"] for row in results["fixtures"]}
    assert len(bundles) == fixtures["fixture_count"] == 16 and set(bundles) == set(rows) == set(EXPECTED)
    assert all(row["test_assertions"] == "PASS" and row["artifact_class"] == CLASS for row in results["fixtures"])
    checked_refs = mismatches = recomputed = 0
    for fid, bundle in bundles.items():
        assert bundle["artifact_class"] == CLASS
        broken = []
        for ref in refs(bundle):
            assert ref["id"] in materials["materials"]
            body = materials["materials"][ref["id"]]["body"]
            checked_refs += 1
            if hashlib.sha256(body.encode()).hexdigest() != ref["sha256"]:
                broken.append(ref)
        if fid == "tampered_receipt_hash":
            assert len(broken) == 1 and broken[0]["sha256"] == "0" * 64
        else:
            assert not broken, fid
        mismatches += len(broken)
        outcome = rows[fid]
        assert outcome["structure_gate"] == EXPECTED[fid]
        assert outcome["research_evidence_gate"] == CLASS
        assert outcome["confirmed_research_cost_gate"] in {CLASS, "NOT_CONFIRMED"}
        if fid in CAUSES:
            assert any(text.startswith(CAUSES[fid]) for text in outcome["errors"] + outcome["uncertainties"]), fid
        if EXPECTED[fid] == "REJECT":
            assert outcome["metrics"] is None and outcome["errors"], fid
            continue
        assert not outcome["errors"]
        answers = {task["task_id"]: materials["materials"][task["expected_ref"]["id"]]["body"].strip() for task in bundle["tasks"]}
        successes = sum(any(a["status"] == "completed" and a["output_text"].strip() == answers[t["task_id"]]
                            for a in t["attempts"]) for t in bundle["trials"])
        attempts = [a for t in bundle["trials"] for a in t["attempts"]]
        times = sum((Fraction(a["elapsed_seconds"]) for a in attempts), Fraction(0))
        times += sum((Fraction(w) for t in bundle["trials"] for w in t["inter_attempt_wait_seconds"]), Fraction(0))
        for a in attempts:
            receipt = json.loads(materials["materials"][a["measurement_ref"]["id"]]["body"])
            for key in ["attempt_id", "status", "output_text", "elapsed_seconds", "usage"]:
                assert receipt[key] == a[key]
            start = datetime.fromisoformat(a["started_utc"])
            finish = datetime.fromisoformat(a["finished_utc"])
            assert Fraction(str((finish-start).total_seconds())) == Fraction(a["elapsed_seconds"])
        metric = outcome["metrics"]
        assert metric["planned_trials"] == len(bundle["trials"]) == 4
        assert metric["attempts"] == len(attempts)
        assert metric["retry_attempts"] == len(attempts) - 4
        assert metric["successes"] == successes and metric["failed_trials"] == 4 - successes
        numeric(metric["success_fraction"], Fraction(successes, 4))
        numeric(metric["total_elapsed_seconds"], times)
        numeric(metric["seconds_per_success"], times / successes if successes else None)
        usage_keys = ["input_tokens", "output_tokens", "cache_read_tokens", "cache_write_tokens"]
        complete = all(type(a["usage"][key]) is int for a in attempts for key in usage_keys)
        for key in ["input_tokens", "output_tokens"]:
            assert metric[key] == (sum(a["usage"][key] for a in attempts) if complete else None)
        kinds = {a["cost"]["kind"] for a in attempts}
        total = None
        if len(kinds) == 1 and "unknown" not in kinds:
            total = Fraction(0)
            for a in attempts:
                receipt = json.loads(materials["materials"][a["cost"]["evidence_ref"]["id"]]["body"])
                if a["cost"]["kind"] == "posted_rate_estimate":
                    total += (a["usage"]["input_tokens"] * Fraction(receipt["input_rate"]) +
                              a["usage"]["output_tokens"] * Fraction(receipt["output_rate"])) / receipt["per_tokens"]
                    total += Fraction(receipt["fee_per_attempt"])
                else:
                    assert receipt["attempt_id"] == a["attempt_id"] and receipt["amount"] == a["cost"]["amount"]
                    total += Fraction(receipt["amount"])
        numeric(metric["total_cost"], total)
        numeric(metric["cost_per_success"], total / successes if total is not None and successes else None)
        if successes == 0:
            assert total == Fraction(8, 100) and metric["zero_success_rule"] == "UNDEFINED_NOT_ZERO"
        recomputed += 1
    assert mismatches == 1
    assert rows["invoice_retry"]["metrics"]["total_cost"] == "0.18"
    assert rows["invoice_retry"]["metrics"]["cost_per_success"] == "0.06"
    assert rows["timeout_then_success"]["metrics"] == rows["invoice_retry"]["metrics"]
    numeric(rows["quoted_cost_separate"]["metrics"]["total_cost"], Fraction(9, 100000))
    comparisons = results["comparison_checks"]
    assert len(comparisons) == 2 and all(x["test_assertions"] == "PASS" and x["artifact_class"] == CLASS for x in comparisons)
    assert comparisons[0]["structure_compatible"] is True and comparisons[0]["research_comparison_gate"] == CLASS
    assert comparisons[1]["structure_compatible"] is False and comparisons[1]["research_comparison_gate"] == "REJECT_INCOMPATIBLE_COST_BASIS"
    counts = dict(Counter(EXPECTED.values()))
    assert summary["synthetic_structure_gate_counts"] == counts == {"PASS": 4, "UNCERTAIN": 5, "REJECT": 7}
    for key in ["research_measurements", "research_model_calls", "research_invoice_records", "research_quality_improvement_results",
                "research_comparisons_admitted", "external_requests_in_this_collection"]:
        assert summary[key] == 0
    assert summary["research_measurement_gate"] == "NOT_MEASURED" and summary["synthetic_examples_are_measurements"] is False
    assert summary["delivery_gate"] == "PASS" and summary["synthetic_fixture_count"] == 16
    print(json.dumps({"verification": "PASS", "file_hashes_checked": file_count,
                      "material_references_checked": checked_refs, "deliberate_bad_hash_rejected": mismatches,
                      "independent_fraction_recalculations": recomputed, "synthetic_gate_counts": counts,
                      "research_measurements": 0}, sort_keys=True))


if __name__ == "__main__":
    main()
