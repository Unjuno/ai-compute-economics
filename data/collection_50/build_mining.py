"""CP50 offline bounded mining-metric access audit and capture-vintage comparison.

No network, forecasts or causal estimates. Missing metrics stay blank.
Decimal arithmetic; API response numeric text is retained verbatim.
"""
import argparse
from collections import Counter
import csv
import datetime as dt
from decimal import Decimal, getcontext
from hashlib import sha256
import io
import json
from pathlib import Path

getcontext().prec = 60
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
METRICS = ("HashRate", "PriceUSD", "DiffMean", "RevUSD")


def j(path):
    return json.loads(path.read_bytes())


def encoded(value):
    return (json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False) + "\n").encode()


def csvbytes(rows):
    out = io.StringIO(newline="")
    writer = csv.DictWriter(out, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return out.getvalue().encode()


def exact(value):
    return format(value, "f")


def stamp(value):
    result = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
    if result.utcoffset() != dt.timedelta(0):
        raise ValueError("UTC clock required")
    return result


def build():
    receipts = j(HERE / "source_receipts.json")["requests"]
    by_request = {r["request_id"]: r for r in receipts}
    if len(receipts) != 3 or set(by_request) != {"catalog", "timeseries", "timeseries_retry"}:
        raise ValueError("Bounded request identities changed")
    raw = {}
    for receipt in receipts:
        content = (HERE / "raw" / receipt["body_file"]).read_bytes()
        if len(content) != receipt["body_bytes"] or sha256(content).hexdigest() != receipt["body_sha256"]:
            raise ValueError("Raw body changed")
        if stamp(receipt["started_utc"]) > stamp(receipt["finished_utc"]):
            raise ValueError("Invalid local capture order")
        raw[receipt["request_id"]] = json.loads(content)
    if [by_request[k]["http_status"] for k in ("catalog", "timeseries", "timeseries_retry")] != [200, 403, 200]:
        raise ValueError("Recorded capture disposition changed")
    catalog = raw["catalog"]
    if catalog.get("next_page_token") or catalog.get("next_page_url"):
        raise ValueError("Unexpected catalog pagination")
    catalog_metrics = {}
    for asset in catalog["data"]:
        if asset["asset"] != "btc":
            raise ValueError("Unexpected asset")
        for metric in asset["metrics"]:
            for frequency in metric["frequencies"]:
                if frequency["frequency"] == "1d" and frequency.get("community") is True:
                    catalog_metrics[metric["metric"]] = frequency
    denied = raw["timeseries"]["error"]
    if denied["type"] != "forbidden" or "'DiffMean'" not in denied["message"]:
        raise ValueError("Explicit denied metric differs from frozen audit")
    daily_source = raw["timeseries_retry"]
    if daily_source.get("next_page_token") or daily_source.get("next_page_url"):
        raise ValueError("Unexpected daily pagination")
    rows = daily_source["data"]
    expected = [str(dt.date(2026, 12, 1) + dt.timedelta(days=i)) for i in range(7)]
    labels = [stamp(r["time"]).date().isoformat() for r in rows]
    if labels != expected or any(r["asset"] != "btc" for r in rows):
        raise ValueError("Unexpected or incomplete fixed seven-day window")
    capture = by_request["timeseries_retry"]["finished_utc"]
    before = stamp(by_request["timeseries_retry"]["started_utc"])
    panel = []
    for row in rows:
        observed = stamp(row["time"])
        if observed.time().replace(tzinfo=None) != dt.time(0) or observed + dt.timedelta(days=1) > before:
            raise ValueError("Unclosed or invalid daily label")
        for metric in ("HashRate", "PriceUSD"):
            number = Decimal(row[metric])
            if not number.is_finite() or number <= 0:
                raise ValueError("Non-positive observed core metric")
        if "DiffMean" in row or "RevUSD" in row:
            raise ValueError("Do not silently alter the documented missing-metric disposition")
        panel.append({
            "date_utc": observed.date().isoformat(), "HashRate_TH_per_s": row["HashRate"],
            "HashRate_EH_per_s": exact(Decimal(row["HashRate"]) / Decimal(1_000_000)),
            "PriceUSD_per_BTC": row["PriceUSD"], "DiffMean_dimensionless": "",
            "RevUSD_daily_total": "", "gross_revenue_USD_per_PH_s_day": "",
            "difficulty_status": "not_acquired_explicit_DiffMean_403",
            "revenue_status": "not_catalog_listed_not_individually_probed",
            "gross_revenue_status": "not_estimated_missing_RevUSD",
            "source_observation_label": row["time"], "source_available_to_local_analysis_utc": capture,
        })

    availability = []
    for metric in METRICS:
        observed_rows = sum(metric in r and r[metric] is not None for r in rows)
        listed = metric in catalog_metrics
        status = "ACQUIRED" if observed_rows else "DENIED_IN_COMBINED_REQUEST" if metric == "DiffMean" else "UNCONFIRMED_NOT_LISTED"
        reason = (
            "Listed as Community 1d and observed in all seven reduced-request rows" if observed_rows else
            "Not in returned catalog; first combined request explicitly names DiffMean in HTTP 403" if metric == "DiffMean" else
            "Not in returned catalog; combined request stopped on DiffMean; RevUSD alone not tested within request budget"
        )
        availability.append({"metric": metric, "community_daily_catalog_listed": str(listed),
                             "catalog_min_time": catalog_metrics.get(metric, {}).get("min_time", ""),
                             "catalog_max_time": catalog_metrics.get(metric, {}).get("max_time", ""),
                             "observed_daily_rows": observed_rows, "explicitly_named_in_403": str(metric == "DiffMean"),
                             "status": status, "reason": reason})

    prior_path = ROOT / "data/collection_46/coinmetrics_btc_baseline.json"
    prior_rows = {r["time"]: r for r in j(prior_path)["data"]}
    prior_entries = j(ROOT / "data/collection_46/source_receipts.json")["receipts"]
    prior_receipt = next(e["receipt"] for e in prior_entries if e["receipt"]["source"] == "coinmetrics_btc")
    earlier = prior_receipt["finished_utc"]
    if not stamp(earlier) < stamp(capture):
        raise ValueError("CP50 is not later than the comparison capture")
    comparisons = []
    for row in rows:
        old = prior_rows[row["time"]]
        for metric in ("HashRate", "PriceUSD"):
            old_number, new_number = Decimal(old[metric]), Decimal(row[metric])
            change = new_number - old_number
            comparisons.append({"date_utc": row["time"][:10], "metric": metric,
                                "prior_CP46_value": old[metric], "new_CP50_value": row[metric],
                                "exact_decimal_difference": exact(change),
                                "relative_change_percent": exact((100 * change / old_number).quantize(Decimal("0.000000000001"))),
                                "numeric_equal": str(old_number == new_number), "raw_numeric_text_equal": str(old[metric] == row[metric]),
                                "prior_captured_utc": earlier, "new_captured_utc": capture,
                                "interpretation": "same_provider_capture_comparison_not_independent_validation"})
    interval = stamp(capture) - stamp(earlier)
    elapsed = Decimal(interval.days * 86400 + interval.seconds) + Decimal(interval.microseconds) / Decimal(1_000_000)
    statistics = {}
    for column in ("HashRate_EH_per_s", "PriceUSD_per_BTC"):
        values = sorted(Decimal(r[column]) for r in panel)
        statistics[column] = {"n": len(values), "minimum": exact(values[0]), "median": exact(values[3]), "maximum": exact(values[-1])}
    summary = {
        "checkpoint": 50, "scope": "bounded BTC mining-metric access audit and capture-vintage comparison",
        "day_start": expected[0], "day_end": expected[-1], "daily_rows": len(panel),
        "request_count": len(receipts), "http_status_counts": dict(Counter(str(r["http_status"]) for r in receipts)),
        "available_requested_community_daily_metrics": sorted(catalog_metrics),
        "observed_fields": 14, "difficulty_observations": 0, "miner_revenue_observations": 0,
        "gross_hashpower_revenue_estimates": 0, "vintage_compared_values": len(comparisons),
        "vintage_numerical_changes": sum(r["numeric_equal"] == "False" for r in comparisons),
        "vintage_numeric_text_changes": sum(r["raw_numeric_text_equal"] == "False" for r in comparisons),
        "same_raw_payload_bytes_as_CP46": prior_path.read_bytes() == (HERE / "raw/timeseries_retry.json").read_bytes(),
        "seconds_between_capture_finishes": exact(elapsed), "prior_capture_utc": earlier, "new_capture_utc": capture,
        "descriptive_ranges": statistics,
        "gates": {"bounded_audit_and_delivery": "PASS", "difficulty_acquisition": "FAIL_ANONYMOUS_COMMUNITY_ACCESS",
                  "revenue_acquisition": "UNCERTAIN_NOT_LISTED_NOT_INDIVIDUALLY_PROBED", "gross_revenue_per_hashpower": "NOT_ESTIMATED_MISSING_REVENUE",
                  "net_profit": "NOT_MEASURED", "electricity_or_AI_capacity": "NOT_INFERRED", "forecast_or_causal_effect": "NOT_ESTIMATED"},
        "future_scheduled_weeks_observed": 0,
        "limits": "DiffMean is explicitly denied in one combined request; RevUSD not individually denied. Missing values are not zero. Two nearby captures from the same provider do not establish stable final values or validate economic truth. No merge into prior frozen panels.",
    }
    output = {"daily_panel.csv": csvbytes(panel), "metric_availability.csv": csvbytes(availability),
              "capture_vintage_comparison.csv": csvbytes(comparisons), "summary.json": encoded(summary)}
    paths = ["data/collection_50/design.json", "data/collection_50/source_evidence.json", "data/collection_50/source_receipts.json",
             "data/collection_50/raw/catalog.json", "data/collection_50/raw/timeseries.json", "data/collection_50/raw/timeseries_retry.json",
             "data/collection_46/coinmetrics_btc_baseline.json", "data/collection_46/source_receipts.json"]
    manifest = {"checkpoint": 50, "arithmetic": "Python Decimal precision 60; comparison percent rounded to 12 decimals only; original numeric strings unchanged",
                "inputs": [{"path": name, "bytes": len((ROOT / name).read_bytes()), "sha256": sha256((ROOT / name).read_bytes()).hexdigest()} for name in paths],
                "outputs": [{"file": name, "bytes": len(body), "sha256": sha256(body).hexdigest()} for name, body in output.items()],
                "external_reacquisition_during_rebuild": False}
    output["manifest.json"] = encoded(manifest)
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    output = build()
    for name, body in output.items():
        path = HERE / name
        if args.check:
            if path.read_bytes() != body:
                raise SystemExit("MISMATCH " + name)
        else:
            path.write_bytes(body)
    print(json.dumps({"status": "PASS", "mode": "check" if args.check else "build", "outputs": len(output), "missing_mining_metrics_not_estimated": ["DiffMean", "RevUSD"]}))
