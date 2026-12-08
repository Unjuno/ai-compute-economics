"""Independent CP50 verification using exact Fraction arithmetic, no builder import.

No network. Confirms recorded requests, missing metrics and capture-vintage
comparison; does not certify provider economics or historic real-time data.
"""
import csv
import datetime as dt
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def j(path):
    return json.loads(path.read_bytes())


def read(name):
    with (HERE / name).open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def time(value):
    value = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
    assert value.utcoffset() == dt.timedelta(0)
    return value


def main():
    manifest = j(HERE / "manifest.json")
    for entry in manifest["inputs"]:
        body = (ROOT / entry["path"]).read_bytes()
        assert len(body) == entry["bytes"] and sha256(body).hexdigest() == entry["sha256"]
    for entry in manifest["outputs"]:
        body = (HERE / entry["file"]).read_bytes()
        assert len(body) == entry["bytes"] and sha256(body).hexdigest() == entry["sha256"]
    receipts = j(HERE / "source_receipts.json")["requests"]
    assert len(receipts) == 3
    assert [r["request_id"] for r in receipts] == ["catalog", "timeseries", "timeseries_retry"]
    assert [r["http_status"] for r in receipts] == [200, 403, 200]
    assert [r["status"] for r in receipts] == ["captured", "http_error_captured", "captured"]
    for receipt in receipts:
        url = urlsplit(receipt["url"])
        assert url.scheme == "https" and url.hostname == "community-api.coinmetrics.io"
        assert url.username is None and url.password is None
        query = parse_qs(url.query)
        assert query["assets"] == ["btc"] and "api_key" not in query
        assert query["metrics"][0].split(",") == receipt["metrics"]
        if receipt["request_id"] != "catalog":
            assert query["frequency"] == ["1d"] and query["start_time"] == ["2026-12-01"] and query["end_time"] == ["2026-12-07"]
        body = (HERE / "raw" / receipt["body_file"]).read_bytes()
        assert len(body) == receipt["body_bytes"] <= receipt["maximum_bytes"]
        assert sha256(body).hexdigest() == receipt["body_sha256"]
        assert receipt["response_url"] == receipt["url"]
        assert time(receipt["started_utc"]) <= time(receipt["finished_utc"])
        assert receipt["pagination_present"] is False and receipt["authentication"] == "none"
    assert time(receipts[0]["finished_utc"]) < time(receipts[1]["started_utc"]) < time(receipts[2]["started_utc"])
    assert set(receipts[2]["metrics"]) < set(receipts[1]["metrics"])
    catalog = j(HERE / "raw/catalog.json")
    assert len(catalog["data"]) == 1 and catalog["data"][0]["asset"] == "btc"
    available = {m["metric"] for m in catalog["data"][0]["metrics"] if any(f["frequency"] == "1d" and f["community"] is True for f in m["frequencies"])}
    assert available == {"HashRate", "PriceUSD"}
    denial = j(HERE / "raw/timeseries.json")["error"]
    assert denial["type"] == "forbidden" and "'DiffMean'" in denial["message"]
    assert "RevUSD" not in denial["message"]
    raw = j(HERE / "raw/timeseries_retry.json")["data"]
    panel = read("daily_panel.csv")
    assert len(raw) == len(panel) == 7
    expected_days = [(dt.date(2026, 12, 1) + dt.timedelta(days=i)).isoformat() for i in range(7)]
    assert [row["time"][:10] for row in raw] == expected_days
    assert [row["date_utc"] for row in panel] == expected_days
    numeric_checks = 0
    for source, row in zip(raw, panel):
        assert source["asset"] == "btc"
        observed = time(source["time"])
        assert observed.time().replace(tzinfo=None) == dt.time(0)
        assert observed + dt.timedelta(days=1) <= time(receipts[2]["started_utc"])
        assert row["source_observation_label"] == source["time"]
        assert row["source_available_to_local_analysis_utc"] == receipts[2]["finished_utc"]
        assert row["HashRate_TH_per_s"] == source["HashRate"] and row["PriceUSD_per_BTC"] == source["PriceUSD"]
        assert Fraction(row["HashRate_EH_per_s"]) * 1_000_000 == Fraction(source["HashRate"])
        assert Fraction(source["HashRate"]) > 0 and Fraction(source["PriceUSD"]) > 0
        assert "DiffMean" not in source and "RevUSD" not in source
        assert row["DiffMean_dimensionless"] == row["RevUSD_daily_total"] == row["gross_revenue_USD_per_PH_s_day"] == ""
        assert row["difficulty_status"] == "not_acquired_explicit_DiffMean_403"
        assert row["revenue_status"] == "not_catalog_listed_not_individually_probed"
        assert row["gross_revenue_status"] == "not_estimated_missing_RevUSD"
        numeric_checks += 3
    avail = {r["metric"]: r for r in read("metric_availability.csv")}
    assert set(avail) == {"HashRate", "PriceUSD", "DiffMean", "RevUSD"}
    for metric in available:
        assert avail[metric]["community_daily_catalog_listed"] == "True" and avail[metric]["observed_daily_rows"] == "7"
    assert avail["DiffMean"]["explicitly_named_in_403"] == "True"
    assert avail["RevUSD"]["explicitly_named_in_403"] == "False"
    assert avail["RevUSD"]["status"] == "UNCONFIRMED_NOT_LISTED"
    old_file = ROOT / "data/collection_46/coinmetrics_btc_baseline.json"
    old = {r["time"][:10]: r for r in j(old_file)["data"]}
    new = {r["time"][:10]: r for r in raw}
    old_receipt = next(e["receipt"] for e in j(ROOT / "data/collection_46/source_receipts.json")["receipts"] if e["receipt"]["source"] == "coinmetrics_btc")
    comparisons = read("capture_vintage_comparison.csv")
    assert len(comparisons) == 14
    assert {(r["date_utc"], r["metric"]) for r in comparisons} == {(d, m) for d in expected_days for m in available}
    for row in comparisons:
        previous, current = old[row["date_utc"]][row["metric"]], new[row["date_utc"]][row["metric"]]
        assert row["prior_CP46_value"] == previous and row["new_CP50_value"] == current
        a, b = Fraction(previous), Fraction(current)
        assert Fraction(row["exact_decimal_difference"]) == b - a
        assert abs(Fraction(row["relative_change_percent"]) - 100 * (b - a) / a) <= Fraction(1, 2 * 10**12)
        assert row["numeric_equal"] == str(a == b) and row["raw_numeric_text_equal"] == str(previous == current)
        assert row["prior_captured_utc"] == old_receipt["finished_utc"] and row["new_captured_utc"] == receipts[2]["finished_utc"]
        numeric_checks += 2
    summary = j(HERE / "summary.json")
    assert summary["vintage_compared_values"] == 14
    assert summary["vintage_numerical_changes"] == sum(r["numeric_equal"] == "False" for r in comparisons) == 0
    assert summary["same_raw_payload_bytes_as_CP46"] is True
    assert old_file.read_bytes() == (HERE / "raw/timeseries_retry.json").read_bytes()
    elapsed = time(receipts[2]["finished_utc"]) - time(old_receipt["finished_utc"])
    expected_elapsed = Fraction(elapsed.days * 86400 + elapsed.seconds) + Fraction(elapsed.microseconds, 1_000_000)
    assert Fraction(summary["seconds_between_capture_finishes"]) == expected_elapsed
    for field, stats in summary["descriptive_ranges"].items():
        numbers = sorted(Fraction(row[field]) for row in panel)
        assert stats["n"] == 7
        assert [Fraction(stats[k]) for k in ("minimum", "median", "maximum")] == [numbers[0], numbers[3], numbers[-1]]
    for name in ("difficulty_observations", "miner_revenue_observations", "gross_hashpower_revenue_estimates", "future_scheduled_weeks_observed"):
        assert summary[name] == 0
    assert summary["gates"]["revenue_acquisition"] == "UNCERTAIN_NOT_LISTED_NOT_INDIVIDUALLY_PROBED"
    # README's explicitly hypothetical dimensional example: do not put it in the
    # observed daily panel. 1e9 TH/s = 1e21 hash/s; one day = 86400 seconds.
    estimated_hashes = Fraction(10**9) * 10**12 * 86400
    gross_usd_per_hash = Fraction(50_000_000) / estimated_hashes
    hypothetical_one_ph_day_revenue = gross_usd_per_hash * 10**15 * 86400
    assert hypothetical_one_ph_day_revenue == 50
    print(json.dumps({"status": "PASS", "source_requests": 3, "daily_rows": 7, "vintage_comparisons": 14,
                      "exact_or_rounding_checked_values": numeric_checks, "unacquired_metrics_preserved": ["DiffMean", "RevUSD"],
                      "scope": "Recorded access, timestamps, raw hashes and exact rational arithmetic; no new mining revenue, profit, causal or forecast result."}, indent=2))


if __name__ == "__main__":
    main()
