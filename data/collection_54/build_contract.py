"""Build explicitly synthetic contract demonstrations offline; never forecast."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import forecast_contract as fc
from synthetic_fixture import fixture

HERE = Path(__file__).resolve().parent


def encode(value):
    return (json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode()


def build():
    config = fc.design(); sample = fixture()
    scores = [fc.paired_score(sample["records"], sample["targets"], "h100_sxm_rented_offer", baseline, sample["as_of_utc"], config) for baseline in config["baseline_models"]]
    production = json.loads((HERE / "production_predictions.json").read_bytes())
    if production["predictions"] or config["production_enabled"] is not False:
        raise ValueError("CP54 is preparation only; production must remain empty and disabled")
    summary = {"checkpoint": 54, "delivery_status": "PASS_SYNTHETIC_CONTRACT_PREPARATION_ONLY",
               "current_design_status": config["status"], "production_enabled": False, "production_predictions": 0,
               "pilot_complete": False, "actual_prospective_scores": 0, "synthetic_prediction_records": len(sample["records"]),
               "synthetic_planned_targets": len(sample["targets"]), "synthetic_baseline_comparisons": len(scores),
               "synthetic_paired_targets_per_comparison": [r["paired_targets"] for r in scores],
               "primary_outcome_families": list(config["price_outcomes"]), "operational_minimum_paired_targets": 40,
               "operational_minimum_is_power_guarantee": False, "scientific_Holm_CI_gate": "NOT_EVALUATED",
               "new_causal_estimates": 0,
               "limits": "Synthetic timestamp assertions and hashes test a contract, not real publication or source attestation. Production issuance, final post-pilot design, dependence-adjusted inference and power remain unimplemented/unassessed. CP37 is unchanged."}
    outputs = {"synthetic_fixture.json": encode(sample), "synthetic_scores.json": encode({"mode": fc.MODE, "scores": scores}), "summary.json": encode(summary)}
    inputs = ["design.json", "production_predictions.json", "forecast_contract.py", "synthetic_fixture.py", "test_contract.py"]
    manifest = {"checkpoint": 54, "mode": fc.MODE,
                "inputs": [{"file": n, "bytes": len((HERE / n).read_bytes()), "sha256": sha256((HERE / n).read_bytes()).hexdigest()} for n in inputs],
                "outputs": [{"file": n, "bytes": len(b), "sha256": sha256(b).hexdigest()} for n, b in outputs.items()],
                "network": False, "production_forecasting": False}
    outputs["manifest.json"] = encode(manifest)
    return outputs


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__); ap.add_argument("--check", action="store_true"); args = ap.parse_args()
    for name, body in build().items():
        path = HERE / name
        if args.check:
            if path.read_bytes() != body: raise SystemExit("MISMATCH " + name)
        else: path.write_bytes(body)
    print(json.dumps({"status": "PASS", "mode": "SYNTHETIC_TEST_ONLY", "production_predictions": 0}))
