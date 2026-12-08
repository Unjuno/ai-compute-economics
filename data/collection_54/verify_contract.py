"""Independent synthetic identities, clocks, cohorts and exact loss verification.

Does not import contract, fixture or builder. No production predictions.
"""
import datetime as dt
from decimal import Decimal, localcontext
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
j = lambda p: json.loads(p.read_bytes())
digest = lambda x: sha256((json.dumps(x, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False) + "\n").encode()).hexdigest()
stamp = lambda s: dt.datetime.fromisoformat(s.replace("Z", "+00:00"))


def main():
    manifest = j(HERE / "manifest.json")
    for row in manifest["inputs"] + manifest["outputs"]:
        b = (HERE / row["file"]).read_bytes(); assert len(b) == row["bytes"] and sha256(b).hexdigest() == row["sha256"]
    config = j(HERE / "design.json"); fixture = j(HERE / "synthetic_fixture.json"); scores = j(HERE / "synthetic_scores.json")
    assert fixture["mode"] == scores["mode"] == "SYNTHETIC_TEST_ONLY"
    assert config["production_enabled"] is False and len(config["price_outcomes"]) == 3
    assert j(HERE / "production_predictions.json")["predictions"] == []
    record_map = {}; target_map = {t["target_id"]: t for t in fixture["targets"]}
    assert len(target_map) == len(fixture["targets"]) == 4
    for record in fixture["records"]:
        body = record["body"]
        assert body["mode"] == "SYNTHETIC_TEST_ONLY" and digest(body) == record["body_sha256"]
        keys = ("mode", "design_sha256", "outcome_id", "target_id", "model_id", "model_recipe_sha256")
        assert digest({k: body[k] for k in keys}) == record["prediction_id"]
        assert body["design_sha256"] == digest(config)
        assert body["price_definition_sha256"] == digest(config["price_outcomes"][body["outcome_id"]])
        assert body["model_recipe_sha256"] == digest(config["recipes"][body["model_id"]])
        assert stamp(body["issued_utc"]) <= stamp(body["saved_utc"]) < stamp(body["target_start_utc"]) < stamp(body["target_end_utc"])
        for artifact in body["input_evidence"]:
            assert stamp(artifact["available_utc"]) <= stamp(body["issued_utc"])
            assert stamp(artifact["observation_end_utc"]) <= stamp(body["issued_utc"])
        slot = (body["target_id"], body["model_id"])
        assert slot not in record_map
        record_map[slot] = body
    assert len(record_map) == 16
    for target in fixture["targets"]:
        start, end = stamp(target["target_start_utc"]), stamp(target["target_end_utc"])
        assert start.weekday() == 0 and (end - start) == dt.timedelta(days=7)
        definition = config["price_outcomes"][target["outcome_id"]]
        key = {"design_sha256": digest(config), "outcome_id": target["outcome_id"], "definition_sha256": digest(definition),
               "unit": definition["unit"], "target_start_utc": start.isoformat(), "target_end_utc": end.isoformat()}
        assert target["target_id"] == digest(key)
    for score in scores["scores"]:
        included = [t for t in fixture["targets"] if t["value"] is not None]
        assert score["selected_target_ids"] == [t["target_id"] for t in included]
        assert score["paired_targets"] == len(included) == 3 and len(score["excluded"]) == 1
        error_b, error_c = [], []
        for target in included:
            b = record_map[(target["target_id"], score["baseline"])]; c = record_map[(target["target_id"], score["candidate"])]
            assert b["issued_utc"] == c["issued_utc"] and b["unit"] == c["unit"] == target["unit"]
            y = Fraction(target["value"])
            error_b.append(y - Fraction(b["value"])); error_c.append(y - Fraction(c["value"]))
        absolute_b, absolute_c = sum(map(abs, error_b)), sum(map(abs, error_c))
        exact = {"baseline_mae": absolute_b / 3, "candidate_mae": absolute_c / 3,
                 "mean_absolute_loss_difference": (absolute_b - absolute_c) / 3,
                 "relative_mae_improvement_percent": 100 * (absolute_b - absolute_c) / absolute_b}
        for name, number in exact.items(): assert abs(Fraction(score[name]) - number) < Fraction(1, 10**45)
        with localcontext() as ctx:
            ctx.prec = 100
            for name, errors in [("baseline_rmse", error_b), ("candidate_rmse", error_c)]:
                squared = sum(e * e for e in errors) / 3
                expected = (Decimal(squared.numerator) / Decimal(squared.denominator)).sqrt()
                assert abs(Decimal(score[name]) - expected) < Decimal("1e-45")
        assert score["confidence_interval"] is None and score["holm_adjusted_p"] is None and score["power_established"] is False
        assert score["scientific_gate"].startswith("NOT_EVALUATED")
    summary = j(HERE / "summary.json")
    assert summary["production_predictions"] == summary["actual_prospective_scores"] == 0
    assert summary["synthetic_prediction_records"] == 16 and summary["scientific_Holm_CI_gate"] == "NOT_EVALUATED"
    print(json.dumps({"status": "PASS", "mode": "SYNTHETIC_TEST_ONLY", "synthetic_records": 16, "paired_comparisons": 3, "production_predictions": 0, "scientific_gate": "NOT_EVALUATED"}))


if __name__ == "__main__": main()
