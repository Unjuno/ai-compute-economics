"""Independent CP53 evidence/gate/preservation checks; no builder import."""
import csv
from hashlib import sha256
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent; ROOT = HERE.parents[1]
j = lambda p: json.loads(p.read_bytes())


def read(p):
    with p.open(newline="") as f: return list(csv.DictReader(f))


def main():
    manifest = j(HERE / "manifest.json")
    for row in manifest["inputs"]:
        b = (ROOT / row["path"]).read_bytes(); assert len(b) == row["bytes"] and sha256(b).hexdigest() == row["sha256"]
    for row in manifest["outputs"]:
        b = (HERE / row["file"]).read_bytes(); assert len(b) == row["bytes"] and sha256(b).hexdigest() == row["sha256"]
    design = j(HERE / "design.json"); matrix = j(HERE / "gate_matrix.json"); register = j(HERE / "evidence_register.json")
    assert len(matrix) == 27 and len({(r["design_id"], r["requirement"]) for r in matrix}) == 27
    for model in design["designs"]:
        rows = [r for r in matrix if r["design_id"] == model["design_id"]]
        assert {r["requirement"] for r in rows} == set(design["requirements"])
        assert all(r["satisfied"] is False for r in rows)
        assert next(r for r in rows if r["requirement"] == "power_precision")["status"] == "UNKNOWN"
    for expected, actual in zip(design["gate_rows"], matrix):
        assert all(actual[k] == v for k, v in expected.items())
        assert actual["evidence"] == [register[key] for key in actual["evidence_ids"]]
        for e in actual["evidence"]: assert sha256((ROOT / e["path"]).read_bytes()).hexdigest() == e["sha256"]
    before = read(ROOT / design["source_paths"]["CP41_sites"]); after = read(HERE / "facility_gate_overlay.csv")
    assert len(before) == len(after) == 14
    for x, y in zip(before, after):
        assert all(y[k] == v for k, v in x.items())
        assert y["cp53_causal_decision"] == "WITHHOLD" and y["identification_ready"] == "no"
    s = j(HERE / "summary.json"); f = s["historical_facts"]
    assert s["causal_ready_facilities"] == s["causal_ready_designs"] == s["new_causal_estimates"] == 0
    assert f["cp37_test_weeks"] == 69 and f["cp37_primary_outcomes"] == f["cp37_no_robust_improvement"] == 3
    assert f["cp38_ready_facilities"] == f["cp45_fixed_revision_ready_provider_families"] == f["cp46_scheduled_weeks"] == f["cp48_causal_ready_events_added"] == 0
    assert f["cp48_stage_assertions"] == 19 and f["cp49_missing_possible_stratum_days"] == 14
    assert f["cp50_difficulty_observations"] == f["cp50_revenue_observations"] == 0
    assert s["power_evaluation"] == "UNKNOWN" and s["delivery_status"] == "PASS_PREPARATION_ONLY"
    print(json.dumps({"status": "PASS", "gate_rows": 27, "facility_rows_preserved": 14, "causal_ready": 0, "new_estimates": 0}))


if __name__ == "__main__": main()
