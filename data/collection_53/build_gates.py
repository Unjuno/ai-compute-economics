"""Offline CP53 evidence-linked causal feasibility matrix; no estimation."""
import argparse
import csv
from hashlib import sha256
import io
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def enc(value):
    return (json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode()


def csv_bytes(rows):
    output = io.StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader(); writer.writerows(rows)
    return output.getvalue().encode()


def build():
    design = json.loads((HERE / "design.json").read_bytes())
    evidence = {}
    for key, name in design["source_paths"].items():
        body = (ROOT / name).read_bytes()
        evidence[key] = {"path": name, "bytes": len(body), "sha256": sha256(body).hexdigest()}
    matrix = []
    for row in design["gate_rows"]:
        matrix.append({**row, "evidence": [evidence[key] for key in row["evidence_ids"]], "satisfied": row["status"] == "SATISFIED"})
    with (ROOT / design["source_paths"]["CP41_sites"]).open(newline="") as handle:
        sites = list(csv.DictReader(handle))
    overlay = [{**row, "cp53_causal_decision": "WITHHOLD", "cp53_reason": "Existing source-specific readiness and counterfactual gates remain unmet", "evidence_path": evidence["CP41_sites"]["path"], "evidence_sha256": evidence["CP41_sites"]["sha256"]} for row in sites]
    readj = lambda key: json.loads((ROOT / design["source_paths"][key]).read_bytes())
    forecast, facilities, tariffs, baseline, stages, gpu, btc = [readj(k) for k in ["CP37", "CP38", "CP45", "CP46", "CP48", "CP49", "CP50"]]
    summary = {"checkpoint": 53, "delivery_status": "PASS_PREPARATION_ONLY", "candidate_designs": len(design["designs"]),
               "requirement_rows": len(matrix), "causal_ready_designs": sum(all(r["satisfied"] for r in matrix if r["design_id"] == m["design_id"]) for m in design["designs"]),
               "facility_rows_preserved": len(sites), "causal_ready_facilities": sum(r["identification_ready"] == "yes" for r in sites),
               "new_causal_estimates": 0, "power_evaluation": "UNKNOWN", "production_forecasts_added": 0,
               "historical_facts": {"cp37_test_weeks": forecast["test_weeks"], "cp37_primary_outcomes": len(forecast["primary"]),
                                    "cp37_no_robust_improvement": sum(r["signal"] == "NO_ROBUST_IMPROVEMENT" for r in forecast["primary"]),
                                    "cp38_ready_facilities": facilities["identification_ready_sites"],
                                    "cp45_fixed_revision_ready_provider_families": tariffs["fixed_revision_ready_provider_families"],
                                    "cp46_scheduled_weeks": baseline["scheduled_weekly_receipts"],
                                    "cp48_stage_assertions": stages["stage_assertions"], "cp48_causal_ready_events_added": stages["causal_ready_events_added"],
                                    "cp49_missing_possible_stratum_days": gpu["missing_possible_stratum_days"],
                                    "cp50_difficulty_observations": btc["difficulty_observations"], "cp50_revenue_observations": btc["miner_revenue_observations"]},
               "limits": "A complete gate register is not a satisfied scientific design. No new estimates, formal power, valid counterfactual or whole-market certification. All 14 legacy facility gates remain unchanged."}
    flat = [{"design_id": r["design_id"], "requirement": r["requirement"], "status": r["status"], "satisfied": str(r["satisfied"]),
             "evidence_paths_json": json.dumps([e["path"] for e in r["evidence"]]), "evidence_sha256_json": json.dumps([e["sha256"] for e in r["evidence"]]),
             "next_required_evidence": r["next_required_evidence"]} for r in matrix]
    outputs = {"evidence_register.json": enc(evidence), "gate_matrix.json": enc(matrix), "gate_matrix.csv": csv_bytes(flat),
               "facility_gate_overlay.csv": csv_bytes(overlay), "summary.json": enc(summary)}
    names = ["data/collection_53/design.json", *design["source_paths"].values()]
    manifest = {"checkpoint": 53, "inputs": [{"path": n, "bytes": len((ROOT / n).read_bytes()), "sha256": sha256((ROOT / n).read_bytes()).hexdigest()} for n in names],
                "outputs": [{"file": n, "bytes": len(b), "sha256": sha256(b).hexdigest()} for n, b in outputs.items()], "network": False}
    outputs["manifest.json"] = enc(manifest)
    return outputs


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__); ap.add_argument("--check", action="store_true"); args = ap.parse_args()
    for name, body in build().items():
        path = HERE / name
        if args.check:
            if path.read_bytes() != body: raise SystemExit("MISMATCH " + name)
        else: path.write_bytes(body)
    print(json.dumps({"status": "PASS", "causal_estimation": "NOT_PERFORMED", "mode": "check" if args.check else "build"}))
