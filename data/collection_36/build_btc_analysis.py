"""CP36: fixed-calendar BTC context; descriptive, not a causal estimator.

Offline: original Community API response plus frozen CP25/29/30/34/35 inputs.
All lags and HAC weights use calendar distance, never compressed row positions.
"""
from __future__ import annotations

import collections
import csv
import datetime as dt
import gzip
import hashlib
import io
import json
import math
import platform
import statistics
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
DAY = dt.timedelta(days=1)
WEEK = 7 * DAY
D = dt.date.fromisoformat
PRIMARY = ("token_sensitivity", "h100_offer", "a100_offer")
AI = ("token_sensitivity", "token_raw", "token_dynamic", "h100_offer", "a100_offer",
      "h100_stock", "a100_stock", "h100_share", "a100_share")
SHARES = {"h100_share", "a100_share"}
INPUTS: dict[str, str] = {}


def digest(b):
    return hashlib.sha256(b).hexdigest()


def source(path):
    b = (ROOT / path).read_bytes()
    INPUTS[path] = digest(b)
    return b


def read_csv(path):
    b = source(path)
    if path.endswith(".gz"):
        b = gzip.decompress(b)
    return list(csv.DictReader(io.StringIO(b.decode())))


def rounded(row):
    return {k: round(float(v), 10) if isinstance(v, (float, np.floating)) else v
            for k, v in row.items()}


def write_csv(name, rows):
    assert rows, name
    s = io.StringIO(newline="")
    w = csv.DictWriter(s, list(rows[0]), lineterminator="\n")
    w.writeheader()
    w.writerows(rounded(r) for r in rows)
    b = s.getvalue().encode()
    if name.endswith(".gz"):
        b = gzip.compress(b, mtime=0)
    (OUT / name).write_bytes(b)
    return {"file": name, "rows": len(rows), "bytes": len(b), "sha256": digest(b)}


def weeks(first, last):
    return [first + i * WEEK for i in range((last - first).days // 7 + 1)]


def complete_week(daily, ending, field):
    dates = [ending - i * DAY for i in range(7)]
    if not all(d in daily and field in daily[d] for d in dates):
        return None
    values = [daily[d][field] for d in dates]
    if not all(math.isfinite(v) and v > 0 for v in values):
        raise ValueError("nonpositive/nonfinite source observation")
    return math.fsum(values) / 7


def calendar_changes(values, regimes, share=False):
    changes = {}
    for d, value in sorted(values.items()):
        previous = d - WEEK
        if previous not in values or regimes[d] != regimes[previous]:
            continue
        changes[d] = 100 * (value - values[previous]) if share else 100 * math.log(value / values[previous])
    return changes


def corr(a, b):
    if len(a) < 3 or np.std(a) == 0 or np.std(b) == 0:
        return ""
    return float(np.corrcoef(np.asarray(a), np.asarray(b))[0, 1])


def fit_hac(dates, x, y, bandwidth):
    """OLS and calendar-distance Bartlett HAC, finite-sample factor n/(n-p)."""
    x = np.asarray(x, dtype=np.float64)
    y = np.asarray(y, dtype=np.float64)
    n, p = x.shape
    if n <= p or np.linalg.matrix_rank(x) != p or np.linalg.cond(x) > 1e12:
        raise ValueError("insufficient or singular regression design")
    beta = np.linalg.lstsq(x, y, rcond=None)[0]
    residual = y - x @ beta
    score = x * residual[:, None]
    meat = score.T @ score
    by_date = {d: i for i, d in enumerate(dates)}
    assert len(by_date) == n
    for lag in range(1, bandwidth + 1):
        weight = 1 - lag / (bandwidth + 1)
        for i, d in enumerate(dates):
            j = by_date.get(d - lag * WEEK)
            if j is not None:
                product = np.outer(score[i], score[j])
                meat += weight * (product + product.T)
    inverse = np.linalg.inv(x.T @ x)
    covariance = (n / (n - p)) * inverse @ meat @ inverse
    diagonal = np.diag(covariance)
    if np.min(diagonal) < -1e-10:
        raise ValueError("negative HAC variance")
    se = np.sqrt(np.maximum(diagonal, 0))
    total = float(np.sum((y - y.mean()) ** 2))
    r2 = 1 - float(residual @ residual) / total if total > 0 else 0.
    return beta, se, r2, 1 - (1 - r2) * (n - 1) / (n - p)


def holm(pvalues):
    order = sorted(range(len(pvalues)), key=lambda i: pvalues[i])
    result = [0.] * len(pvalues)
    largest = 0.
    for rank, i in enumerate(order):
        largest = max(largest, (len(pvalues) - rank) * pvalues[i])
        result[i] = min(1., largest)
    return result


def build():
    design = json.loads(source("data/collection_36/design.json"))
    assert list(PRIMARY) == design["primary_outcomes"]
    receipt = json.loads(source("data/collection_36/source_receipt.json"))
    raw = source("data/collection_36/coinmetrics_btc_daily.json")
    assert digest(raw) == receipt["sha256"] and len(raw) == receipt["bytes"]
    payload = json.loads(raw)
    assert not payload.get("next_page_url")
    daily = {}
    daily_rows = []
    for r in payload["data"]:
        d = D(r["time"][:10])
        assert r["asset"] == "btc" and d not in daily
        assert r["time"][10:] == "T00:00:00.000000000Z", r["time"]
        h, p = float(r["HashRate"]), float(r["PriceUSD"])
        assert h > 0 and p > 0 and math.isfinite(h) and math.isfinite(p)
        daily[d] = {"hashrate_eh_s": h / 1e6, "btc_usd": p}
        daily_rows.append({"date_utc": str(d), "HashRate_TH_s": r["HashRate"],
                           "PriceUSD_USD_per_BTC": r["PriceUSD"], "day_end_utc_exclusive": str(d + DAY) + "T00:00:00Z"})
    lo, hi = map(D, design["btc_daily_period"])
    assert sorted(daily) == [lo + i * DAY for i in range((hi - lo).days + 1)]
    assert len(daily) == receipt["rows"] == 952
    weekly = []
    values = collections.defaultdict(dict)
    regimes = collections.defaultdict(dict)
    for d in weeks(lo + 6 * DAY, hi):
        row = {"week_ending": str(d), "week_start": str(d - 6 * DAY), "daily_observations": 7}
        for s in ("hashrate_eh_s", "btc_usd"):
            v = complete_week(daily, d, s)
            assert v is not None
            row[s] = v
            values[s][d] = v
            regimes[s][d] = "coinmetrics_community"
        weekly.append(row)

    start, end = map(D, design["outcome_period"])
    calendar = weeks(start, end)
    assert start.weekday() == end.weekday() == 6 and len(calendar) == 131
    for r in read_csv("data/collection_29/comparability_weekly_sensitivity.csv"):
        d = D(r["week_ending"])
        for s, col in (("token_raw", "raw_index"), ("token_sensitivity", "fix29_delay_exclude_all_index")):
            values[s][d] = float(r[col])
            regimes[s][d] = "first_parent_catalogue"
    for s in ("token_raw", "token_sensitivity"):
        values[s][start] = 100.
        regimes[s][start] = "first_parent_catalogue"
    for r in read_csv("data/collection_25/history_price_indices.csv.gz"):
        if r["history"] == "first_parent" and float(r["input_share"]) == .75:
            d = D(r["week_ending"])
            values["token_dynamic"][d] = float(r["dynamic_provider_index"])
            regimes["token_dynamic"][d] = "first_parent_catalogue"
    market = read_csv("data/collection_30/market_periods.csv.gz")
    market_rows = {}
    columns = {"offer": "rented_offer_usd_per_gpu_hour", "stock": "mean_total_observed_count", "share": "mean_daily_rented_share"}
    for r in market:
        if r["frequency"] != "weekly" or r["gpu_name"] not in ("H100 SXM", "A100 SXM4"):
            continue
        g = "h100" if r["gpu_name"] == "H100 SXM" else "a100"
        d = D(r["period_end"])
        market_rows[g, d] = r
        reg = r["stratum_source_instances"]
        if r["complete_calendar_count"] != "True" or int(r["observed_count_days"]) != 7 or not reg or ";" in reg:
            continue
        for kind, col in columns.items():
            if not r[col] or (kind == "offer" and int(r["rented_price_observed_days"]) != 7):
                continue
            s = g + "_" + kind
            v = float(r[col])
            assert (0 <= v <= 1) if kind == "share" else v > 0
            assert d not in values[s]
            values[s][d] = v
            regimes[s][d] = reg

    changes = {s: calendar_changes(values[s], regimes[s], s in SHARES) for s in values}
    all_series = ("hashrate_eh_s", "btc_usd") + AI
    panel = []
    return_rows = []
    support = []
    for d in calendar:
        row = {"week_ending": str(d)}
        for s in all_series:
            row[s] = values[s].get(d, "")
        row["h100_regime"] = regimes["h100_offer"].get(d, "")
        row["a100_regime"] = regimes["a100_offer"].get(d, "")
        panel.append(row)
        if d == start:
            continue
        change = {"week_ending": str(d)}
        for s in all_series:
            change[s + ("_pp" if s in SHARES else "_log_pp")] = changes[s].get(d, "")
        change["h100_regime"] = row["h100_regime"]
        change["a100_regime"] = row["a100_regime"]
        return_rows.append(change)
        for s in AI:
            if d not in values[s]:
                reason = "missing_or_incomplete_current_week"
            elif d - WEEK not in values[s]:
                reason = "missing_or_incomplete_previous_week"
            elif regimes[s][d] != regimes[s][d - WEEK]:
                reason = "source_regime_boundary"
            else:
                reason = "included"
            support.append({"week_ending": str(d), "series": s, "return_status": reason,
                            "own_lag_available": d - WEEK in changes[s], "source_regime": regimes[s].get(d, "")})

    # One common calendar sample; keep it fixed for every primary/lag model.
    common_returns = [d for d in calendar[1:] if all(d in changes[s] for s in PRIMARY)]
    common_model = [d for d in common_returns if all(d - WEEK in changes[s] for s in PRIMARY)
                    and all(d - lag * WEEK in changes[s] for s in ("hashrate_eh_s", "btc_usd") for lag in (0, 1, 4))]
    assert all(regimes["h100_offer"][d] == regimes["a100_offer"][d] for d in common_returns)
    common_rows = []
    for d in common_model:
        r = {"week_ending": str(d), "gpu_source_regime": regimes["h100_offer"][d]}
        for s in AI:
            r[s + "_change"] = changes[s].get(d, "")
            r[s + "_own_lag"] = changes[s].get(d - WEEK, "")
        for lag in (0, 1, 4):
            for s in ("hashrate_eh_s", "btc_usd"):
                r[s + "_lag" + str(lag)] = changes[s][d - lag * WEEK]
        common_rows.append(r)

    associations = []
    def association(s, ds, basis, lag, group):
        v = values if basis == "level" else changes
        chosen = [d for d in ds if d in v[s] and d - lag * WEEK in v["hashrate_eh_s"]]
        associations.append({"outcome": s, "basis": basis, "hashrate_lead_weeks": lag,
                             "sample": group, "n": len(chosen), "first_week": str(min(chosen)) if chosen else "",
                             "last_week": str(max(chosen)) if chosen else "",
                             "pearson_r": corr([v[s][d] for d in chosen], [v["hashrate_eh_s"][d - lag * WEEK] for d in chosen])})
    for s in AI:
        for lag in (0, 1, 4):
            association(s, common_returns, "change", lag, "common_three_primary_returns")
        association(s, common_model, "change", 0, "common_primary_regression")
        if s.startswith("token"):
            association(s, calendar, "level", 0, "whole_token_period_descriptive")
            association(s, common_model, "level", 0, "common_primary_regression")
        else:
            for reg in sorted(set(regimes[s].values())):
                association(s, [d for d in calendar if regimes[s].get(d) == reg], "level", 0, reg)

    regressions = []
    specifications = [(s, 0, 4, "pooled", s in PRIMARY) for s in (*PRIMARY, "token_raw")]
    specifications += [(s, lag, 4, "pooled", False) for s in PRIMARY for lag in (1, 4)]
    specifications += [(s, 0, 8, "pooled", False) for s in PRIMARY]
    specifications += [(s, 0, 4, era, False) for s in PRIMARY for era in sorted(set(regimes["h100_offer"].values()))]
    for s, lag, bandwidth, era, primary in specifications:
        ds = [d for d in common_model if era == "pooled" or regimes["h100_offer"][d] == era]
        reglabels = sorted({regimes[s][d] for d in ds}) if s in ("h100_offer", "a100_offer") else []
        cols = ["intercept", "hashrate_log_change", "btc_price_log_change", "own_lag"] + ["regime:" + reg for reg in reglabels[1:]]
        record = {"outcome": s, "primary": primary, "hashrate_lead_weeks": lag, "hac_calendar_weeks": bandwidth,
                  "sample": era, "n": len(ds), "first_week": str(min(ds)) if ds else "", "last_week": str(max(ds)) if ds else "", "parameters": len(cols),
                  "status": "PASS" if len(ds) >= design["minimum_regression_n"] else "UNCERTAIN_n_below_" + str(design["minimum_regression_n"]),
                  "hash_beta": "", "hash_hac_se": "", "ci95_lower": "", "ci95_upper": "", "normal_p": "", "holm_primary_p": "",
                  "pearson_same_rows": "", "bivariate_beta_same_rows": "", "r_squared": "", "adjusted_r_squared": "",
                  "base_without_hash_r_squared": "", "incremental_r_squared_in_sample": "", "hash_plus10pct_fitted_pct": "",
                  "hash_plus10pct_ci95_lower_pct": "", "hash_plus10pct_ci95_upper_pct": "", "regressor_columns": ";".join(cols)}
        if record["status"] == "PASS":
            x = [[1., changes["hashrate_eh_s"][d - lag * WEEK], changes["btc_usd"][d - lag * WEEK], changes[s][d - WEEK]]
                 + [float(regimes[s][d] == reg) for reg in reglabels[1:]] for d in ds]
            y = [changes[s][d] for d in ds]
            beta, se, r2, ar2 = fit_hac(ds, x, y, bandwidth)
            lower, upper = beta[1] - 1.959963984540054 * se[1], beta[1] + 1.959963984540054 * se[1]
            assert se[1] > 0
            base = np.delete(np.asarray(x), 1, axis=1)
            b0 = np.linalg.lstsq(base, y, rcond=None)[0]
            residual0 = np.asarray(y) - base @ b0
            base_r2 = 1 - float(residual0 @ residual0) / float(np.sum((np.asarray(y) - np.mean(y)) ** 2))
            bv = np.linalg.lstsq(np.asarray(x)[:, :2], y, rcond=None)[0][1]
            record.update(hash_beta=beta[1], hash_hac_se=se[1], ci95_lower=lower, ci95_upper=upper,
                          normal_p=math.erfc(abs(beta[1] / se[1]) / math.sqrt(2)), pearson_same_rows=corr(y, np.asarray(x)[:, 1]),
                          bivariate_beta_same_rows=bv, r_squared=r2, adjusted_r_squared=ar2, base_without_hash_r_squared=base_r2,
                          incremental_r_squared_in_sample=r2 - base_r2, hash_plus10pct_fitted_pct=100 * math.expm1(beta[1] * math.log(1.1)),
                          hash_plus10pct_ci95_lower_pct=100 * math.expm1(lower * math.log(1.1)), hash_plus10pct_ci95_upper_pct=100 * math.expm1(upper * math.log(1.1)))
        regressions.append(record)
    primary_rows = [r for r in regressions if r["primary"]]
    assert len(primary_rows) == 3 and all(r["status"] == "PASS" for r in primary_rows)
    for r, p in zip(primary_rows, holm([r["normal_p"] for r in primary_rows])):
        r["holm_primary_p"] = p

    # CP35 windows stay on their original support; BTC availability is explicit.
    joint = read_csv("data/collection_35/joint_weekly_windows.csv.gz")
    enriched = []
    for old in joint:
        r = dict(old)
        anchor = D(old["anchor_week_start"])
        horizon = int(old["horizon_weeks_after_anchor"])
        baseline = anchor - DAY
        target = anchor + (horizon + 1) * WEEK - DAY
        path = weeks(baseline, target)
        supported = all(d in values[s] for d in path for s in ("hashrate_eh_s", "btc_usd"))
        r["btc_complete_post"] = supported
        for s in ("hashrate_eh_s", "btc_usd"):
            pre_start = baseline - (horizon + 1) * WEEK
            pre_path = weeks(pre_start, baseline)
            r[s + "_post_pct"] = 100 * (values[s][target] / values[s][baseline] - 1) if supported else ""
            r[s + "_pre_pct"] = 100 * (values[s][baseline] / values[s][pre_start] - 1) if all(d in values[s] for d in pre_path) else ""
        enriched.append(r)
    contexts = {(r["anchor_period_start"], int(r["horizon_periods_after_anchor"]), int(r["date_shift_days"])): r
                for r in read_csv("data/collection_34/calendar_context.csv.gz") if r["frequency"] == "weekly"}
    grouped = collections.defaultdict(list)
    for r in enriched:
        if not r["btc_complete_post"]:
            continue
        h = int(r["horizon_weeks_after_anchor"])
        for offset in (-1, 0, 1):
            c = contexts[r["anchor_week_start"], h, offset]
            for role in ("broad", "core"):
                grouped[h, offset, role, c[role + "_group"]].append((r, c))
    cohort = []
    for (h, offset, role, group), rows in sorted(grouped.items()):
        r = {"horizon_weeks_after_anchor": h, "date_shift_days": offset, "event_definition": role, "group": group,
             "unique_anchor_weeks": len(rows), "later_registered_windows": sum(int(c["later_records"]) > 0 for _, c in rows),
             "isolated_org_day_windows": sum(int(c["post_org_days"]) == 1 for _, c in rows)}
        for s, col in (("btc_hashrate", "hashrate_eh_s_post_pct"), ("btc_price", "btc_usd_post_pct"),
                       ("token_sensitivity", "token_sensitivity_post"), ("h100_offer", "h100_sxm_rented_offer_post"), ("a100_offer", "a100_sxm4_rented_offer_post")):
            r[s + "_median_post_pct"] = statistics.median(float(x[col]) for x, _ in rows)
        cohort.append(r)
    profiles = []
    for old in read_csv("data/collection_34/model_event_profiles.csv.gz"):
        r = {k: old[k] for k in ("event_id", "model_family", "event_date", "broad_role", "core_role", "anchor_week_start", "other_registered_org_days_5_links")}
        a = D(old["anchor_week_start"])
        for h in (1, 4):
            b = a - DAY
            t = a + (h + 1) * WEEK - DAY
            supported = start <= a + 6 * DAY <= end and t <= end and old["broad_role"] != "out_of_scope"
            for s in ("hashrate_eh_s", "btc_usd"):
                valid = supported and all(d in values[s] for d in weeks(b, t))
                r[s + "_h" + str(h) + "_pct"] = 100 * (values[s][t] / values[s][b] - 1) if valid else ""
        profiles.append(r)

    outputs = [write_csv("btc_daily.csv", daily_rows), write_csv("btc_weekly.csv", weekly),
               write_csv("aligned_weekly_levels.csv", panel), write_csv("weekly_changes.csv", return_rows),
               write_csv("support_audit.csv", support), write_csv("regression_sample.csv", common_rows),
               write_csv("associations.csv", associations), write_csv("regressions.csv", regressions),
               write_csv("btc_cp35_windows.csv.gz", enriched), write_csv("btc_event_cohorts.csv", cohort),
               write_csv("btc_model_event_profiles.csv.gz", profiles)]
    meta = {"checkpoint": 36, "daily_rows": len(daily), "complete_btc_weeks_with_lookback": len(weekly),
            "study_weekly_levels": len(calendar), "common_return_weeks": len(common_returns), "common_regression_weeks": len(common_model),
            "regression_first_week": str(min(common_model)), "regression_last_week": str(max(common_model)),
            "regression_era_counts": dict(collections.Counter(regimes["h100_offer"][d] for d in common_model)),
            "cp35_original_windows": len(joint), "btc_supported_cp35_windows": sum(r["btc_complete_post"] for r in enriched),
            "event_profiles": len(profiles), "primary_regressions": [rounded(r) for r in primary_rows],
            "input_hashes": INPUTS, "outputs": outputs,
            "runtime": {"python": platform.python_version(), "numpy": np.__version__, "dtype": "float64", "blas_threads_for_reproduction": 1},
            "limits": "Association only; no point-in-time source vintages. Daily CM PriceUSD closes carry beginning-of-day labels. BTC/GPU weekly means and token Sunday catalogues are not synchronous effective prices. Calendar gaps and source changes are excluded, never filled. Nominal HAC intervals omit measurement/selection uncertainty; Holm applies only to three primary models. Era with <52 observations is withheld. No energy or causal conversion inference."}
    (OUT / "manifest.json").write_text(json.dumps(meta, indent=2) + "\n")
    print(json.dumps({k: v for k, v in meta.items() if k not in ("input_hashes", "outputs")}, indent=2))


if __name__ == "__main__":
    build()
