"""SYNTHETIC_TEST_ONLY. Fictional inputs, dates, prices and model values.

No value in this module is an observed market datum or a production prediction.
"""
import datetime as dt
import forecast_contract as fc


def fixture(count=4):
    config = fc.design()
    outcome = "h100_sxm_rented_offer"
    definition = config["price_outcomes"][outcome]
    records, targets = [], []
    for i in range(count):
        start = dt.datetime(2027, 1, 11, tzinfo=dt.timezone.utc) + dt.timedelta(weeks=i)
        text = lambda value: value.isoformat().replace("+00:00", "Z")
        start_s, end_s = text(start), text(start + dt.timedelta(days=7))
        issued, saved = text(start - dt.timedelta(days=2)), text(start - dt.timedelta(days=2) + dt.timedelta(seconds=1))
        target_id = fc.target_identity(outcome, start_s, end_s, config)
        target = {"mode": fc.MODE, "target_id": target_id, "outcome_id": outcome,
                  "unit": definition["unit"], "price_definition_sha256": fc.hash_object(definition),
                  "target_start_utc": start_s, "target_end_utc": end_s,
                  "value": ["3", "0", None, "5"][i % 4], "missing_reason": "SYNTHETIC_MISSING" if i % 4 == 2 else None,
                  "available_utc": text(start + dt.timedelta(days=7, hours=2))}
        targets.append(target)
        inputs = [{"artifact_id": "SYNTHETIC_" + role + "_" + str(i), "artifact_sha256": fc.hash_object({"synthetic": role, "index": i}),
                   "role": role, "available_utc": text(start - dt.timedelta(days=3)),
                   "observation_end_utc": text(start - dt.timedelta(days=4))}
                  for role in ("lagged_price", "btc_price", "btc_hashrate")]
        values = {"zero_return": ["0"] * 4, "own_history": ["1", "0", "2", "3"],
                  "own_history_btc_price": ["1.5", "0", "2", "3.5"], "hashrate_augmented": ["2", "0", "2", "4"]}
        for model, recipe in config["recipes"].items():
            body = {"mode": fc.MODE, "design_sha256": fc.hash_object(config), "outcome_id": outcome,
                    "target_id": target_id, "target_start_utc": start_s, "target_end_utc": end_s,
                    "unit": definition["unit"], "price_definition_sha256": fc.hash_object(definition),
                    "model_id": model, "model_recipe_sha256": fc.hash_object(recipe),
                    "issued_utc": issued, "saved_utc": saved, "input_evidence": inputs, "value": values[model][i % 4]}
            records.append(fc.seal_synthetic(body))
    return {"mode": fc.MODE, "warning": "Fictional validation fixtures only; no market observations or real predictions.",
            "records": records, "targets": targets,
            "as_of_utc": text(start + dt.timedelta(days=10))}
