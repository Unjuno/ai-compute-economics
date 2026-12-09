"""Stdlib fixed-task evidence evaluator. Never calls a model, network or payment API.

Synthetic inputs remain synthetic even when invoice-shaped fields validate.
Evidence hashes establish supplied-record consistency, not issuer authenticity.
"""
from datetime import datetime
from decimal import Decimal, InvalidOperation, localcontext
import argparse
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent


class Rejected(ValueError):
    pass


def require(ok, reason):
    if not ok:
        raise Rejected(reason)


def decimal(value):
    require(isinstance(value, (str, int)) and not isinstance(value, bool), "decimal_must_be_string_or_integer")
    try:
        result = Decimal(value)
    except InvalidOperation as exc:
        raise Rejected("invalid_decimal") from exc
    require(result.is_finite() and result >= 0, "nonfinite_or_negative_amount")
    return result


def evidence(ref, store, artifact_class, parsed=False):
    require(isinstance(ref, dict) and set(ref) == {"id", "sha256"}, "missing_evidence_reference")
    require(ref["id"] in store["materials"], "missing_evidence_record")
    record = store["materials"][ref["id"]]
    require(record["artifact_class"] == artifact_class == store["artifact_class"], "evidence_artifact_class_mismatch")
    require(isinstance(record["body"], str), "evidence_body_not_text")
    body = record["body"]
    require(hashlib.sha256(body.encode()).hexdigest() == ref["sha256"], "evidence_hash_mismatch")
    if not parsed:
        return body
    doc = json.loads(body)
    require(doc["artifact_class"] == artifact_class, "evidence_body_class_mismatch")
    return doc


def stamp(value):
    require(isinstance(value, str), "timestamp_not_text")
    result = datetime.fromisoformat(value.replace("Z", "+00:00"))
    require(result.tzinfo is not None and result.utcoffset().total_seconds() == 0, "utc_timezone_required")
    return result


def _evaluate(bundle, store, schema=None):
    schema = schema or json.loads((ROOT / "schema.json").read_text())
    artifact_class = bundle.get("artifact_class", "UNDECLARED") if isinstance(bundle, dict) else "UNDECLARED"
    result = {"artifact_class": artifact_class, "experiment_id": bundle.get("experiment_id") if isinstance(bundle, dict) else None,
              "structure_gate": "REJECT", "research_evidence_gate": "SYNTHETIC_TEST_ONLY" if artifact_class == "SYNTHETIC_TEST_ONLY" else "REQUIRES_INDEPENDENT_REVIEW",
              "confirmed_research_cost_gate": "NOT_CONFIRMED", "uncertainties": [], "errors": [], "metrics": None}
    uncertainty = result["uncertainties"]

    def field(node, name, allow_na=False):
        require(isinstance(node, dict) and node.get("status") in schema["field_statuses"], "invalid_status:" + name)
        if node["status"] == "unknown":
            require(node.get("value") is None and bool(node.get("reason")), "unknown_requires_reason:" + name)
            uncertainty.append("unknown:" + name)
            return None
        if node["status"] == "not_applicable":
            require(allow_na and node.get("value") is None and bool(node.get("reason")), "inapplicable_required_field:" + name)
            return None
        require(node.get("value") is not None, "known_value_missing:" + name)
        return node["value"]

    try:
        require(isinstance(bundle, dict) and isinstance(store, dict), "bundle_and_store_must_be_objects")
        require(set(schema["required_bundle"]) <= bundle.keys(), "missing_bundle_field")
        require(artifact_class in schema["artifact_classes"], "invalid_artifact_class")
        require(bundle["protocol_id"] == schema["protocol_id"], "protocol_mismatch")
        require(bundle["currency"] == "USD", "unsupported_currency_no_fx")
        group = bundle["task_group"]
        require(group["aggregation"] == "fixed_equal_task_mix" and group["validator"] == schema["validator"], "unsupported_group_definition")
        repetitions = group["repetitions_per_task"]
        require(type(repetitions) is int and repetitions > 0, "invalid_repetitions")
        require(isinstance(bundle["tasks"], list) and bundle["tasks"], "empty_or_invalid_task_list")
        require(isinstance(bundle["trials"], list), "invalid_trial_list")
        tasks = {task["task_id"]: task for task in bundle["tasks"]}
        require(len(tasks) == len(bundle["tasks"]) and set(tasks) == set(group["task_ids"]), "task_set_mismatch")
        require(len(set(group["task_ids"])) == len(group["task_ids"]), "duplicate_group_task")
        answers = {}
        for task_id, task in tasks.items():
            require(task["task_group_id"] == group["id"] and task["task_revision"], "mixed_task_groups")
            require(task["validator"] == schema["validator"], "validator_mismatch")
            evidence(task["input_ref"], store, artifact_class)
            answers[task_id] = evidence(task["expected_ref"], store, artifact_class).strip()
        evidence(bundle["prompt_ref"], store, artifact_class)
        model = bundle["model"]
        require(model["provider"] and model["model_id"], "model_identity_missing")
        revision = field(model["fixed_revision"], "fixed_revision")
        if revision is not None:
            source = evidence(model["revision_evidence_ref"], store, artifact_class, True)
            require(source["fixed_revision"] == revision and source["model_id"] == model["model_id"] and source["provider"] == model["provider"], "revision_evidence_mismatch")
        execution = bundle["execution"]
        require(set(schema["required_execution"]) <= execution.keys(), "missing_execution_field")
        require(execution["mode"] in {"local", "provider_api"}, "execution_mode")
        for name in schema["required_execution"]:
            if name != "mode":
                value = field(execution[name], name)
                if name == "hardware_clock" and value is not None:
                    require(execution[name].get("unit") == "Hz" and decimal(value) > 0, "clock_unit_or_value")
                if name == "batch_size" and value is not None:
                    require(type(value) is int and value > 0, "batch_size")
        require(set(schema["required_decoding"]) <= bundle["decoding"].keys(), "missing_decoding_field")
        for name in schema["required_decoding"]:
            value = field(bundle["decoding"][name], "decoding." + name, allow_na=name == "reasoning_effort")
            if value is not None and name == "temperature": require(decimal(value) <= 2, "temperature_range")
            if value is not None and name == "top_p": require(0 < decimal(value) <= 1, "top_p_range")
            if value is not None and name == "max_output_tokens": require(type(value) is int and value > 0, "token_limit")
            if value is not None and name == "seed": require(type(value) is int and value >= 0, "seed_range")
        require(set(schema["required_pricing_context"]) <= bundle["pricing_context"].keys(), "missing_pricing_context")
        pricing_context = {name: field(bundle["pricing_context"][name], "pricing." + name) for name in schema["required_pricing_context"]}
        seen_trials, seen_attempts, support = set(), set(), set()
        attempts = successes = retries = input_tokens = output_tokens = 0
        elapsed = Decimal(0)
        cost_amounts, kinds = [], set()
        usage_complete = True
        for trial in bundle["trials"]:
            require(set(schema["required_trial"]) <= trial.keys(), "missing_trial_field")
            require(trial["trial_id"] not in seen_trials, "duplicate_trial")
            seen_trials.add(trial["trial_id"])
            require(trial["task_group_id"] == group["id"] and trial["task_id"] in tasks, "mixed_task_groups")
            task = tasks[trial["task_id"]]
            require(trial["task_revision"] == task["task_revision"] and trial["input_sha256"] == task["input_ref"]["sha256"], "task_revision_or_input_hash_mismatch")
            pair = (trial["task_id"], trial["repeat_index"])
            require(type(trial["repeat_index"]) is int and 1 <= trial["repeat_index"] <= repetitions and pair not in support, "repeat_support_mismatch")
            support.add(pair)
            count = len(trial["attempts"])
            require(1 <= count <= schema["max_attempts_per_trial"], "retry_limit")
            require(len(trial["inter_attempt_wait_seconds"]) == count - 1, "retry_wait_missing")
            waits = [decimal(x) for x in trial["inter_attempt_wait_seconds"]]
            elapsed += sum(waits, Decimal(0))
            done, previous = False, None
            for position, attempt in enumerate(trial["attempts"], 1):
                require(not done, "attempt_after_success")
                require(set(schema["required_attempt"]) <= attempt.keys(), "missing_attempt_field")
                require(attempt["attempt_id"] not in seen_attempts and attempt["attempt_index"] == position, "attempt_identity")
                seen_attempts.add(attempt["attempt_id"])
                require(attempt["status"] in schema["attempt_statuses"], "attempt_status")
                measured = evidence(attempt["measurement_ref"], store, artifact_class, True)
                for name in ["attempt_id", "attempt_index", "status", "output_text", "started_utc", "finished_utc", "elapsed_seconds", "usage"]:
                    require(measured[name] == attempt[name], "measurement_receipt_mismatch:" + name)
                require(measured["input_sha256"] == trial["input_sha256"] and measured["task_id"] == trial["task_id"] and measured["task_revision"] == trial["task_revision"], "measurement_task_binding")
                require(measured["prompt_sha256"] == bundle["prompt_ref"]["sha256"] and measured["model_id"] == model["model_id"], "measurement_prompt_model_binding")
                if revision is not None: require(measured["reported_model_revision"] == revision, "measurement_revision_binding")
                start, finish = stamp(attempt["started_utc"]), stamp(attempt["finished_utc"])
                duration = decimal(attempt["elapsed_seconds"])
                require(finish >= start and abs(Decimal(str((finish-start).total_seconds())) - duration) <= Decimal("0.001"), "timing_inconsistent")
                if previous is not None: require(Decimal(str((start-previous).total_seconds())) == waits[position-2], "retry_wait_clock_mismatch")
                previous = finish
                elapsed += duration
                attempts += 1
                retries += position > 1
                usage = attempt["usage"]
                require(set(schema["required_usage"]) <= usage.keys(), "missing_usage_field")
                observed_usage = all(type(usage[k]) is int and usage[k] >= 0 for k in ["input_tokens", "output_tokens", "cache_read_tokens", "cache_write_tokens"])
                if not observed_usage:
                    require(all(usage[k] is None or (type(usage[k]) is int and usage[k] >= 0) for k in ["input_tokens", "output_tokens", "cache_read_tokens", "cache_write_tokens"]), "invalid_token_count")
                    uncertainty.append("unknown_actual_usage:" + attempt["attempt_id"])
                    usage_complete = False
                else:
                    input_tokens += usage["input_tokens"]
                    output_tokens += usage["output_tokens"]
                supported_billing = observed_usage and usage["cache_read_tokens"] == usage["cache_write_tokens"] == 0 and usage["other_billable_units"] == [] and usage["output_includes_reasoning"] is True
                if not supported_billing: uncertainty.append("unsupported_or_unknown_usage_scope:" + attempt["attempt_id"])
                cost = attempt["cost"]
                require(set(schema["required_cost"]) <= cost.keys() and cost["kind"] in schema["cost_kinds"], "cost_schema")
                require(cost["currency"] == bundle["currency"] and cost["scope"] == bundle["cost_scope"], "mixed_currency_or_cost_scope")
                kinds.add(cost["kind"])
                amount = None
                if cost["kind"] == "unknown":
                    require(cost["amount"] is None, "unknown_cost_not_zero")
                    uncertainty.append("unknown_attempt_cost:" + attempt["attempt_id"])
                elif cost["kind"] == "posted_rate_estimate":
                    source = evidence(cost["evidence_ref"], store, artifact_class, True)
                    require(set(schema["required_rate"]) <= source.keys(), "missing_rate_basis_field")
                    require(source["kind"] == cost["kind"] and source["currency"] == bundle["currency"] and source["scope"] == bundle["cost_scope"], "rate_identity")
                    require(source["provider"] == model["provider"] and source["model_id"] == model["model_id"], "rate_model_identity")
                    require(source["rate_unit"] == "currency_per_token_block" and source["price_version"] and source["source_locator"], "rate_unit_version_or_source_missing")
                    require(type(source["per_tokens"]) is int and source["per_tokens"] > 0, "rate_denominator")
                    require(cost["allocation"] == "token_estimate" and cost["amount"] is None, "estimate_not_invoice_amount")
                    require(stamp(source["effective_start_utc"]) <= start, "future_rate")
                    stamp(source["captured_utc"])
                    bounded_rate = source["effective_end_utc"] is not None
                    if bounded_rate: require(start < stamp(source["effective_end_utc"]), "expired_rate")
                    else: uncertainty.append("rate_validity_end_unresolved:" + attempt["attempt_id"])
                    matched_scope = all(v is not None for v in pricing_context.values()) and source["pricing_context"] == pricing_context
                    if supported_billing and bounded_rate and matched_scope and revision is not None and source["model_revision"] == revision:
                        with localcontext() as ctx:
                            ctx.prec = 50
                            amount = (usage["input_tokens"] * decimal(source["input_rate"]) + usage["output_tokens"] * decimal(source["output_rate"])) / Decimal(source["per_tokens"]) + decimal(source["fee_per_attempt"])
                    else:
                        uncertainty.append("rate_scope_or_revision_unresolved:" + attempt["attempt_id"])
                else:
                    source = evidence(cost["evidence_ref"], store, artifact_class, True)
                    require(cost["allocation"] == source["allocation"] == "exact_attempt", "cost_allocation_not_exact")
                    require(source["attempt_id"] == attempt["attempt_id"] and source["kind"] == cost["kind"] and source["currency"] == cost["currency"] and source["scope"] == cost["scope"] and source["invoice_or_charge_id"], "charge_evidence_mismatch")
                    amount = decimal(cost["amount"])
                    require(decimal(source["amount"]) == amount, "charge_amount_mismatch")
                cost_amounts.append(amount)
                if attempt["status"] == "completed":
                    require(isinstance(attempt["output_text"], str), "completed_output_missing")
                    done = attempt["output_text"].strip() == answers[trial["task_id"]]
                else:
                    require(attempt["output_text"] is None, "failed_status_has_output")
            require(done or count == schema["max_attempts_per_trial"], "missing_required_retry")
            successes += done
        required_support = {(task, rep) for task in tasks for rep in range(1, repetitions+1)}
        require(support == required_support, "missing_planned_trial")
        if len(kinds) != 1: uncertainty.append("mixed_cost_evidence_kinds")
        with localcontext() as ctx:
            ctx.prec = 50
            total_cost = sum(cost_amounts, Decimal(0)) if len(kinds) == 1 and all(x is not None for x in cost_amounts) else None
            metrics = {"planned_trials": len(required_support), "attempts": attempts, "successes": successes,
                       "failed_trials": len(required_support)-successes, "retry_attempts": retries,
                       "success_fraction": str(Decimal(successes)/Decimal(len(required_support))),
                       "total_elapsed_seconds": str(elapsed), "seconds_per_success": str(elapsed/Decimal(successes)) if successes else None,
                       "input_tokens": input_tokens if usage_complete else None, "output_tokens": output_tokens if usage_complete else None,
                       "currency": bundle["currency"], "cost_evidence_kind": next(iter(kinds)) if len(kinds) == 1 else "mixed_unpooled",
                       "total_cost": str(total_cost) if total_cost is not None else None,
                       "cost_per_success": str(total_cost/Decimal(successes)) if total_cost is not None and successes else None,
                       "zero_success_rule": "UNDEFINED_NOT_ZERO" if not successes else "not_triggered"}
        result["metrics"] = metrics
        result["uncertainties"] = sorted(set(uncertainty))
        result["structure_gate"] = "UNCERTAIN" if uncertainty else "PASS"
        if artifact_class == "SYNTHETIC_TEST_ONLY": result["confirmed_research_cost_gate"] = "SYNTHETIC_TEST_ONLY"
        elif not uncertainty and kinds == {"invoice_allocated"}: result["confirmed_research_cost_gate"] = "INVOICE_RECORDS_CONSISTENT_PENDING_EXTERNAL_REVIEW"
        else: result["confirmed_research_cost_gate"] = "NOT_CONFIRMED"
    except (Rejected, KeyError, TypeError, ValueError, InvalidOperation, AttributeError) as exc:
        result["errors"] = [str(exc)]
    return result


def evaluate(bundle, store, schema=None):
    with localcontext() as ctx:
        ctx.prec = 50
        return _evaluate(bundle, store, schema)


def compare(left, right, left_result, right_result):
    same = all(left[key] == right[key] for key in ["protocol_id", "task_group", "tasks", "prompt_ref", "execution", "decoding", "pricing_context", "currency", "cost_scope"])
    if not same: return {"structure_compatible": False, "research_comparison_gate": "REJECT_INCOMPATIBLE_TASK_OR_PROTOCOL"}
    if left_result["structure_gate"] != "PASS" or right_result["structure_gate"] != "PASS": return {"structure_compatible": False, "research_comparison_gate": "UNCERTAIN_INPUT_EVIDENCE"}
    if left_result["metrics"]["cost_evidence_kind"] != right_result["metrics"]["cost_evidence_kind"]: return {"structure_compatible": False, "research_comparison_gate": "REJECT_INCOMPATIBLE_COST_BASIS"}
    if left["artifact_class"] != right["artifact_class"]: return {"structure_compatible": False, "research_comparison_gate": "REJECT_SYNTHETIC_REAL_MIX"}
    return {"structure_compatible": True, "research_comparison_gate": "SYNTHETIC_TEST_ONLY" if left["artifact_class"] == "SYNTHETIC_TEST_ONLY" else "REQUIRES_INDEPENDENT_REVIEW_NO_CAUSAL_CLAIM"}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--materials", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(evaluate(json.loads(args.input.read_text()), json.loads(args.materials.read_text())), ensure_ascii=False, indent=2))
