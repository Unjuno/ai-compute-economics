"""CP54 preparation-only forecast contract, immutable synthetic records and scoring.

All executable examples are SYNTHETIC_TEST_ONLY. Production issuance is blocked
until a separate post-pilot design and publication implementation are reviewed.
No model is fitted, no forecast generated and no scientific gate evaluated here.
"""
from __future__ import annotations
import datetime as dt
from decimal import Decimal, InvalidOperation, localcontext
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import tempfile

HERE = Path(__file__).resolve().parent
MODE = "SYNTHETIC_TEST_ONLY"
UTC = dt.timezone.utc


class ContractError(ValueError):
    pass


def canonical(value):
    return (json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False) + "\n").encode()


def hash_object(value):
    return sha256(canonical(value)).hexdigest()


def design():
    return json.loads((HERE / "design.json").read_bytes())


def instant(value):
    try:
        time = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
    except (TypeError, AttributeError, ValueError) as exc:
        raise ContractError("invalid_utc_time") from exc
    if time.utcoffset() != dt.timedelta(0):
        raise ContractError("utc_required")
    return time


def number(value):
    if not isinstance(value, str):
        raise ContractError("decimal_string_required")
    try:
        result = Decimal(value)
    except InvalidOperation as exc:
        raise ContractError("invalid_decimal") from exc
    if not result.is_finite():
        raise ContractError("nonfinite_value")
    return result


def identity_hash(value):
    if not isinstance(value, str) or not re.fullmatch(r"[0-9a-f]{64}", value):
        raise ContractError("invalid_sha256")


def target_identity(outcome, start, end, config):
    if outcome not in config["price_outcomes"]:
        raise ContractError("unknown_outcome")
    a, b = instant(start), instant(end)
    if a.weekday() != 0 or a.time().replace(tzinfo=None) != dt.time(0) or b - a != dt.timedelta(days=7):
        raise ContractError("target_not_seven_day_monday_window")
    definition = config["price_outcomes"][outcome]
    return hash_object({"design_sha256": hash_object(config), "outcome_id": outcome,
                        "definition_sha256": hash_object(definition), "unit": definition["unit"],
                        "target_start_utc": a.isoformat(), "target_end_utc": b.isoformat()})


def slot_identity(body):
    return hash_object({key: body[key] for key in ("mode", "design_sha256", "outcome_id", "target_id", "model_id", "model_recipe_sha256")})


def seal_synthetic(body):
    record = {"prediction_id": slot_identity(body), "body_sha256": hash_object(body), "body": body}
    validate_prediction(record)
    return record


def validate_prediction(record, config=None):
    config = design() if config is None else config
    try:
        body = record["body"]
        if body["mode"] != MODE:
            raise ContractError("production_blocked_pilot_pending")
        if body["design_sha256"] != hash_object(config):
            raise ContractError("design_hash_mismatch")
        if record["body_sha256"] != hash_object(body) or record["prediction_id"] != slot_identity(body):
            raise ContractError("immutable_prediction_hash_mismatch")
        outcome, model = body["outcome_id"], body["model_id"]
        definition, recipe = config["price_outcomes"][outcome], config["recipes"][model]
        if body["unit"] != definition["unit"] or body["price_definition_sha256"] != hash_object(definition):
            raise ContractError("price_definition_or_unit_changed")
        if body["model_recipe_sha256"] != hash_object(recipe):
            raise ContractError("model_recipe_changed")
        if body["target_id"] != target_identity(outcome, body["target_start_utc"], body["target_end_utc"], config):
            raise ContractError("target_identity_mismatch")
        issued, saved, target_start = map(instant, (body["issued_utc"], body["saved_utc"], body["target_start_utc"]))
        if not issued <= saved < target_start:
            raise ContractError("retrospective_or_late_prediction")
        value = number(body["value"])
        if model == "zero_return" and value != 0:
            raise ContractError("zero_return_baseline_must_be_zero")
        inputs = body["input_evidence"]
        if not isinstance(inputs, list) or not inputs:
            raise ContractError("input_evidence_required")
        seen, roles = set(), set()
        for item in inputs:
            if item["artifact_id"] in seen:
                raise ContractError("duplicate_input_artifact")
            seen.add(item["artifact_id"]); roles.add(item["role"])
            identity_hash(item["artifact_sha256"])
            if instant(item["available_utc"]) > issued or instant(item["observation_end_utc"]) > issued:
                raise ContractError("future_input_leakage")
        if not set(recipe["required_input_roles"]) <= roles:
            raise ContractError("required_input_role_missing")
    except (KeyError, TypeError) as exc:
        raise ContractError("incomplete_prediction_schema") from exc
    return True


def write_synthetic_record(store, record):
    """Test/demo storage only: one semantic slot, no value-revision overwrite."""
    validate_prediction(record)
    directory = Path(store)
    directory.mkdir(parents=True, exist_ok=True)
    target = directory / (record["prediction_id"] + ".json")
    payload = canonical(record)
    descriptor, temporary = tempfile.mkstemp(prefix=".synthetic-", dir=directory)
    try:
        with os.fdopen(descriptor, "wb") as output:
            output.write(payload); output.flush(); os.fsync(output.fileno())
        try:
            os.link(temporary, target)
        except FileExistsError:
            if target.read_bytes() != payload:
                raise ContractError("prediction_slot_already_written")
    finally:
        os.unlink(temporary)
    return target


def issue_production_prediction(*args, **kwargs):
    raise ContractError("production_blocked_pilot_pending")


def validate_target(target, config):
    try:
        if target["mode"] != MODE:
            raise ContractError("non_synthetic_target_blocked")
        definition = config["price_outcomes"][target["outcome_id"]]
        if target["unit"] != definition["unit"] or target["price_definition_sha256"] != hash_object(definition):
            raise ContractError("target_definition_or_unit_changed")
        expected = target_identity(target["outcome_id"], target["target_start_utc"], target["target_end_utc"], config)
        if target["target_id"] != expected:
            raise ContractError("target_identity_mismatch")
        if target["value"] is None:
            if not target.get("missing_reason"):
                raise ContractError("missing_target_needs_reason")
        else:
            number(target["value"])
            if instant(target["available_utc"]) < instant(target["target_end_utc"]):
                raise ContractError("target_not_closed_at_availability")
    except (KeyError, TypeError) as exc:
        raise ContractError("incomplete_target_schema") from exc


def paired_score(records, targets, outcome, baseline, as_of, config=None):
    config = design() if config is None else config
    if baseline not in config["baseline_models"]:
        raise ContractError("baseline_not_predeclared")
    if outcome not in config["price_outcomes"]:
        raise ContractError("unknown_outcome")
    candidate = config["candidate_model"]
    by_slot = {}
    target_map = {}
    for target in targets:
        validate_target(target, config)
        if target["target_id"] in target_map:
            raise ContractError("duplicate_target")
        target_map[target["target_id"]] = target
    for record in records:
        validate_prediction(record, config)
        body = record["body"]
        slot = (body["target_id"], body["model_id"])
        if slot in by_slot:
            raise ContractError("duplicate_prediction_slot")
        if body["target_id"] not in target_map:
            raise ContractError("prediction_target_not_in_plan")
        by_slot[slot] = body
    now = instant(as_of)
    errors, excluded = [], []
    for target in targets:
        if target["outcome_id"] != outcome:
            continue
        tid = target["target_id"]
        reason = None
        if instant(target["target_end_utc"]) > now:
            reason = "target_window_not_closed"
        elif target["value"] is None:
            reason = "missing_target:" + target["missing_reason"]
        elif instant(target["available_utc"]) > now:
            reason = "target_not_yet_available"
        elif (tid, baseline) not in by_slot:
            reason = "missing_baseline_prediction"
        elif (tid, candidate) not in by_slot:
            reason = "missing_candidate_prediction"
        if reason:
            excluded.append({"target_id": tid, "reason": reason}); continue
        b, c = by_slot[(tid, baseline)], by_slot[(tid, candidate)]
        if instant(b["issued_utc"]) != instant(c["issued_utc"]):
            raise ContractError("unpaired_forecast_origin")
        y = number(target["value"])
        errors.append((tid, y - number(b["value"]), y - number(c["value"])))
    n = len(errors)
    with localcontext() as ctx:
        ctx.prec = 50
        if n:
            absolute_b = sum(abs(e[1]) for e in errors)
            absolute_c = sum(abs(e[2]) for e in errors)
            mae_b = absolute_b / n
            mae_c = absolute_c / n
            rmse_b = (sum(e[1] ** 2 for e in errors) / n).sqrt()
            rmse_c = (sum(e[2] ** 2 for e in errors) / n).sqrt()
            gain = 100 * (absolute_b - absolute_c) / absolute_b if absolute_b else None
            loss_difference = (absolute_b - absolute_c) / n
        else:
            mae_b = mae_c = rmse_b = rmse_c = gain = loss_difference = None
    text = lambda value: None if value is None else format(value, "f")
    return {"mode": MODE, "outcome_id": outcome, "unit": config["price_outcomes"][outcome]["unit"],
            "baseline": baseline, "candidate": candidate, "paired_targets": n,
            "selected_target_ids": [row[0] for row in errors], "excluded": excluded,
            "baseline_mae": text(mae_b), "candidate_mae": text(mae_c), "baseline_rmse": text(rmse_b), "candidate_rmse": text(rmse_c),
            "mean_absolute_loss_difference": text(loss_difference), "relative_mae_improvement_percent": text(gain),
            "relative_gain_status": "NO_PAIRED_TARGETS" if not n else "UNDEFINED_ZERO_BASELINE_MAE" if mae_b == 0 else "DEFINED",
            "operational_40_target_support": n >= config["operational_minimum_paired_targets"],
            "power_established": False, "confidence_interval": None, "holm_adjusted_p": None,
            "scientific_gate": "NOT_EVALUATED_SYNTHETIC_ONLY_UNFIXED_DEPENDENCE_PROTOCOL"}
