#!/usr/bin/env python3
"""Build deterministic CP51 synthetic audit outputs; no network/model calls."""
import argparse
from collections import Counter
from decimal import Decimal, InvalidOperation
import hashlib
import json
from pathlib import Path

from evaluate import compare, evaluate

if not __debug__:
    raise RuntimeError("Audit assertions must be enabled; do not use python -O.")

ROOT = Path(__file__).resolve().parent
INPUTS = ["README.md", "design.json", "schema.json", "fixtures.json", "materials_synthetic.json",
          "evaluate.py", "build_protocol.py", "verify_protocol.py"]
OUTPUTS = ["fixture_results.json", "summary.json"]


def encode(value):
    return (json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode()


def sha(payload):
    return hashlib.sha256(payload).hexdigest()


def matches(actual, expected):
    if isinstance(actual, str) and isinstance(expected, str):
        try:
            return Decimal(actual) == Decimal(expected)
        except InvalidOperation:
            pass
    return actual == expected


def build():
    fixture_doc = json.loads((ROOT / "fixtures.json").read_text())
    materials = json.loads((ROOT / "materials_synthetic.json").read_text())
    schema = json.loads((ROOT / "schema.json").read_text())
    design = json.loads((ROOT / "design.json").read_text())
    assert fixture_doc["artifact_class"] == materials["artifact_class"] == "SYNTHETIC_TEST_ONLY"
    assert design["research_measurements"] == 0
    assert fixture_doc["fixture_count"] == len(fixture_doc["fixtures"])
    rows, bundles, outcomes = [], {}, {}
    for fixture in fixture_doc["fixtures"]:
        fid = fixture["fixture_id"]
        assert fid not in bundles, "duplicate fixture ID"
        bundle = fixture["bundle"]
        assert fixture["artifact_class"] == bundle["artifact_class"] == "SYNTHETIC_TEST_ONLY"
        outcome = evaluate(bundle, materials, schema)
        assert outcome["structure_gate"] == fixture["expected_structure_gate"], (fid, outcome)
        for key, value in fixture["expected_metrics"].items():
            assert outcome["metrics"] is not None and matches(outcome["metrics"][key], value), (fid, key, value, outcome)
        assert outcome["research_evidence_gate"] == "SYNTHETIC_TEST_ONLY"
        assert outcome["confirmed_research_cost_gate"] in {"SYNTHETIC_TEST_ONLY", "NOT_CONFIRMED"}
        rows.append({"fixture_id": fid, "artifact_class": "SYNTHETIC_TEST_ONLY",
                     "expected_structure_gate": fixture["expected_structure_gate"],
                     "test_assertions": "PASS", "evaluation": outcome})
        bundles[fid], outcomes[fid] = bundle, outcome
    comparisons = []
    for check in fixture_doc["comparison_checks"]:
        left, right = check["left"], check["right"]
        outcome = compare(bundles[left], bundles[right], outcomes[left], outcomes[right])
        assert outcome["structure_compatible"] == check["expected_structure_compatible"]
        assert outcome["research_comparison_gate"] == check["expected_research_comparison_gate"]
        comparisons.append({"left": left, "right": right, "artifact_class": "SYNTHETIC_TEST_ONLY",
                            "test_assertions": "PASS", **outcome})
    counts = dict(sorted(Counter(x["evaluation"]["structure_gate"] for x in rows).items()))
    results = {"artifact_class": "SYNTHETIC_TEST_ONLY", "protocol_id": design["protocol_id"],
               "fixtures": rows, "comparison_checks": comparisons}
    summary = {
        "collection": 51,
        "protocol_id": design["protocol_id"],
        "status": "PROTOCOL_AND_EVALUATOR_READY_SYNTHETIC_CHECKS_ONLY",
        "delivery_gate": "PASS",
        "research_measurement_gate": "NOT_MEASURED",
        "research_measurements": 0,
        "research_model_calls": 0,
        "research_invoice_records": 0,
        "research_quality_improvement_results": 0,
        "research_comparisons_admitted": 0,
        "external_requests_in_this_collection": 0,
        "synthetic_fixture_count": len(rows),
        "synthetic_structure_gate_counts": counts,
        "synthetic_expected_outcome_checks_passed": len(rows),
        "synthetic_comparison_checks_passed": len(comparisons),
        "synthetic_material_records": len(materials["materials"]),
        "synthetic_task_group_count": 1,
        "synthetic_task_count": 2,
        "synthetic_repetitions_per_task": 2,
        "synthetic_invoice_example": outcomes["invoice_retry"]["metrics"],
        "synthetic_all_failure_example": outcomes["all_failed_positive_cost"]["metrics"],
        "synthetic_quoted_example": outcomes["quoted_cost_separate"]["metrics"],
        "synthetic_examples_are_measurements": False,
        "claims_not_supported": ["model quality improvement", "actual token consumption", "actual invoice expenditure",
                                 "causal model comparison", "AI/BTC relationship estimation", "market price or production latency"],
        "runtime": {"implementation": "Python 3.11+ standard library", "evaluation_decimal_precision": 50,
                    "model_hardware": "NOT_APPLICABLE_NO_MODEL_EXECUTION", "network_required": False},
        "limitations": ["Supplied-record hashes do not authenticate an issuer or prove immutable model deployment.",
                        "Real study tasks, sample size, control/order policy, source adapters and independent review are still required.",
                        "The exact-text fixture validator and two repeats do not establish benchmark validity or statistical power.",
                        "Unknown required evidence blocks comparison; a diagnostic subtotal is never confirmed research cost.",
                        "Only USD and the declared simple token-rate adapter are supported; no FX, cache or modality inference."]
    }
    payloads = {"fixture_results.json": encode(results), "summary.json": encode(summary)}
    manifest = {"collection": 51, "artifact_class": "SYNTHETIC_TEST_ONLY",
                "hash_algorithm": "sha256", "protocol_id": design["protocol_id"],
                "input_files": {name: sha((ROOT / name).read_bytes()) for name in INPUTS},
                "output_files": {name: sha(payloads[name]) for name in OUTPUTS},
                "hash_scope": "Exact repository file bytes. Evidence references separately hash each material's exact UTF-8 body string.",
                "excluded": ["manifest.json (self-reference)", "__pycache__"],
                "external_raw_payloads": 0, "research_measurements": 0}
    payloads["manifest.json"] = encode(manifest)
    return payloads, summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Check byte-identical outputs without writing.")
    args = parser.parse_args()
    payloads, summary = build()
    for name, payload in payloads.items():
        if args.check:
            assert (ROOT / name).read_bytes() == payload, "stale output: " + name
        else:
            (ROOT / name).write_bytes(payload)
    print(json.dumps({"check": "PASS", "mode": "check" if args.check else "build",
                      "synthetic_fixtures": summary["synthetic_fixture_count"],
                      "synthetic_gate_counts": summary["synthetic_structure_gate_counts"],
                      "research_measurements": 0}, sort_keys=True))


if __name__ == "__main__":
    main()
