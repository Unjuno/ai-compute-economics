"""Bounded, append-only prospective source capture. Python 3.11+, stdlib only.

No scheduler or forecast is activated by this module. Runtime receipt times are
actual UTC clock reads, never source labels. Raw caches must be outside the repo.
"""
from __future__ import annotations

import argparse
import datetime as dt
from decimal import Decimal, InvalidOperation
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import tempfile
import time
from typing import Callable
import urllib.error
import urllib.parse
import urllib.request
import uuid

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "data/collection_46/sources.json"
UTC = dt.timezone.utc
FIRST_WEEK = dt.date(2026, 12, 13)
LAST_WEEK = dt.date(2027, 12, 5)
SCHEMA_VERSION = 1
USER_AGENT = "AI-Compute-Economics/CP46 public-research (+https://github.com/Unjuno/ai-compute-economics)"
COLLECTOR_BYTES = Path(__file__).read_bytes()


class CaptureError(ValueError):
    """An intentionally short, non-sensitive diagnostic code."""


def now_utc() -> dt.datetime:
    return dt.datetime.now(UTC)


def utc_text(value: dt.datetime) -> str:
    if value.tzinfo is None:
        raise CaptureError("naive_timestamp")
    return value.astimezone(UTC).isoformat(timespec="microseconds").replace("+00:00", "Z")


def parse_time(value: str) -> dt.datetime:
    parsed = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None or parsed.utcoffset() != dt.timedelta(0):
        raise CaptureError("timestamp_not_utc")
    return parsed


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def encode(value: object) -> bytes:
    return (json.dumps(value, sort_keys=True, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode("utf-8")


def load_sources() -> dict:
    return json.loads(CONFIG.read_bytes())["sources"]


def planned_weeks() -> list[str]:
    return [(FIRST_WEEK + dt.timedelta(weeks=i)).isoformat() for i in range(52)]


def week_window(week: str) -> tuple[dt.datetime, dt.datetime]:
    if week not in planned_weeks():
        raise CaptureError("week_outside_plan")
    # Cutoff is Sunday 23:59:59 UTC; retain the plan's exact one-second convention.
    cutoff = dt.datetime.combine(dt.date.fromisoformat(week), dt.time(23, 59, 59), UTC)
    return cutoff, cutoff + dt.timedelta(hours=48)


def timing(week: str | None, started: dt.datetime, finished: dt.datetime) -> str:
    if finished < started:
        raise CaptureError("clock_moved_backwards")
    if week is None:
        return "ad_hoc"
    cutoff, deadline = week_window(week)
    # Both the actual request start and final validated receipt must be in-window.
    if started <= cutoff:
        return "pre_cutoff"
    return "on_time" if finished <= deadline else "late"


def safe_store(store: Path) -> Path:
    store = store.expanduser().resolve()
    if store == ROOT or ROOT in store.parents:
        raise CaptureError("raw_store_must_be_outside_repository")
    for directory in ("blobs", "receipts", "software", "configs"):
        if (store / directory).is_symlink():
            raise CaptureError("store_subdirectory_symlink")
    return store


def immutable_write(path: Path, data: bytes) -> None:
    """Publish a complete file without overwriting any existing name."""
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        if path.read_bytes() != data:
            raise CaptureError("immutable_file_conflict")
        return
    descriptor, temporary = tempfile.mkstemp(prefix=".capture-", dir=path.parent)
    try:
        with os.fdopen(descriptor, "wb") as output:
            output.write(data)
            output.flush()
            os.fsync(output.fileno())
        try:
            os.link(temporary, path)
        except FileExistsError:
            if path.read_bytes() != data:
                raise CaptureError("immutable_file_conflict")
    finally:
        os.unlink(temporary)


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise CaptureError("redirect_rejected")


def validate_url(url: str, spec: dict) -> None:
    parts = urllib.parse.urlsplit(url)
    if (parts.scheme != "https" or parts.hostname not in spec["allowed_hosts"]
            or parts.username or parts.password or parts.port not in (None, 443)
            or parts.fragment):
        raise CaptureError("url_not_allowlisted")


def bounded_get(url: str, spec: dict) -> tuple[bytes, dict]:
    validate_url(url, spec)
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json", "Accept-Encoding": "identity"})
    opener = urllib.request.build_opener(NoRedirect)
    deadline = time.monotonic() + 45
    maximum = spec["max_response_bytes"]
    with opener.open(request, timeout=15) as response:
        if response.status != 200:
            raise CaptureError("http_not_200")
        length = response.headers.get("Content-Length")
        if length is not None and int(length) > maximum:
            raise CaptureError("response_too_large")
        if response.headers.get("Content-Encoding", "identity") not in ("identity", ""):
            raise CaptureError("encoded_response_rejected")
        chunks, count = [], 0
        while True:
            if time.monotonic() > deadline:
                raise CaptureError("response_deadline_exceeded")
            # read1 performs at most one buffered/raw read: a slow drip cannot
            # keep a single read(size) pending indefinitely while dodging a
            # socket inactivity timeout. A final read can use its 15s timeout.
            chunk = response.read1(min(65536, maximum + 1 - count))
            if time.monotonic() > deadline:
                raise CaptureError("response_deadline_exceeded")
            if not chunk:
                break
            chunks.append(chunk)
            count += len(chunk)
            if count > maximum:
                raise CaptureError("response_too_large")
        body = b"".join(chunks)
        return body, {"http_status": response.status,
                      "response_url": response.geturl(),
                      "content_type": response.headers.get("Content-Type"),
                      "http_date": response.headers.get("Date"),
                      "etag": response.headers.get("ETag"),
                      "last_modified": response.headers.get("Last-Modified")}


def period(week: str | None, started: dt.datetime) -> tuple[dt.date, dt.date]:
    end = dt.date.fromisoformat(week) if week else started.date() - dt.timedelta(days=1)
    return end - dt.timedelta(days=6), end


def initial_url(source: str, spec: dict, week: str | None, started: dt.datetime) -> str:
    if spec["adapter"] != "coinmetrics":
        return spec["entry_url"]
    first, last = period(week, started)
    query = urllib.parse.urlencode({"assets": "btc", "metrics": "HashRate,PriceUSD", "frequency": "1d",
                                   "start_time": str(first), "end_time": str(last), "page_size": 100})
    return spec["entry_url"] + "?" + query


def followup_url(adapter: str, payload: object) -> str | None:
    if adapter == "aws":
        if not isinstance(payload, dict) or payload.get("offerCode") != "AmazonBedrock":
            raise CaptureError("aws_index_identity")
        version = payload.get("currentVersion", "")
        if not isinstance(version, str) or not re.fullmatch(r"\d{14}", version):
            raise CaptureError("aws_version_identity")
        versions = payload.get("versions")
        if not isinstance(versions, dict) or not isinstance(versions.get(version), dict):
            raise CaptureError("aws_version_map_schema")
        entry = versions[version]
        expected = f"/offers/v1.0/aws/AmazonBedrock/{version}/index.json"
        if entry.get("offerVersionUrl") != expected:
            raise CaptureError("aws_version_url_identity")
        return "https://pricing.us-east-1.amazonaws.com" + expected.replace("/index.json", "/us-east-1/index.json")
    if adapter == "litellm":
        if not isinstance(payload, list) or len(payload) != 1 or not isinstance(payload[0], dict):
            raise CaptureError("catalog_commit_count")
        sha = payload[0].get("sha", "")
        if not re.fullmatch(r"[0-9a-f]{40}", sha):
            raise CaptureError("catalog_commit_identity")
        return f"https://raw.githubusercontent.com/BerriAI/litellm/{sha}/model_prices_and_context_window.json"
    return None


def describe_payload(adapter: str, payloads: list, week: str | None, started: dt.datetime) -> dict:
    """Schema and coverage validation, not verification of economic truth."""
    if adapter == "aws":
        if len(payloads) != 2 or not all(isinstance(x, dict) for x in payloads):
            raise CaptureError("aws_payload_shape")
        index, body = payloads
        followup_url(adapter, index)
        version = index["currentVersion"]
        if body.get("offerCode") != "AmazonBedrock" or body.get("version") != version:
            raise CaptureError("aws_payload_version_mismatch")
        parse_time(body["publicationDate"])
        products = body.get("products")
        all_terms = body.get("terms")
        if not isinstance(all_terms, dict):
            raise CaptureError("aws_terms_shape")
        terms = all_terms.get("OnDemand")
        if not isinstance(products, dict) or not products or not isinstance(terms, dict) or not terms:
            raise CaptureError("aws_empty_or_invalid_catalog")
        rates, units, effective = 0, set(), set()
        for sku, offers in terms.items():
            if not isinstance(offers, dict) or not isinstance(products.get(sku), dict):
                raise CaptureError("aws_product_offer_shape")
            if sku not in products or products[sku].get("sku") != sku:
                raise CaptureError("aws_sku_identity")
            attributes = products[sku].get("attributes", {})
            if not isinstance(attributes, dict):
                raise CaptureError("aws_attributes_shape")
            region = attributes.get("regionCode")
            if region is not None and region != "us-east-1":
                raise CaptureError("aws_region_identity")
            for offer in offers.values():
                if not isinstance(offer, dict) or not isinstance(offer.get("priceDimensions"), dict):
                    raise CaptureError("aws_dimension_map_shape")
                parse_time(offer["effectiveDate"])
                effective.add(offer["effectiveDate"])
                for dimension in offer.get("priceDimensions", {}).values():
                    if not isinstance(dimension, dict) or not isinstance(dimension.get("pricePerUnit"), dict):
                        raise CaptureError("aws_dimension_shape")
                    if "USD" not in dimension.get("pricePerUnit", {}):
                        raise CaptureError("aws_currency_identity")
                    price = Decimal(dimension["pricePerUnit"]["USD"])
                    if not price.is_finite() or price < 0 or not dimension.get("unit"):
                        raise CaptureError("aws_rate_domain")
                    units.add(dimension["unit"])
                    rates += 1
        if not rates:
            raise CaptureError("aws_no_rates")
        entry = index["versions"][version]
        return {"source_version": version, "source_publication_utc": body["publicationDate"],
                "source_effective_labels": sorted(effective),
                "source_version_window": {"begin": entry.get("versionEffectiveBeginDate"), "end_exclusive": entry.get("versionEffectiveEndDate")},
                "region": "us-east-1", "rate_rows": rates, "product_rows": len(products), "units": sorted(units),
                "coverage": "complete", "coverage_scope": "published single-region version only; not whole market or fixed-model revisions"}
    if adapter == "litellm":
        if len(payloads) != 2:
            raise CaptureError("catalog_payload_count")
        commit, body = payloads
        followup_url(adapter, commit)
        if not isinstance(body, dict):
            raise CaptureError("catalog_not_object")
        models = [x for x in body.values() if isinstance(x, dict) and
                  ("input_cost_per_token" in x or "output_cost_per_token" in x)]
        if not models:
            raise CaptureError("catalog_no_price_keys")
        commit_data = commit[0].get("commit")
        if not isinstance(commit_data, dict) or not isinstance(commit_data.get("committer"), dict):
            raise CaptureError("catalog_commit_time_shape")
        stamp = commit_data["committer"]["date"]
        parse_time(stamp)
        return {"source_version": commit[0]["sha"], "source_publication_utc": None,
                "source_committer_utc": stamp, "source_effective_labels": [],
                "catalog_keys": len(body), "token_price_key_rows": len(models), "coverage": "complete",
                "coverage_scope": "whole captured JSON file; economic comparability and validity require separate normalization/audit"}
    if adapter != "coinmetrics":
        raise CaptureError("unknown_adapter")
    if len(payloads) != 1:
        raise CaptureError("btc_payload_count")
    body = payloads[0]
    if not isinstance(body, dict) or not isinstance(body.get("data"), list):
        raise CaptureError("btc_response_schema")
    if body.get("next_page_token") or body.get("next_page_url"):
        raise CaptureError("btc_unexpected_pagination")
    first, last = period(week, started)
    expected = [(first + dt.timedelta(days=i)).isoformat() for i in range(7)]
    rows, missing, labels = {}, [], []
    for row in body["data"]:
        if not isinstance(row, dict):
            raise CaptureError("btc_row_shape")
        if row.get("asset") != "btc":
            raise CaptureError("btc_asset_identity")
        stamp = parse_time(row["time"])
        day = stamp.date().isoformat()
        if stamp.time().replace(tzinfo=None) != dt.time(0) or day not in expected or day in rows:
            raise CaptureError("btc_day_identity")
        if stamp + dt.timedelta(days=1) > started:
            raise CaptureError("btc_unclosed_day")
        rows[day] = row
        labels.append(row["time"])
        for metric in ("HashRate", "PriceUSD"):
            value = row.get(metric)
            try:
                number = Decimal(str(value))
                if not number.is_finite() or number <= 0:
                    raise InvalidOperation
            except (InvalidOperation, ValueError):
                missing.append({"date": day, "metric": metric})
    absent = sorted(set(expected) - rows.keys())
    return {"source_version": None, "source_publication_utc": None, "source_effective_labels": [],
            "observation_begin_utc": first.isoformat() + "T00:00:00Z",
            "observation_end_utc_exclusive": (last + dt.timedelta(days=1)).isoformat() + "T00:00:00Z",
            "source_observation_labels": sorted(labels), "daily_rows": len(rows),
            "missing_dates": absent, "missing_metrics": missing,
            "coverage": "partial" if absent or missing else "complete",
            "coverage_scope": "seven closed UTC days of two community metrics; revised estimates, no difficulty or electricity inference"}


def receipt_base(source: str, week: str | None, started: dt.datetime) -> dict:
    spec = load_sources()[source]
    return {"schema_version": SCHEMA_VERSION, "attempt_id": uuid.uuid4().hex,
            "source": source, "kind": "weekly" if week else "ad_hoc", "week_label_utc": week,
            "started_utc": utc_text(started), "finished_utc": None, "available_to_analysis_utc": None,
            "timeliness": None, "status": None, "error_code": None,
            "collector_sha256": digest(COLLECTOR_BYTES), "source_config_sha256": digest(CONFIG.read_bytes()),
            "runtime": {"python": platform.python_version(), "implementation": platform.python_implementation(),
                        "platform": platform.platform(), "clock_timezone": "UTC", "dependencies": "Python standard library only"},
            "license": spec["license"], "raw_redistribution": spec["raw_redistribution"],
            "requests": [], "metadata": None,
            "limits": "Capture finish is earliest validated local availability; source effective/publication/observation labels are not interchangeable. SHA-256 is integrity checking, not trusted timestamp attestation."}


def save_receipt(store: Path, receipt: dict) -> Path:
    # Preserve exact runtime/config bytes. Later collector edits never rewrite an
    # earlier receipt or make its recorded code hash refer to new code.
    code_path = store / "software" / (receipt["collector_sha256"] + ".py")
    if receipt["collector_sha256"] == digest(COLLECTOR_BYTES):
        immutable_write(code_path, COLLECTOR_BYTES)
    config = CONFIG.read_bytes()
    if receipt["source_config_sha256"] == digest(config):
        immutable_write(store / "configs" / (digest(config) + ".json"), config)
    payload = encode(receipt)
    path = store / "receipts" / (digest(payload) + ".json")
    immutable_write(path, payload)
    return path


def capture(store: Path, source: str, week: str | None = None, *,
            fetch: Callable = bounded_get, clock: Callable = now_utc) -> dict:
    store = safe_store(store)
    spec = load_sources()[source]
    started = clock()
    if week and started <= week_window(week)[0]:
        raise CaptureError("scheduled_week_not_closed")
    receipt = receipt_base(source, week, started)
    payloads = []
    url = initial_url(source, spec, week, started)
    try:
        for number in range(spec["max_requests_per_attempt"]):
            validate_url(url, spec)
            request = {"url": url, "started_utc": utc_text(clock()), "finished_utc": None,
                       "status": "failed", "body_sha256": None, "bytes": None, "http_status": None}
            receipt["requests"].append(request)
            body, headers = fetch(url, spec)
            if not isinstance(body, bytes) or len(body) > spec["max_response_bytes"]:
                raise CaptureError("response_too_large")
            if headers.get("http_status") != 200:
                raise CaptureError("http_not_200")
            validate_url(headers.get("response_url", url), spec)
            if headers.get("response_url", url) != url:
                raise CaptureError("response_url_changed")
            request.update({k: headers.get(k) for k in ("http_status", "response_url", "content_type", "http_date", "etag", "last_modified")})
            request.update({"status": "captured", "body_sha256": digest(body), "bytes": len(body), "finished_utc": utc_text(clock())})
            immutable_write(store / "blobs" / (digest(body) + ".json"), body)
            payloads.append(json.loads(body))
            next_url = followup_url(spec["adapter"], payloads[0]) if number == 0 else None
            if next_url is None:
                break
            url = next_url
        receipt["metadata"] = describe_payload(spec["adapter"], payloads, week, started)
        receipt["status"] = "captured"
    except (CaptureError, KeyError, TypeError, ValueError, AttributeError, InvalidOperation,
            urllib.error.URLError, TimeoutError, OSError) as error:
        receipt["status"] = "failed"
        receipt["error_code"] = str(error) if isinstance(error, CaptureError) else type(error).__name__
        if receipt["requests"]:
            request = receipt["requests"][-1]
            request["finished_utc"] = request["finished_utc"] or utc_text(clock())
            if isinstance(error, urllib.error.HTTPError):
                request["http_status"] = error.code
    finished = clock()
    receipt["finished_utc"] = utc_text(finished)
    receipt["timeliness"] = timing(week, started, finished)
    if receipt["status"] == "captured":
        receipt["available_to_analysis_utc"] = utc_text(finished)
    path = save_receipt(store, receipt)
    return {"receipt_file": str(path), "receipt_sha256": path.stem, **receipt}


def read_receipts(store: Path) -> list[tuple[Path, dict]]:
    return [(p, json.loads(p.read_bytes())) for p in sorted((store / "receipts").glob("*.json"))]


def verify(store: Path) -> dict:
    store = safe_store(store)
    sources = load_sources()
    receipts, attempts, blobs = read_receipts(store), set(), set()
    for path, receipt in receipts:
        if not re.fullmatch(r"[0-9a-f]{64}", path.stem) or digest(path.read_bytes()) != path.stem:
            raise CaptureError("receipt_hash_mismatch")
        if receipt["schema_version"] != SCHEMA_VERSION or receipt["source"] not in sources:
            raise CaptureError("receipt_schema")
        for field, folder, suffix in (("collector_sha256", "software", ".py"), ("source_config_sha256", "configs", ".json")):
            sha = receipt.get(field)
            if not isinstance(sha, str) or not re.fullmatch(r"[0-9a-f]{64}", sha):
                raise CaptureError("runtime_hash_format")
            archived = store / folder / (sha + suffix)
            if digest(archived.read_bytes()) != sha:
                raise CaptureError("runtime_archive_hash_mismatch")
        if receipt["source_config_sha256"] != digest(CONFIG.read_bytes()):
            raise CaptureError("configuration_revision_requires_pinned_verifier")
        runtime = receipt.get("runtime")
        if not isinstance(runtime, dict) or runtime.get("clock_timezone") != "UTC" or not runtime.get("python"):
            raise CaptureError("runtime_metadata")
        if receipt["attempt_id"] in attempts:
            raise CaptureError("duplicate_attempt_id")
        if not isinstance(receipt["attempt_id"], str) or not re.fullmatch(r"[0-9a-f]{32}", receipt["attempt_id"]):
            raise CaptureError("attempt_id_format")
        attempts.add(receipt["attempt_id"])
        source, week = receipt["source"], receipt["week_label_utc"]
        spec = sources[source]
        if receipt["license"] != spec["license"] or receipt["raw_redistribution"] != spec["raw_redistribution"]:
            raise CaptureError("source_rights_metadata_mismatch")
        started, finished = parse_time(receipt["started_utc"]), parse_time(receipt["finished_utc"])
        if receipt["kind"] != ("weekly" if week else "ad_hoc") or timing(week, started, finished) != receipt["timeliness"]:
            raise CaptureError("receipt_timing_mismatch")
        if receipt["timeliness"] == "pre_cutoff":
            raise CaptureError("scheduled_week_not_closed")
        if receipt["status"] not in ("captured", "failed", "missing"):
            raise CaptureError("receipt_status")
        if len(receipt["requests"]) > spec["max_requests_per_attempt"]:
            raise CaptureError("request_bound_exceeded")
        payloads = []
        expected_url = initial_url(source, spec, week, started)
        previous_finished = started
        for number, request in enumerate(receipt["requests"]):
            validate_url(request["url"], spec)
            if request["url"] != expected_url:
                raise CaptureError("request_url_identity")
            request_start, request_end = parse_time(request["started_utc"]), parse_time(request["finished_utc"])
            if request_start < previous_finished or request_end < request_start or request_end > finished:
                raise CaptureError("request_clock_order")
            previous_finished = request_end
            sha = request["body_sha256"]
            if sha is None:
                if request["status"] != "failed" or request["bytes"] is not None:
                    raise CaptureError("missing_body_status")
                continue
            if not re.fullmatch(r"[0-9a-f]{64}", sha):
                raise CaptureError("blob_name")
            blob = store / "blobs" / (sha + ".json")
            body = blob.read_bytes()
            if digest(body) != sha or len(body) != request["bytes"] or len(body) > spec["max_response_bytes"]:
                raise CaptureError("blob_hash_size_mismatch")
            if request["status"] != "captured" or request["http_status"] != 200 or request["response_url"] != request["url"]:
                raise CaptureError("body_http_identity")
            blobs.add(sha)
            try:
                payloads.append(json.loads(body))
                if number == 0:
                    expected_url = followup_url(spec["adapter"], payloads[0])
            except (KeyError, TypeError, ValueError):
                if receipt["status"] != "failed":
                    raise
        if receipt["status"] == "captured":
            expected = describe_payload(spec["adapter"], payloads, week, started)
            if receipt["metadata"] != expected or receipt["available_to_analysis_utc"] != receipt["finished_utc"] or receipt["error_code"] is not None:
                raise CaptureError("receipt_payload_metadata_mismatch")
        elif receipt["metadata"] is not None or receipt["available_to_analysis_utc"] is not None or not receipt["error_code"]:
            raise CaptureError("failed_receipt_availability")
        if receipt["status"] == "missing" and (not week or receipt["requests"] or finished <= week_window(week)[1]):
            raise CaptureError("invalid_missing_closure")
    return {"status": "PASS", "receipts": len(receipts), "distinct_payload_blobs": len(blobs),
            "limits": "Offline integrity/schema/timing verification, not independent timestamp attestation or source economic validation"}


def status(store: Path, as_of: dt.datetime | None = None) -> dict:
    store = safe_store(store)
    verify(store)
    instant = as_of or now_utc()
    receipts = [(p, r) for p, r in read_receipts(store) if parse_time(r["finished_utc"]) <= instant]
    slots = []
    for source in load_sources():
        for week in planned_weeks():
            cutoff, deadline = week_window(week)
            candidates = [(p, r) for p, r in receipts if r["source"] == source and r["week_label_utc"] == week]
            eligible = [(p, r) for p, r in candidates if r["status"] == "captured" and r["timeliness"] == "on_time" and r["metadata"]["coverage"] == "complete"]
            eligible.sort(key=lambda pair: (pair[1]["finished_utc"], pair[0].stem))
            state = "complete" if eligible else "planned" if instant <= cutoff else "open" if instant <= deadline else "missed"
            slots.append({"source": source, "week_label_utc": week, "phase": "pilot" if week in planned_weeks()[:4] else "post_pilot",
                          "state": state, "attempts": len(candidates), "selected_receipt_sha256": eligible[0][0].stem if eligible else None,
                          "missing_receipt_recorded": any(r["status"] == "missing" for _, r in candidates)})
    return {"as_of_utc": utc_text(instant), "scheduled_weeks_per_source": 52,
            "successful_slots": sum(row["state"] == "complete" for row in slots),
            "pilot_complete": all(row["state"] == "complete" for row in slots if row["phase"] == "pilot"),
            "ad_hoc_attempts": sum(r["kind"] == "ad_hoc" for _, r in receipts),
            "forecast_ready": False, "forecast_ready_reason": "No prediction design/origins/model or GPU adapters activated; pilot and quality gates separate",
            "slots": slots}


def close_missing(store: Path, week: str, *, clock: Callable = now_utc) -> list[dict]:
    store = safe_store(store)
    current = clock()
    if current <= week_window(week)[1]:
        raise CaptureError("capture_window_not_finished")
    result = []
    for slot in status(store, current)["slots"]:
        if slot["week_label_utc"] != week or slot["state"] != "missed" or slot["missing_receipt_recorded"]:
            continue
        receipt = receipt_base(slot["source"], week, current)
        receipt.update({"finished_utc": utc_text(current), "timeliness": "late", "status": "missing",
                        "error_code": "window_closed_without_complete_capture"})
        path = save_receipt(store, receipt)
        result.append({"receipt_file": str(path), **receipt})
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("plan")
    for name in ("collect", "verify", "status", "close-missing"):
        sub = commands.add_parser(name)
        sub.add_argument("--store", type=Path, required=True)
        if name == "collect":
            sub.add_argument("--source", choices=["all", *load_sources()], default="all")
            sub.add_argument("--week", help="Planned Sunday UTC label; omit for ad-hoc baseline")
        elif name == "close-missing":
            sub.add_argument("--week", required=True)
    args = parser.parse_args()
    try:
        if args.command == "plan":
            output = {"weeks": planned_weeks(), "pilot_weeks": planned_weeks()[:4],
                      "sources": load_sources(), "scheduled_execution": "not_activated"}
        elif args.command == "collect":
            names = list(load_sources()) if args.source == "all" else [args.source]
            output = [capture(args.store, name, args.week) for name in names]
        elif args.command == "verify":
            output = verify(args.store)
        elif args.command == "status":
            output = status(args.store)
        else:
            output = close_missing(args.store, args.week)
        print(encode(output).decode(), end="")
        return int(args.command == "collect" and any(x["status"] != "captured" or x["metadata"]["coverage"] != "complete" for x in output))
    except (CaptureError, KeyError, ValueError, OSError) as error:
        print(encode({"status": "ERROR", "error_code": str(error) if isinstance(error, CaptureError) else type(error).__name__}).decode(), end="")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
