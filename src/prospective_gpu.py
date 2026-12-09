"""CP49: two bounded, anonymous GPU aggregate requests, separate CP46 config."""
from __future__ import annotations

import argparse
import datetime as dt
from decimal import Decimal, InvalidOperation, localcontext
import json
from pathlib import Path
import platform
import re
import time
import urllib.error
import urllib.parse
import uuid

from src import prospective as p

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "data/collection_49/gpu_source.json"
COLLECTOR_BYTES = Path(__file__).read_bytes()
DAY = dt.timedelta(days=1)


def source_config():
    return json.loads(CONFIG.read_bytes())


def promql(kind):
    metric = source_config()["metrics"][kind]
    return 'avg_over_time(' + metric + '{gpu_name=~"H100 SXM|A100 SXM4",verified="yes",rented=~"yes|no",datacenter=~"yes|no",gpu_count_range=~"1-3|4-7|8[+]"}[1d])'


def request_url(kind, first, last):
    midnight = lambda date: int(dt.datetime.combine(date, dt.time(), p.UTC).timestamp())
    return source_config()["entry_url"] + "?" + urllib.parse.urlencode({
        "query": promql(kind), "start": midnight(first + DAY), "end": midnight(last + DAY), "step": 86400})


def parse_metric(kind, body, first, last, started):
    if not isinstance(body, dict) or body.get("status") != "success" or not isinstance(body.get("data"), dict):
        raise p.CaptureError("gpu_api_schema")
    if body["data"].get("resultType") != "matrix" or not isinstance(body["data"].get("result"), list):
        raise p.CaptureError("gpu_matrix_schema")
    if body.get("warnings"):
        raise p.CaptureError("gpu_source_warnings_require_review")
    spec = source_config()
    rows, keys_without_regime, labels, invalid = {}, set(), [], []
    point_count = 0
    for series in body["data"]["result"]:
        if not isinstance(series, dict) or not isinstance(series.get("metric"), dict) or not isinstance(series.get("values"), list):
            raise p.CaptureError("gpu_series_schema")
        metric = series["metric"]
        if metric.get("gpu_name") not in spec["gpu_models"] or any(metric.get(key) not in choices for key, choices in spec["filters"].items()):
            raise p.CaptureError("gpu_stratum_identity")
        labels.append(dict(metric))
        for point in series["values"]:
            point_count += 1
            if not isinstance(point, list) or len(point) != 2:
                raise p.CaptureError("gpu_point_schema")
            stamp, value = point
            if not isinstance(stamp, (int, float)) or isinstance(stamp, bool) or stamp % 86400:
                raise p.CaptureError("gpu_midnight_identity")
            instant = dt.datetime.fromtimestamp(stamp, p.UTC)
            day = (instant - DAY).date()
            if not first <= day <= last or instant > started:
                raise p.CaptureError("gpu_day_not_closed_or_requested")
            short_key = (metric["gpu_name"], str(day), metric["rented"], metric["datacenter"], metric["gpu_count_range"])
            if short_key in keys_without_regime:
                raise p.CaptureError("gpu_overlapping_source_stratum_day")
            keys_without_regime.add(short_key)
            key = short_key + (metric.get("instance", ""), metric.get("job", ""))
            try:
                number = Decimal(str(value))
                if not number.is_finite() or number < 0:
                    raise InvalidOperation
            except (InvalidOperation, ValueError):
                number = None
                invalid.append({"key": list(key), "value": str(value)})
            rows[key] = number
    return rows, {"series": len(labels), "points": point_count, "source_series_labels": labels, "invalid_points": invalid}


def derive(payloads, first, last, started):
    if set(payloads) != {"count", "p50"}:
        raise p.CaptureError("gpu_missing_metric_payload")
    counts, count_meta = parse_metric("count", payloads["count"], first, last, started)
    prices, price_meta = parse_metric("p50", payloads["p50"], first, last, started)
    spec = source_config()
    days = [first + DAY * i for i in range(7)]
    daily = []
    for model in spec["gpu_models"]:
        for day in days:
            for state in ("yes", "no"):
                prefix = (model, str(day), state)
                selected = {key: value for key, value in counts.items() if key[:3] == prefix}
                qs = {key: value for key, value in prices.items() if key[:3] == prefix}
                count_missing = sorted([list(pair) for pair in {(dc, bundle) for dc in ("yes", "no") for bundle in ("1-3", "4-7", "8+")} - {key[3:5] for key in selected}])
                invalid_counts = [list(key[3:]) for key, value in selected.items() if value is None]
                positive = {key: value for key, value in selected.items() if value is not None and value > 0}
                supported = {key: value for key, value in positive.items() if key in qs and qs[key] is not None and qs[key] > 0 and qs[key] != Decimal(128)}
                missing_prices = [list(key[3:]) for key in positive if key not in supported]
                orphan = [list(key[3:]) for key in qs if key not in selected]
                source_labels = sorted({key[-2:] for key in selected} | {key[-2:] for key in qs})
                identity_ok = len(source_labels) == 1 and all(source_labels[0])
                valid_count = bool(selected) and not invalid_counts and identity_ok
                total = sum((value for value in selected.values() if value is not None), Decimal(0)) if valid_count else None
                valid_price = valid_count and bool(positive) and not missing_prices and not orphan
                proxy = None
                if valid_price:
                    with localcontext() as context:
                        context.prec = 40
                        proxy = str(sum((value * qs[key] for key, value in supported.items()), Decimal(0)) / sum(supported.values(), Decimal(0)))
                daily.append({"gpu_name": model, "day_utc": str(day), "rented": state,
                              "observed_count_strata": len(selected), "missing_count_strata": count_missing,
                              "invalid_count_strata": invalid_counts, "zero_count_strata": sum(value == 0 for value in selected.values()),
                              "observed_count_sum": str(total) if total is not None else None,
                              "positive_count_strata_without_valid_price": missing_prices, "orphan_price_strata": orphan,
                              "source_instance_jobs": [list(x) for x in source_labels], "source_identity_complete": identity_ok,
                              "offer_proxy_usd_per_gpu_hour": proxy,
                              "scope": "observed strata only; absent stratum count unknown, not zero; offer proxy not paid price"})
    periods = []
    for model in spec["gpu_models"]:
        for state in ("yes", "no"):
            selected = [row for row in daily if row["gpu_name"] == model and row["rented"] == state]
            counts_ok = [row for row in selected if row["observed_count_sum"] is not None]
            prices_ok = [row for row in selected if row["offer_proxy_usd_per_gpu_hour"] is not None]
            regimes = sorted({tuple(pair) for row in selected for pair in row["source_instance_jobs"]})
            stable = len(regimes) == 1 and all(regimes[0])
            def complete_mean(rows, field):
                if len(rows) != 7 or not stable:
                    return None
                with localcontext() as context:
                    context.prec = 40
                    return str(sum((Decimal(row[field]) for row in rows), Decimal(0)) / Decimal(7))
            periods.append({"gpu_name": model, "rented": state, "first_day_utc": str(first), "last_day_utc": str(last),
                            "observed_count_days": len(counts_ok), "valid_price_days": len(prices_ok),
                            "source_instance_jobs": [list(x) for x in regimes], "stable_source_identity": stable,
                            "mean_observed_count": complete_mean(counts_ok, "observed_count_sum"),
                            "mean_daily_offer_proxy_usd_per_gpu_hour": complete_mean(prices_ok, "offer_proxy_usd_per_gpu_hour"),
                            "missing_possible_stratum_day_count": sum(len(row["missing_count_strata"]) for row in selected),
                            "complete_observed_support": len(counts_ok) == len(prices_ok) == 7 and stable})
    return {"observation_begin_utc": str(first) + "T00:00:00Z", "observation_end_utc_exclusive": str(last + DAY) + "T00:00:00Z",
            "metrics": {"count": count_meta, "p50": price_meta}, "daily": daily, "periods": periods,
            "coverage": "complete_for_reported_strata" if all(row["complete_observed_support"] for row in periods) else "partial",
            "all_possible_count_strata_present": not any(row["missing_count_strata"] for row in daily),
            "source_publication_utc": None, "source_effective_utc": None,
            "limits": "Two public metric queries; no independent aggregate-count reconciliation in this capture. Absent strata are unknown, not zeros. No pooled transaction median, usage, capacity census, or causality."}


def save(store, receipt):
    for name, data, folder, suffix in (("collector_sha256", COLLECTOR_BYTES, "software", ".py"),
                                      ("shared_collector_sha256", p.COLLECTOR_BYTES, "software", ".py"),
                                      ("source_config_sha256", CONFIG.read_bytes(), "configs", ".json")):
        if p.digest(data) != receipt[name]:
            raise p.CaptureError("runtime_changed_during_capture")
        p.immutable_write(store / folder / (receipt[name] + suffix), data)
    raw = p.encode(receipt)
    path = store / "receipts" / (p.digest(raw) + ".json")
    p.immutable_write(path, raw)
    return path


def receipt_base(week, started):
    spec = source_config()
    return {"schema_version": 1, "source": spec["source"], "attempt_id": uuid.uuid4().hex,
               "kind": "weekly" if week else "ad_hoc", "week_label_utc": week, "started_utc": p.utc_text(started),
               "finished_utc": None, "available_to_analysis_utc": None, "timeliness": None,
               "collector_sha256": p.digest(COLLECTOR_BYTES), "shared_collector_sha256": p.digest(p.COLLECTOR_BYTES),
               "source_config_sha256": p.digest(CONFIG.read_bytes()), "license": spec["license"], "raw_redistribution": spec["raw_redistribution"],
               "runtime": {"python": platform.python_version(), "implementation": platform.python_implementation(), "platform": platform.platform(), "decimal_precision": 40, "clock_timezone": "UTC"},
               "status": "failed", "error_code": None, "requests": [], "metadata": None}


def capture(store, week=None, *, fetch=p.bounded_get, clock=p.now_utc, wait=time.sleep):
    store = p.safe_store(Path(store))
    spec, started = source_config(), clock()
    if week and started <= p.week_window(week)[0]:
        raise p.CaptureError("scheduled_week_not_closed")
    first, last = p.period(week, started)
    receipt = receipt_base(week, started)
    payloads = {}
    try:
        for number, kind in enumerate(("count", "p50")):
            if number:
                wait(spec["minimum_request_spacing_seconds"])
            url = request_url(kind, first, last)
            request = {"metric_kind": kind, "url": url, "query": promql(kind), "started_utc": p.utc_text(clock()),
                       "finished_utc": None, "status": "failed", "http_status": None, "bytes": None, "body_sha256": None}
            receipt["requests"].append(request)
            body, headers = fetch(url, spec)
            if not isinstance(body, bytes) or len(body) > spec["max_response_bytes"]:
                raise p.CaptureError("response_too_large")
            if headers.get("http_status") != 200:
                raise p.CaptureError("http_not_200")
            if headers.get("response_url", url) != url:
                raise p.CaptureError("response_url_changed")
            request.update({key: headers.get(key) for key in ("http_status", "response_url", "http_date", "content_type", "etag", "last_modified")})
            request.update({"finished_utc": p.utc_text(clock()), "status": "captured", "bytes": len(body), "body_sha256": p.digest(body)})
            p.immutable_write(store / "blobs" / (p.digest(body) + ".json"), body)
            payloads[kind] = json.loads(body)
        receipt["metadata"] = derive(payloads, first, last, started)
        receipt["status"] = "captured"
    except (p.CaptureError, KeyError, TypeError, ValueError, AttributeError, InvalidOperation, OverflowError,
            urllib.error.URLError, TimeoutError, OSError) as error:
        receipt["error_code"] = str(error) if isinstance(error, p.CaptureError) else type(error).__name__
        if receipt["requests"]:
            request = receipt["requests"][-1]
            request["finished_utc"] = request["finished_utc"] or p.utc_text(clock())
            if isinstance(error, urllib.error.HTTPError):
                request["http_status"] = error.code
    finished = clock()
    receipt["finished_utc"] = p.utc_text(finished)
    receipt["timeliness"] = p.timing(week, started, finished)
    if receipt["status"] == "captured":
        receipt["available_to_analysis_utc"] = receipt["finished_utc"]
    path = save(store, receipt)
    return {"receipt_file": str(path), "receipt_sha256": path.stem, **receipt}


def verify(store):
    store, spec = p.safe_store(Path(store)), source_config()
    attempts, count, blobs = set(), 0, set()
    for path, receipt in p.read_receipts(store):
        count += 1
        if p.digest(path.read_bytes()) != path.stem or receipt["source"] != spec["source"] or receipt["schema_version"] != 1:
            raise p.CaptureError("gpu_receipt_hash_schema")
        if not re.fullmatch(r"[0-9a-f]{32}", receipt["attempt_id"]) or receipt["attempt_id"] in attempts:
            raise p.CaptureError("gpu_attempt_identity")
        attempts.add(receipt["attempt_id"])
        for field, folder, suffix in (("collector_sha256", "software", ".py"), ("shared_collector_sha256", "software", ".py"), ("source_config_sha256", "configs", ".json")):
            sha = receipt[field]
            if not re.fullmatch(r"[0-9a-f]{64}", sha) or p.digest((store / folder / (sha + suffix)).read_bytes()) != sha:
                raise p.CaptureError("gpu_runtime_archive_hash")
        if receipt["source_config_sha256"] != p.digest(CONFIG.read_bytes()):
            raise p.CaptureError("configuration_revision_requires_pinned_verifier")
        if receipt["license"] != spec["license"] or receipt["raw_redistribution"] != spec["raw_redistribution"]:
            raise p.CaptureError("gpu_rights_metadata")
        started, finished = p.parse_time(receipt["started_utc"]), p.parse_time(receipt["finished_utc"])
        week = receipt["week_label_utc"]
        if receipt["kind"] != ("weekly" if week else "ad_hoc") or p.timing(week, started, finished) != receipt["timeliness"] or receipt["timeliness"] == "pre_cutoff":
            raise p.CaptureError("gpu_receipt_timing")
        first, last = p.period(week, started)
        previous_end, payloads = started, {}
        if not (0 if receipt["status"] == "missing" else 1) <= len(receipt["requests"]) <= 2:
            raise p.CaptureError("gpu_request_count")
        for number, request in enumerate(receipt["requests"]):
            kind = ("count", "p50")[number]
            if request["metric_kind"] != kind or request["url"] != request_url(kind, first, last) or request["query"] != promql(kind):
                raise p.CaptureError("gpu_request_identity")
            begin, end = p.parse_time(request["started_utc"]), p.parse_time(request["finished_utc"])
            if begin < previous_end or end < begin or end > finished:
                raise p.CaptureError("gpu_request_clock_order")
            if number and (begin - previous_end).total_seconds() < spec["minimum_request_spacing_seconds"]:
                raise p.CaptureError("gpu_request_spacing")
            previous_end = end
            sha = request["body_sha256"]
            if sha is None:
                if request["status"] != "failed" or request["bytes"] is not None:
                    raise p.CaptureError("gpu_missing_body_status")
                continue
            if not re.fullmatch(r"[0-9a-f]{64}", sha):
                raise p.CaptureError("gpu_blob_name")
            body = (store / "blobs" / (sha + ".json")).read_bytes()
            if p.digest(body) != sha or len(body) != request["bytes"] or len(body) > spec["max_response_bytes"]:
                raise p.CaptureError("gpu_body_hash_size")
            if request["http_status"] != 200 or request["response_url"] != request["url"] or request["status"] != "captured":
                raise p.CaptureError("gpu_http_identity")
            blobs.add(sha)
            try:
                payloads[kind] = json.loads(body)
            except ValueError:
                if receipt["status"] != "failed":
                    raise
        if receipt["status"] == "captured":
            if receipt["metadata"] != derive(payloads, first, last, started) or receipt["available_to_analysis_utc"] != receipt["finished_utc"] or receipt["error_code"] is not None:
                raise p.CaptureError("gpu_metadata_replay")
        elif receipt["status"] not in ("failed", "missing") or receipt["metadata"] is not None or receipt["available_to_analysis_utc"] is not None or not receipt["error_code"]:
            raise p.CaptureError("gpu_failed_receipt")
        if receipt["status"] == "missing" and (not week or receipt["requests"] or finished <= p.week_window(week)[1]):
            raise p.CaptureError("gpu_invalid_missing_closure")
    return {"status": "PASS", "receipts": count, "distinct_payload_blobs": len(blobs), "scope": "exact private-cache integrity and observed-support arithmetic; no independent market verification"}


def status(store, as_of=None):
    store = p.safe_store(Path(store))
    verify(store)
    instant = as_of or p.now_utc()
    receipts = [(path, row) for path, row in p.read_receipts(store) if p.parse_time(row["finished_utc"]) <= instant]
    slots = []
    for week in p.planned_weeks():
        cutoff, deadline = p.week_window(week)
        candidates = [(path, row) for path, row in receipts if row["week_label_utc"] == week]
        eligible = [(path, row) for path, row in candidates if row["status"] == "captured" and row["timeliness"] == "on_time" and row["metadata"]["coverage"] == "complete_for_reported_strata"]
        eligible.sort(key=lambda pair: (pair[1]["finished_utc"], pair[0].stem))
        slots.append({"week_label_utc": week, "phase": "pilot" if week in p.planned_weeks()[:4] else "post_pilot",
                      "state": "complete_for_reported_strata" if eligible else "planned" if instant <= cutoff else "open" if instant <= deadline else "missed",
                      "attempts": len(candidates), "selected_receipt_sha256": eligible[0][0].stem if eligible else None,
                      "missing_receipt_recorded": any(row["status"] == "missing" for _, row in candidates)})
    return {"as_of_utc": p.utc_text(instant), "scheduled_weeks": 52,
            "successful_slots_for_reported_strata": sum(row["state"] == "complete_for_reported_strata" for row in slots),
            "ad_hoc_attempts": sum(row["kind"] == "ad_hoc" for _, row in receipts),
            "pilot_complete": all(row["state"] == "complete_for_reported_strata" for row in slots if row["phase"] == "pilot"),
            "forecast_ready": False, "slots": slots,
            "limits": "Operational complete support of reported strata is not proof that absent potential strata have zero count or that the marketplace is fully represented."}


def close_missing(store, week, *, clock=p.now_utc):
    store, current = p.safe_store(Path(store)), clock()
    if current <= p.week_window(week)[1]:
        raise p.CaptureError("capture_window_not_finished")
    slot = next(row for row in status(store, current)["slots"] if row["week_label_utc"] == week)
    if slot["state"] != "missed" or slot["missing_receipt_recorded"]:
        return []
    receipt = receipt_base(week, current)
    receipt.update({"finished_utc": p.utc_text(current), "timeliness": "late", "status": "missing",
                    "error_code": "window_closed_without_complete_reported_support"})
    path = save(store, receipt)
    return [{"receipt_file": str(path), "receipt_sha256": path.stem, **receipt}]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("collect", "verify", "status", "close-missing"))
    parser.add_argument("--store", type=Path, required=True)
    parser.add_argument("--week")
    args = parser.parse_args()
    try:
        if args.command == "collect":
            output = capture(args.store, args.week)
        elif args.command == "verify":
            output = verify(args.store)
        elif args.command == "status":
            output = status(args.store)
        elif args.week:
            output = close_missing(args.store, args.week)
        else:
            raise p.CaptureError("missing_week_argument")
        print(p.encode(output).decode(), end="")
        return int(args.command == "collect" and (output["status"] != "captured" or output["metadata"]["coverage"] != "complete_for_reported_strata"))
    except (p.CaptureError, KeyError, ValueError, OSError) as error:
        print(p.encode({"status": "ERROR", "error_code": str(error) if isinstance(error, p.CaptureError) else type(error).__name__}).decode(), end="")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
