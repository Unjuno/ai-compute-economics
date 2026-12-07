"""Independent offline verification of CP36, without importing its builder.

Weekly BTC means use Decimal arithmetic; OLS uses a QR solution; the HAC
covariance uses a full pairwise calendar kernel and the OLS influence matrix.
Neither rounded output tables nor the builder's helpers feed the calculations.
"""
from __future__ import annotations

import collections
import csv
import datetime as dt
import decimal
import gzip
import hashlib
import io
import json
import math
import statistics
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
DAY = dt.timedelta(days=1)
WEEK = dt.timedelta(days=7)
DATE = dt.date.fromisoformat
ABS_TOL = 1e-8
PRIMARY = ("token_sensitivity", "h100_offer", "a100_offer")
AI = ("token_sensitivity", "token_raw", "token_dynamic", "h100_offer", "a100_offer",
      "h100_stock", "a100_stock", "h100_share", "a100_share")
BTC = ("hashrate_eh_s", "btc_usd")
INPUT_PATHS = {
    "data/collection_36/design.json", "data/collection_36/source_receipt.json",
    "data/collection_36/coinmetrics_btc_daily.json",
    "data/collection_29/comparability_weekly_sensitivity.csv",
    "data/collection_25/history_price_indices.csv.gz", "data/collection_30/market_periods.csv.gz",
    "data/collection_35/joint_weekly_windows.csv.gz", "data/collection_34/calendar_context.csv.gz",
    "data/collection_34/model_event_profiles.csv.gz",
}
OUTPUT_NAMES = {
    "btc_daily.csv", "btc_weekly.csv", "aligned_weekly_levels.csv", "weekly_changes.csv",
    "support_audit.csv", "regression_sample.csv", "associations.csv", "regressions.csv",
    "btc_cp35_windows.csv.gz", "btc_event_cohorts.csv", "btc_model_event_profiles.csv.gz",
}
CHECKS = collections.Counter()
MAX_ERROR = 0.0


def sha(data):
    return hashlib.sha256(data).hexdigest()


def table(path):
    data = (ROOT / path).read_bytes()
    if str(path).endswith(".gz"):
        data = gzip.decompress(data)
    return list(csv.DictReader(io.StringIO(data.decode("utf-8"))))


def output(name):
    return table("data/collection_36/" + name)


def indexed(rows, keys):
    result = {}
    for row in rows:
        key = tuple(str(row[k]) for k in keys)
        assert key not in result, ("duplicate row", keys, key)
        result[key] = row
    return result


def field(actual, expected, context):
    global MAX_ERROR
    if isinstance(expected, (float, np.floating)):
        assert actual != "", (context, "unexpected missing value")
        value = float(actual)
        assert math.isfinite(value) and math.isfinite(expected), context
        error = abs(value - float(expected))
        MAX_ERROR = max(MAX_ERROR, error)
        assert error <= ABS_TOL, (context, value, expected, error)
        CHECKS["numeric_cells"] += 1
    else:
        assert str(actual) == str(expected), (context, actual, expected)
        CHECKS["exact_cells"] += 1


def row(actual, expected, context):
    assert set(actual) == set(expected), (context, "columns", set(actual) ^ set(expected))
    for key, value in expected.items():
        field(actual[key], value, (context, key))


def rows(actual, expected, keys, context):
    a, e = indexed(actual, keys), indexed(expected, keys)
    assert a.keys() == e.keys(), (context, "row support", a.keys() ^ e.keys())
    for key in e:
        row(a[key], e[key], (context, key))


def calendar_between(first, last, step=WEEK):
    assert last >= first and (last - first).days % step.days == 0
    return [first + step * k for k in range((last - first).days // step.days + 1)]


def pearson(a, b):
    if len(a) < 3:
        return ""
    ma, mb = math.fsum(a) / len(a), math.fsum(b) / len(b)
    xa, xb = [v - ma for v in a], [v - mb for v in b]
    aa, bb = math.fsum(v * v for v in xa), math.fsum(v * v for v in xb)
    return math.fsum(v * w for v, w in zip(xa, xb)) / math.sqrt(aa * bb) if aa and bb else ""


def median(values):
    ordered = sorted(values)
    middle = len(ordered) // 2
    return ordered[middle] if len(ordered) % 2 else (ordered[middle - 1] + ordered[middle]) / 2


def independent_fit(dates, x, y, bandwidth):
    """QR point estimate; pairwise calendar HAC via A Omega A', A=R^-1 Q'."""
    x, y = np.asarray(x, dtype=float), np.asarray(y, dtype=float)
    n, p = x.shape
    assert n > p and np.linalg.matrix_rank(x) == p and np.linalg.cond(x) <= 1e12
    q, r = np.linalg.qr(x, mode="reduced")
    influence = np.linalg.solve(r, q.T)
    beta = influence @ y
    residual = y - x @ beta
    ordinals = np.asarray([d.toordinal() for d in dates], dtype=np.int64)
    day_distance = np.abs(ordinals[:, None] - ordinals[None, :])
    assert not np.any(day_distance % 7), "non-weekly HAC observation"
    week_distance = day_distance / 7
    kernel = np.maximum(1.0 - week_distance / (bandwidth + 1), 0.0)
    # A dense kernel retains actual gaps: it is not a compressed-row lag loop.
    omega = kernel * np.outer(residual, residual)
    covariance = (n / (n - p)) * (influence @ omega @ influence.T)
    variance = float(covariance[1, 1])
    assert variance > 0 and np.max(np.abs(covariance - covariance.T)) < 1e-10
    se = math.sqrt(variance)
    total = math.fsum((float(v) - float(y.mean())) ** 2 for v in y)
    r2 = 1 - float(np.dot(residual, residual)) / total
    reduced = x[:, [j for j in range(p) if j != 1]]
    q0, r0 = np.linalg.qr(reduced, mode="reduced")
    reduced_beta = np.linalg.solve(r0, q0.T @ y)
    reduced_residual = y - reduced @ reduced_beta
    base_r2 = 1 - float(np.dot(reduced_residual, reduced_residual)) / total
    mx, my = float(x[:, 1].mean()), float(y.mean())
    bivariate = math.fsum((float(a) - mx) * (float(b) - my) for a, b in zip(x[:, 1], y)) / math.fsum((float(a) - mx) ** 2 for a in x[:, 1])
    z = statistics.NormalDist().inv_cdf(0.975)
    lower, upper = float(beta[1]) - z * se, float(beta[1]) + z * se
    return {
        "hash_beta": float(beta[1]), "hash_hac_se": se,
        "ci95_lower": lower, "ci95_upper": upper,
        "normal_p": 2 * statistics.NormalDist().cdf(-abs(float(beta[1]) / se)),
        "pearson_same_rows": pearson(list(y), list(x[:, 1])),
        "bivariate_beta_same_rows": bivariate, "r_squared": r2,
        "adjusted_r_squared": 1 - (1 - r2) * (n - 1) / (n - p),
        "base_without_hash_r_squared": base_r2,
        "incremental_r_squared_in_sample": r2 - base_r2,
        "hash_plus10pct_fitted_pct": 100 * (1.1 ** float(beta[1]) - 1),
        "hash_plus10pct_ci95_lower_pct": 100 * (1.1 ** lower - 1),
        "hash_plus10pct_ci95_upper_pct": 100 * (1.1 ** upper - 1),
    }


def verify():
    manifest_bytes = (HERE / "manifest.json").read_bytes()
    manifest = json.loads(manifest_bytes)
    assert manifest["checkpoint"] == 36
    assert set(manifest["input_hashes"]) == INPUT_PATHS
    for name, digest in manifest["input_hashes"].items():
        assert sha((ROOT / name).read_bytes()) == digest, ("input hash", name)
    assert {item["file"] for item in manifest["outputs"]} == OUTPUT_NAMES
    assert len(manifest["outputs"]) == len(OUTPUT_NAMES)
    for item in manifest["outputs"]:
        data = (HERE / item["file"]).read_bytes()
        assert len(data) == item["bytes"] and sha(data) == item["sha256"], ("output receipt", item["file"])
        assert len(output(item["file"])) == item["rows"], ("output rows", item["file"])
    design = json.loads((HERE / "design.json").read_bytes())
    receipt = json.loads((HERE / "source_receipt.json").read_bytes())
    assert design["primary_outcomes"] == list(PRIMARY)
    assert design["primary_lag_weeks"] == 0 and design["secondary_lags_weeks"] == [1, 4]
    assert design["minimum_regression_n"] == 52
    assert design["hac"]["primary_bandwidth_calendar_weeks"] == 4
    assert design["hac"]["kernel"] == "Bartlett"
    raw_bytes = (HERE / "coinmetrics_btc_daily.json").read_bytes()
    assert receipt["file"] == "coinmetrics_btc_daily.json"
    assert receipt["sha256"] == sha(raw_bytes) and receipt["bytes"] == len(raw_bytes)
    assert receipt["http_status"] == 200 and receipt["asset"] == "btc" and receipt["frequency"] == "1d"
    assert receipt["metrics"] == ["HashRate", "PriceUSD"]
    assert receipt["raw_metric_units"] == {"HashRate": "TH/s", "PriceUSD": "USD per BTC"}
    url = urlparse(receipt["response_url"])
    assert url.scheme == "https" and url.netloc == "community-api.coinmetrics.io"
    query = parse_qs(url.query)
    assert query["assets"] == ["btc"] and query["metrics"] == ["HashRate,PriceUSD"] and query["frequency"] == ["1d"]
    start, end = map(DATE, design["outcome_period"])
    first_day, last_day = map(DATE, design["btc_daily_period"])
    assert query["start_time"] == [str(first_day)] and query["end_time"] == [str(last_day)]
    assert receipt["first_date"] == str(first_day) and receipt["last_date"] == str(last_day)
    assert receipt["analysis_cutoff"] == str(end) and end == last_day
    assert first_day.weekday() == 0 and start.weekday() == end.weekday() == 6
    for key in ("missing_dates", "duplicate_dates", "missing_metrics"):
        assert receipt[key] == []
    payload = json.loads(raw_bytes)
    assert not payload.get("next_page_url") and receipt["next_page_url"] is None
    daily = {}
    expected_daily = []
    for record in payload["data"]:
        date = DATE(record["time"][:10])
        assert record["asset"] == "btc" and record["time"] == str(date) + "T00:00:00.000000000Z"
        assert date not in daily
        h, p = decimal.Decimal(record["HashRate"]), decimal.Decimal(record["PriceUSD"])
        assert h.is_finite() and p.is_finite() and h > 0 and p > 0
        daily[date] = (h, p)
        expected_daily.append({"date_utc": str(date), "HashRate_TH_s": record["HashRate"],
                               "PriceUSD_USD_per_BTC": record["PriceUSD"],
                               "day_end_utc_exclusive": str(date + DAY) + "T00:00:00Z"})
    assert sorted(daily) == calendar_between(first_day, last_day, DAY)
    assert len(daily) == receipt["rows"] == 952
    rows(output("btc_daily.csv"), expected_daily, ("date_utc",), "original daily values")
    weekly_groups = collections.defaultdict(list)
    for date in sorted(daily):
        weekly_groups[date + (6 - date.weekday()) * DAY].append(date)
    levels, regimes = {}, {}

    def put(series, date, value, regime):
        key = (series, date)
        assert key not in levels, ("duplicate source level", key)
        assert math.isfinite(value)
        assert 0 <= value <= 1 if series.endswith("_share") else value > 0
        levels[key], regimes[key] = value, regime

    expected_weekly = []
    with decimal.localcontext() as context:
        context.prec = 50
        for date, members in sorted(weekly_groups.items()):
            assert members == calendar_between(date - 6 * DAY, date, DAY)
            # TH/s divided by 1,000,000 is EH/s; this is not a power conversion.
            h = float(sum((daily[d][0] for d in members), decimal.Decimal(0)) / decimal.Decimal(7_000_000))
            p = float(sum((daily[d][1] for d in members), decimal.Decimal(0)) / decimal.Decimal(7))
            put(BTC[0], date, h, "coinmetrics_community")
            put(BTC[1], date, p, "coinmetrics_community")
            expected_weekly.append({"week_ending": str(date), "week_start": str(date - 6 * DAY),
                                    "daily_observations": 7, BTC[0]: h, BTC[1]: p})
    assert len(expected_weekly) == 136
    rows(output("btc_weekly.csv"), expected_weekly, ("week_ending",), "Decimal weekly means")

    for record in table("data/collection_29/comparability_weekly_sensitivity.csv"):
        date = DATE(record["week_ending"])
        put("token_raw", date, float(record["raw_index"]), "first_parent_catalogue")
        put("token_sensitivity", date, float(record["fix29_delay_exclude_all_index"]), "first_parent_catalogue")
    for series in ("token_raw", "token_sensitivity"):
        put(series, start, 100.0, "first_parent_catalogue")
    for record in table("data/collection_25/history_price_indices.csv.gz"):
        if record["history"] == "first_parent" and decimal.Decimal(record["input_share"]) == decimal.Decimal("0.75"):
            put("token_dynamic", DATE(record["week_ending"]), float(record["dynamic_provider_index"]), "first_parent_catalogue")
    market_seen = set()
    for record in table("data/collection_30/market_periods.csv.gz"):
        if record["frequency"] != "weekly" or record["gpu_name"] not in ("H100 SXM", "A100 SXM4"):
            continue
        gpu = {"H100 SXM": "h100", "A100 SXM4": "a100"}[record["gpu_name"]]
        date = DATE(record["period_end"])
        assert (gpu, date) not in market_seen
        market_seen.add((gpu, date))
        assert date.weekday() == 6 and DATE(record["period_start"]) == date - 6 * DAY
        assert record["calendar_days"] == "7"
        regime = record["stratum_source_instances"]
        if record["complete_calendar_count"] != "True" or record["observed_count_days"] != "7" or not regime or ";" in regime:
            continue
        for suffix, column in (("offer", "rented_offer_usd_per_gpu_hour"),
                               ("stock", "mean_total_observed_count"), ("share", "mean_daily_rented_share")):
            if record[column] and (suffix != "offer" or record["rented_price_observed_days"] == "7"):
                put(gpu + "_" + suffix, date, float(record[column]), regime)

    changes = {}
    for (series, date), current in levels.items():
        previous = (series, date - WEEK)
        if previous in levels and regimes[series, date] == regimes[previous]:
            changes[series, date] = 100 * (current - levels[previous]) if series.endswith("_share") else 100 * math.log(current / levels[previous])
    calendar = calendar_between(start, end)
    assert len(calendar) == 131
    expected_panel, expected_changes, expected_support = [], [], []
    for date in calendar:
        panel = {"week_ending": str(date), **{s: levels.get((s, date), "") for s in BTC + AI},
                 "h100_regime": regimes.get(("h100_offer", date), ""),
                 "a100_regime": regimes.get(("a100_offer", date), "")}
        expected_panel.append(panel)
        if date == start:
            continue
        change = {"week_ending": str(date),
                  **{s + ("_pp" if s.endswith("_share") else "_log_pp"): changes.get((s, date), "") for s in BTC + AI},
                  "h100_regime": panel["h100_regime"], "a100_regime": panel["a100_regime"]}
        expected_changes.append(change)
        for s in AI:
            reason = "included"
            if (s, date) not in levels:
                reason = "missing_or_incomplete_current_week"
            elif (s, date - WEEK) not in levels:
                reason = "missing_or_incomplete_previous_week"
            elif regimes[s, date] != regimes[s, date - WEEK]:
                reason = "source_regime_boundary"
            assert ((s, date) in changes) == (reason == "included")
            expected_support.append({"week_ending": str(date), "series": s, "return_status": reason,
                                     "own_lag_available": (s, date - WEEK) in changes,
                                     "source_regime": regimes.get((s, date), "")})
    rows(output("aligned_weekly_levels.csv"), expected_panel, ("week_ending",), "level support")
    rows(output("weekly_changes.csv"), expected_changes, ("week_ending",), "returns without gaps or regime crossing")
    rows(output("support_audit.csv"), expected_support, ("week_ending", "series"), "support exclusion reasons")
    common_returns = [date for date in calendar[1:] if all((s, date) in changes for s in PRIMARY)]
    model_dates = [date for date in common_returns
                   if all((s, date - WEEK) in changes for s in PRIMARY)
                   and all((s, date - lag * WEEK) in changes for s in BTC for lag in (0, 1, 4))]
    assert len(common_returns) == 124 and len(model_dates) == 121
    for date in model_dates:
        assert regimes["h100_offer", date] == regimes["a100_offer", date]
        for s in ("h100_offer", "a100_offer"):
            assert len({regimes[s, date - step * WEEK] for step in (0, 1, 2)}) == 1
    expected_sample = []
    for date in model_dates:
        record = {"week_ending": str(date), "gpu_source_regime": regimes["h100_offer", date]}
        for s in AI:
            record[s + "_change"] = changes.get((s, date), "")
            record[s + "_own_lag"] = changes.get((s, date - WEEK), "")
        for lag in (0, 1, 4):
            for s in BTC:
                record[s + "_lag" + str(lag)] = changes[s, date - lag * WEEK]
        expected_sample.append(record)
    rows(output("regression_sample.csv"), expected_sample, ("week_ending",), "identical calendar sample and lags")

    # Remaining tables are checked below against these original-source maps.
    verify_associations(levels, regimes, changes, calendar, common_returns, model_dates)
    fitted = verify_regressions(regimes, changes, model_dates, design)
    window_count, cohort_count, profile_count, supported_profiles = verify_events(levels, start, end)
    metadata = {"daily_rows": 952, "complete_btc_weeks_with_lookback": 136, "study_weekly_levels": 131,
                "common_return_weeks": len(common_returns), "common_regression_weeks": len(model_dates),
                "regression_first_week": str(model_dates[0]), "regression_last_week": str(model_dates[-1]),
                "regression_era_counts": dict(collections.Counter(regimes["h100_offer", d] for d in model_dates)),
                "cp35_original_windows": window_count, "btc_supported_cp35_windows": window_count,
                "event_profiles": profile_count}
    for key, expected in metadata.items():
        assert manifest[key] == expected, ("manifest metadata", key, manifest[key], expected)
    rows(manifest["primary_regressions"], [r for r in fitted if r["primary"]], ("outcome",), "manifest primary results")
    assert "no point-in-time" in manifest["limits"] and "measurement/selection" in manifest["limits"]
    assert "No energy or causal" in manifest["limits"]
    # Reject a concurrent input/output/manifest mutation while verifying.
    assert (HERE / "manifest.json").read_bytes() == manifest_bytes
    for name, digest in manifest["input_hashes"].items():
        assert sha((ROOT / name).read_bytes()) == digest, ("input changed during verification", name)
    for item in manifest["outputs"]:
        assert sha((HERE / item["file"]).read_bytes()) == item["sha256"]
    result = {
        "status": "PASS",
        "scope": "Independent original-source arithmetic and frozen receipts; no builder import or use of rounded output as calculation input",
        "manifest_sha256": sha(manifest_bytes),
        "checks": {
            "input_hashes": len(INPUT_PATHS), "output_hashes_and_row_counts": len(OUTPUT_NAMES),
            "daily_raw_records_and_units": len(daily), "complete_btc_weekly_means": len(expected_weekly),
            "study_weekly_levels": len(expected_panel), "weekly_change_rows": len(expected_changes),
            "source_support_checks": len(expected_support), "common_return_weeks": len(common_returns),
            "common_primary_and_lag_regression_rows": len(model_dates), "associations": len(output("associations.csv")),
            "regression_specifications": len(fitted), "independently_fitted_regressions": sum(r["status"] == "PASS" for r in fitted),
            "withheld_small_sample_specifications": sum(r["status"] != "PASS" for r in fitted),
            "holm_primary_coefficients": 3, "cp35_preserved_windows": window_count,
            "btc_complete_cp35_windows": window_count, "event_cohorts": cohort_count,
            "event_profiles": profile_count, "btc_supported_event_profiles_by_horizon": supported_profiles,
            "numeric_cells": CHECKS["numeric_cells"], "exact_cells": CHECKS["exact_cells"],
        },
        "methods": "Decimal weekly means; QR OLS; dense Bartlett kernel using actual calendar distances; influence-matrix HAC sandwich; independently calculated Holm adjustment, correlations, medians and window joins",
        "absolute_numeric_tolerance": ABS_TOL,
        "limits": "Validates archived source bytes and declared units, not upstream measurement truth or historical point-in-time availability. PASS is arithmetic/support validation, not a scientific hypothesis pass. Normal HAC intervals omit measurement and selection uncertainty. No causality, energy conversion, actual invoices or individual-model attribution is certified.",
    }
    (HERE / "verification.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))


def verify_associations(levels, regimes, changes, calendar, common_returns, model_dates):
    expected = []
    for s in AI:
        plans = [("change", lag, "common_three_primary_returns", common_returns) for lag in (0, 1, 4)]
        plans.append(("change", 0, "common_primary_regression", model_dates))
        if s.startswith("token"):
            plans += [("level", 0, "whole_token_period_descriptive", calendar),
                      ("level", 0, "common_primary_regression", model_dates)]
        else:
            labels = sorted({regime for (series, _), regime in regimes.items() if series == s})
            plans += [("level", 0, label, [d for d in calendar if regimes.get((s, d)) == label]) for label in labels]
        for basis, lag, label, dates in plans:
            source = levels if basis == "level" else changes
            chosen = sorted(d for d in dates if (s, d) in source and (BTC[0], d - lag * WEEK) in source)
            expected.append({"outcome": s, "basis": basis, "hashrate_lead_weeks": lag,
                             "sample": label, "n": len(chosen),
                             "first_week": str(chosen[0]) if chosen else "",
                             "last_week": str(chosen[-1]) if chosen else "",
                             "pearson_r": pearson([source[s, d] for d in chosen], [source[BTC[0], d - lag * WEEK] for d in chosen])})
    assert len(expected) == 54
    rows(output("associations.csv"), expected, ("outcome", "basis", "hashrate_lead_weeks", "sample"), "all correlations on declared support")


def verify_regressions(regimes, changes, model_dates, design):
    numeric_names = ("hash_beta", "hash_hac_se", "ci95_lower", "ci95_upper", "normal_p",
                     "holm_primary_p", "pearson_same_rows", "bivariate_beta_same_rows", "r_squared",
                     "adjusted_r_squared", "base_without_hash_r_squared", "incremental_r_squared_in_sample",
                     "hash_plus10pct_fitted_pct", "hash_plus10pct_ci95_lower_pct", "hash_plus10pct_ci95_upper_pct")
    specs = {(s, 0, 4, "pooled") for s in PRIMARY + ("token_raw",)}
    specs |= {(s, lag, 4, "pooled") for s in PRIMARY for lag in (1, 4)}
    specs |= {(s, 0, 8, "pooled") for s in PRIMARY}
    eras = sorted({regime for (s, _), regime in regimes.items() if s == "h100_offer"})
    assert eras == ["backfill", "vastai-exporter:8622"]
    specs |= {(s, 0, 4, era) for s in PRIMARY for era in eras}
    assert len(specs) == 19
    expected = []
    for s, lag, bandwidth, era in sorted(specs):
        dates = [d for d in model_dates if era == "pooled" or regimes["h100_offer", d] == era]
        labels = sorted({regimes[s, d] for d in dates}) if s.endswith("_offer") else []
        columns = ["intercept", "hashrate_log_change", "btc_price_log_change", "own_lag"]
        columns += ["regime:" + label for label in labels[1:]]
        qualifies = len(dates) >= design["minimum_regression_n"]
        record = {"outcome": s, "primary": s in PRIMARY and lag == 0 and bandwidth == 4 and era == "pooled",
                  "hashrate_lead_weeks": lag, "hac_calendar_weeks": bandwidth, "sample": era,
                  "n": len(dates), "first_week": str(dates[0]) if dates else "",
                  "last_week": str(dates[-1]) if dates else "", "parameters": len(columns),
                  "status": "PASS" if qualifies else "UNCERTAIN_n_below_" + str(design["minimum_regression_n"]),
                  **{name: "" for name in numeric_names}, "regressor_columns": ";".join(columns)}
        if qualifies:
            x = []
            for date in dates:
                x.append([1.0, changes[BTC[0], date - lag * WEEK], changes[BTC[1], date - lag * WEEK],
                          changes[s, date - WEEK]] + [float(regimes[s, date] == label) for label in labels[1:]])
            y = [changes[s, date] for date in dates]
            record.update(independent_fit(dates, x, y, bandwidth))
        expected.append(record)
    primary = sorted((r for r in expected if r["primary"]), key=lambda r: r["normal_p"])
    assert len(primary) == 3 and all(r["status"] == "PASS" for r in primary)
    for rank, record in enumerate(primary):
        # Holm at a rank is the largest Bonferroni-scaled p up to that rank.
        record["holm_primary_p"] = min(1.0, max((len(primary) - j) * primary[j]["normal_p"] for j in range(rank + 1)))
    rows(output("regressions.csv"), expected, ("outcome", "hashrate_lead_weeks", "hac_calendar_weeks", "sample"), "QR OLS and dense-calendar HAC")
    assert sum(r["status"] == "PASS" for r in expected) == 16
    assert sum(r["status"] != "PASS" for r in expected) == 3
    assert {r["n"] for r in expected if r["sample"] == "pooled"} == {121}
    return expected


def verify_events(levels, start, end):
    old_windows = table("data/collection_35/joint_weekly_windows.csv.gz")
    expected = []
    for old in old_windows:
        anchor, horizon = DATE(old["anchor_week_start"]), int(old["horizon_weeks_after_anchor"])
        assert anchor.weekday() == 0 and int(old["links"]) == horizon + 1
        baseline, target = anchor - DAY, anchor + (horizon + 1) * WEEK - DAY
        post_path = calendar_between(baseline, target)
        preceding = baseline - len(post_path[:-1]) * WEEK
        pre_path = calendar_between(preceding, baseline)
        complete = all((s, date) in levels for s in BTC for date in post_path)
        record = dict(old)
        record["btc_complete_post"] = complete
        for s in BTC:
            record[s + "_post_pct"] = 100 * (levels[s, target] / levels[s, baseline] - 1) if complete else ""
            record[s + "_pre_pct"] = 100 * (levels[s, baseline] / levels[s, preceding] - 1) if all((s, date) in levels for date in pre_path) else ""
        expected.append(record)
    assert len(old_windows) == 475 and all(r["btc_complete_post"] for r in expected)
    # String-valued legacy fields compare byte-for-byte, including blank cells.
    rows(output("btc_cp35_windows.csv.gz"), expected, ("anchor_week_start", "horizon_weeks_after_anchor"), "CP35 columns preserved and BTC arithmetic")
    contexts = indexed([r for r in table("data/collection_34/calendar_context.csv.gz") if r["frequency"] == "weekly"],
                       ("anchor_period_start", "horizon_periods_after_anchor", "date_shift_days"))
    groups = collections.defaultdict(list)
    for window in expected:
        if not window["btc_complete_post"]:
            continue
        for offset in (-1, 0, 1):
            context = contexts[window["anchor_week_start"], window["horizon_weeks_after_anchor"], str(offset)]
            for definition in ("broad", "core"):
                group = (int(window["horizon_weeks_after_anchor"]), offset, definition, context[definition + "_group"])
                groups[group].append((window, context))
    expected_cohorts = []
    columns = {"btc_hashrate": "hashrate_eh_s_post_pct", "btc_price": "btc_usd_post_pct",
               "token_sensitivity": "token_sensitivity_post", "h100_offer": "h100_sxm_rented_offer_post",
               "a100_offer": "a100_sxm4_rented_offer_post"}
    for (horizon, offset, definition, group), members in sorted(groups.items()):
        assert len({r["anchor_week_start"] for r, _ in members}) == len(members)
        record = {"horizon_weeks_after_anchor": horizon, "date_shift_days": offset,
                  "event_definition": definition, "group": group, "unique_anchor_weeks": len(members),
                  "later_registered_windows": sum(int(c["later_records"]) > 0 for _, c in members),
                  "isolated_org_day_windows": sum(int(c["post_org_days"]) == 1 for _, c in members)}
        for label, column in columns.items():
            record[label + "_median_post_pct"] = median([float(r[column]) for r, _ in members])
        expected_cohorts.append(record)
    assert len(expected_cohorts) == 120
    rows(output("btc_event_cohorts.csv"), expected_cohorts, ("horizon_weeks_after_anchor", "date_shift_days", "event_definition", "group"), "all event-cohort medians and overlap counts")
    old_profiles = table("data/collection_34/model_event_profiles.csv.gz")
    expected_profiles = []
    carried = ("event_id", "model_family", "event_date", "broad_role", "core_role",
               "anchor_week_start", "other_registered_org_days_5_links")
    supported_profiles = collections.Counter()
    for old in old_profiles:
        anchor = DATE(old["anchor_week_start"])
        event_date = DATE(old["event_date"])
        assert anchor.weekday() == 0 and anchor <= event_date <= anchor + 6 * DAY
        record = {key: old[key] for key in carried}
        for horizon in (1, 4):
            baseline, target = anchor - DAY, anchor + (horizon + 1) * WEEK - DAY
            eligible = (start <= anchor + 6 * DAY <= end and target <= end and old["broad_role"] != "out_of_scope")
            path = calendar_between(baseline, target)
            for s in BTC:
                valid = eligible and all((s, d) in levels for d in path)
                record[s + "_h" + str(horizon) + "_pct"] = 100 * (levels[s, target] / levels[s, baseline] - 1) if valid else ""
                if valid and s == BTC[0]:
                    supported_profiles[str(horizon)] += 1
        expected_profiles.append(record)
    assert len(old_profiles) == 292
    rows(output("btc_model_event_profiles.csv.gz"), expected_profiles, ("event_id",), "all event joins, scope exclusions and horizon boundaries")
    return len(old_windows), len(expected_cohorts), len(old_profiles), dict(supported_profiles)


if __name__ == "__main__":
    verify()
