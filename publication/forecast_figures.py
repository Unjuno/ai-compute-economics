"""Render frozen forecast diagnostics without rerunning or changing the study.

``build(root, output_root)`` writes two figures, their exact plotted rows, and
source/interpretation notes. Both roots are repository-shaped directories.
No network, sampling, model fitting, or source mutation occurs here.
"""
from __future__ import annotations

import csv
import hashlib
import json
import math
from pathlib import Path


BASE_COMMIT = "921323d420c3eec4e300b6a27ad139e8153295ef"
INPUTS = {
    "historical": (
        "research/forecast_power_2027/result.json",
        "b98733b24440cf6ef7a12b4c6cb4207860ba08f8",
    ),
    "claims": (
        "research/forecast_claim_2027/result.json",
        "6b0d771231770bbbdf7fc8562cce741fcfedf926",
    ),
    "interpretation": (
        "research/forecast_claim_2027/interpretation_addendum.json",
        "b0736821b18c217a92ad3321dd551a1ecd742781",
    ),
}
SERIES = [
    ("token_sensitivity_log_pp", "Token sensitivity", "token"),
    ("h100_offer_log_pp", "H100 offer", "h100"),
    ("a100_offer_log_pp", "A100 offer", "a100"),
]
MODELS = [
    ("M0", "Zero change", "zero_mae", "zero", "m0"),
    ("M1", "BTC baseline", "btc_mae", "baseline", "m1"),
    ("M2", "+ Hashrate", "hash_mae", "hash", "m2"),
]


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def _load_inputs(root):
    values, sources = {}, []
    for key, (path, expected_blob) in INPUTS.items():
        raw = (root / path).read_bytes()
        blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
        _require(blob == expected_blob, f"Frozen input changed: {path}")
        values[key] = json.loads(raw)
        sources.append({
            "id": key,
            "path": path,
            "git_blob": blob,
            "sha256": hashlib.sha256(raw).hexdigest(),
            "bytes": len(raw),
            "commit": BASE_COMMIT,
        })
    return values, sources


def _write_csv(path, rows):
    _require(bool(rows), "A publication table must not be empty")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def _reviewed_mae_rows(historical, claims):
    _require(historical["test_weeks"] == 65, "Historical common-week count")
    _require(historical["first_test"] == "2025-07-06" and historical["last_test"] == "2026-11-29", "Historical span")
    rows = []
    for outcome, label, _ in SERIES:
        recorded = next(item for item in claims["historical"] if item["outcome"] == outcome)
        earlier = next(item for item in historical["outcomes"] if item["outcome"] == outcome)
        predictions = [p for p in historical["predictions"] if p["outcome"] == outcome]
        _require(len(predictions) == recorded["n"] == 65, "Matched evaluation weeks")
        for model_id, model_label, mae_key, earlier_key, _ in MODELS:
            prediction_key = {"M0": None, "M1": "baseline", "M2": "hash"}[model_id]
            recomputed = math.fsum(abs(p["actual"] - (p[prediction_key] if prediction_key else 0)) for p in predictions) / len(predictions)
            value = recorded[mae_key]
            _require(math.isclose(recomputed, value, rel_tol=1e-12, abs_tol=1e-12), "MAE differs from paired predictions")
            _require(math.isclose(earlier[earlier_key]["mae"], value, rel_tol=1e-9, abs_tol=1e-9), "CP54h/CP54k MAE disagreement")
            rows.append({
                "figure": "forecast_errors",
                "outcome": outcome,
                "series": label,
                "model": model_id,
                "model_label": model_label,
                "mae": value,
                "display_value": f"{value:.4f}",
                "unit": "log_pp",
                "si_unit": "1",
                "evaluation_weeks": len(predictions),
                "first_target": historical["first_test"],
                "last_target": historical["last_test"],
                "training_cutoff": "target_minus_2_weeks",
                "minimum_eligible_training_rows": 52,
                "scope": "fixed_vintage_retrospective_descriptive",
                "source_path": INPUTS["claims"][0],
            })
        _require(recorded["zero_mae"] < recorded["hash_mae"], "Figure headline requires M0 lower than M2 in each market")
    return rows


def _reviewed_claim_rows(claims):
    scenario = next(item for item in claims["validation"] if item["scenario"] == "pooled4")
    method = next(item for item in scenario["methods"] if item["id"] == "marginal_envelope_iut")
    rows = []
    _require(scenario["accepted"] == 8000, "Accepted simulation count")
    for percent in (5, 10, 20):
        shift = next(item for item in method["power"] if item["id"] == f"equal_required_{percent}")
        _require(shift["b_percent"] == shift["c_percent"] == percent, "Only the equal-required primary shift is plotted")
        for j, (outcome, label, _) in enumerate(SERIES):
            record = next(item for item in shift["claims"] if item["outcome"] == outcome)
            _require(record["n"] == 8000 and record["count"] / record["n"] == record["rate"], "Claim count/rate denominator")
            _require(0 <= record["lo"] <= record["rate"] <= record["hi"] <= 1, "Ordered Wilson bounds")
            scale = claims["zero_mae_scale"][j]
            rows.append({
                "figure": "claim_detection",
                "outcome": outcome,
                "series": label,
                "method": method["id"],
                "scenario": scenario["scenario"],
                "shift_id": shift["id"],
                "b_shift_percent_of_historical_m0_mae": percent,
                "c_shift_percent_of_historical_m0_mae": percent,
                "historical_m0_mae_log_pp": scale,
                "injected_b_shift_log_pp": scale * percent / 100,
                "injected_c_shift_log_pp": scale * percent / 100,
                "both_pass_count": record["count"],
                "accepted_samples": record["n"],
                "both_pass_rate": record["rate"],
                "wilson95_low": record["lo"],
                "wilson95_high": record["hi"],
                "plot_rate_percent": record["rate"] * 100,
                "plot_low_percent": record["lo"] * 100,
                "plot_high_percent": record["hi"] * 100,
                "selected_supported_weeks": 40,
                "candidate_calendar_slots": 46,
                "scope": "synthetic_fixed_shape_location_shift_conditional_selection",
                "interval_scope": "pointwise_monte_carlo_only",
                "source_path": INPUTS["claims"][0],
            })
    return rows


def _draw_mae(rows, output_root, colors, save_figure):
    from matplotlib import pyplot as plt
    from matplotlib.ticker import MaxNLocator

    fig, axes = plt.subplots(1, 3, figsize=(14, 6.2))
    fig.subplots_adjust(left=.07, right=.98, bottom=.285, top=.75, wspace=.32)
    fig.text(.045, .96, "Adding hashrate did not beat zero-change forecasts", fontsize=22, weight="bold", va="top")
    fig.text(.045, .895, "65 common weeks  |  6 Jul 2025–29 Nov 2026  |  Lower mean absolute error is better", fontsize=12, color=colors["muted"])
    for ax, (outcome, label, _) in zip(axes, SERIES):
        selected = [r for r in rows if r["outcome"] == outcome]
        values = [r["mae"] for r in selected]
        bars = ax.bar(range(3), values, width=.64, color=[colors[item[4]] for item in MODELS])
        ax.set_title(label, pad=16, loc="left")
        ax.set_ylim(0, max(values) * 1.23)
        ax.set_xlim(-.6, 2.6)
        ax.set_ylabel("MAE (log pp)")
        ax.set_xticks(range(3), [f"{r['model']}\n{r['model_label']}" for r in selected])
        ax.tick_params(axis="x", length=0, pad=9)
        ax.yaxis.set_major_locator(MaxNLocator(nbins=5, min_n_ticks=4))
        ax.grid(axis="y")
        ax.spines["left"].set_visible(False)
        ax.tick_params(axis="y", length=0)
        for bar, row in zip(bars, selected):
            ax.annotate(row["display_value"], (bar.get_x() + bar.get_width() / 2, bar.get_height()),
                        xytext=(0, 7), textcoords="offset points", ha="center", fontsize=12, weight="semibold")
    fig.text(.045, .17, "M0: zero change.  M1: lag-2 weekly log changes of outcome + BTC price.  M2: add lag-2 weekly hashrate log change.", fontsize=10.5)
    fig.text(.045, .112, "Independent vertical scales. log pp = 100 × log price ratio; these are not dollar errors.", fontsize=10.5, color=colors["muted"])
    fig.text(.045, .058, "FIXED-VINTAGE HISTORY  ·  Descriptive comparison, not point-in-time or prospective validation  ·  Sources: CP54h / CP54k", fontsize=10, color=colors["muted"])
    exports = save_figure(fig, output_root / "docs/figures/forecast_errors")
    plt.close(fig)
    return [str(path.relative_to(output_root)) for path in exports]


def _draw_claims(rows, output_root, colors, save_figure):
    from matplotlib import pyplot as plt
    from matplotlib.ticker import PercentFormatter

    fig, axes = plt.subplots(1, 3, figsize=(14, 6.5))
    fig.subplots_adjust(left=.07, right=.98, bottom=.315, top=.75, wspace=.30)
    fig.text(.045, .96, "Small injected gains can remain difficult to detect", fontsize=22, weight="bold", va="top")
    fig.text(.045, .895, "SYNTHETIC  ·  The hashrate model must pass both required comparisons  ·  Pointwise 95% Monte Carlo intervals", fontsize=12, color=colors["muted"])
    for ax, (outcome, label, color_key) in zip(axes, SERIES):
        selected = [r for r in rows if r["outcome"] == outcome]
        x = [r["b_shift_percent_of_historical_m0_mae"] for r in selected]
        y = [r["plot_rate_percent"] for r in selected]
        lo = [r["plot_low_percent"] for r in selected]
        hi = [r["plot_high_percent"] for r in selected]
        color = colors[color_key]
        ax.errorbar(x, y, yerr=[[a - b for a, b in zip(y, lo)], [b - a for a, b in zip(y, hi)]],
                    color=color, marker="o", markersize=4, linewidth=2.2, ecolor=colors["ink"],
                    elinewidth=1.2, capsize=5, capthick=1.2)
        ax.set_title(label, pad=16, loc="left")
        ax.set_xlim(3.3, 21.7)
        ax.set_ylim(0, 100)
        ax.set_xticks([5, 10, 20], ["5%", "10%", "20%"])
        ax.set_yticks([0, 25, 50, 75, 100])
        ax.yaxis.set_major_formatter(PercentFormatter(xmax=100, decimals=0))
        ax.set_ylabel("Both comparisons pass")
        ax.grid(axis="y")
        ax.spines["left"].set_visible(False)
        ax.tick_params(axis="y", length=0)
        for xx, yy in zip(x, y):
            high = yy > 94
            ax.annotate(f"{yy:.2f}%", (xx, yy), xytext=(0, -18 if high else 13),
                        textcoords="offset points", ha="center", va="top" if high else "bottom", fontsize=11,
                        color=color, weight="semibold")
    fig.text(.52, .235, "Injected mean loss-difference shift in each comparison (% of historical zero-change MAE)",
             ha="center", fontsize=11.5)
    fig.text(.045, .159, "Same 0–100% vertical scale. Lines connect three tested shifts; error bars are pointwise Wilson intervals.", fontsize=10.5, color=colors["muted"])
    fig.text(.045, .105, "CP54k pooled4 · marginal-envelope IUT · 8,000 accepted samples per setting · first 40 supported weeks within 46 calendar slots", fontsize=10, color=colors["muted"])
    fig.text(.045, .051, "Fixed historical loss-shape experiment; not real-market power or a guarantee of equal expected loss after support selection.", fontsize=10, color=colors["muted"])
    exports = save_figure(fig, output_root / "docs/figures/claim_detection")
    plt.close(fig)
    return [str(path.relative_to(output_root)) for path in exports]


def build(root: Path, output_root: Path):
    """Validate pinned inputs, render figures, and export exactly plotted rows."""
    from publication.style import COLORS, configure, save_figure

    root, output_root = Path(root).resolve(), Path(output_root).resolve()
    data, sources = _load_inputs(root)
    historical, claims = data["historical"], data["claims"]
    _require(not historical["production_enabled"] and not claims["production_enabled"], "Scope must remain non-production")
    mae_rows = _reviewed_mae_rows(historical, claims)
    claim_rows = _reviewed_claim_rows(claims)
    configure()
    error_exports = _draw_mae(mae_rows, output_root, COLORS, save_figure)
    claim_exports = _draw_claims(claim_rows, output_root, COLORS, save_figure)
    _write_csv(output_root / "publication/tables/forecast_errors.csv", mae_rows)
    _write_csv(output_root / "publication/tables/claim_detection.csv", claim_rows)
    notes = {
        "schema_version": 1,
        "module": "publication/forecast_figures.py",
        "study_snapshot_commit": BASE_COMMIT,
        "sources": sources,
        "new_market_observations": 0,
        "new_simulations": 0,
        "data_license": "Derived from CP36 Coin Metrics data: CC BY-NC 4.0 and inherited source-specific terms. The repository software MIT license does not replace data terms.",
        "figures": [
            {
                "id": "forecast_errors",
                "title_en": "Adding hashrate did not beat zero-change forecasts",
                "title_ja": "ハッシュレート追加モデルは変化ゼロ予測を上回らなかった",
                "exports": error_exports,
                "table": "publication/tables/forecast_errors.csv",
                "plotted_rows": len(mae_rows),
                "primary_source": INPUTS["claims"][0],
                "crosscheck_source": INPUTS["historical"][0],
                "grain": "Three model MAEs for each of three outcomes, all on the same 65 target weeks.",
                "period_start": "2025-07-06",
                "period_end": "2026-11-29",
                "unit": "log_pp (SI dimensionless); not USD",
                "transformations": ["Read saved CP54k historical MAEs without alteration.", "Independently recompute absolute-error means from 65 paired CP54h predictions per market.", "Round labels to 4 decimal places only; bar heights and exported values retain source precision."],
                "caption_en": "M0 has lower mean absolute error than the hashrate-augmented M2 in all three historical series. M2 slightly improves on M1 for A100 but does not beat M0. M1 uses the two-week lags of weekly log changes in the outcome and BTC price; M2 adds the two-week lag of weekly hashrate log change. Bars start at zero; panel vertical scales differ.",
                "caption_ja": "同じ65評価週で、変化ゼロ予測M0の平均絶対誤差は3系列すべてでハッシュレート追加M2より小さい。A100のM2はM1には僅かに勝つがM0には負ける。M1は目的系列とBTC価格の週次対数変化の2週ラグを使い、M2はハッシュレートの週次対数変化の2週ラグを加える。棒の原点はゼロで、パネル間の縦軸尺度は異なる。",
                "alt_en": "Three MAE bar panels: token M0 .0516, M1 .2346, M2 .2462; H100 M0 3.5793, M1 3.6916, M2 3.7277; A100 M0 3.6623, M1 3.7460, M2 3.7286. M0 is lowest in every panel.",
                "limits": ["Fixed-vintage retrospective comparison, not point-in-time data or prospective validation.", "No confidence intervals or formal historical significance are asserted by these bars.", "Token sensitivity series differs from the strict prospective endpoint.", "No cross-market ranking from absolute MAE magnitudes; scales and historical targets differ."],
            },
            {
                "id": "claim_detection",
                "title_en": "Small injected gains can remain difficult to detect",
                "title_ja": "小さな人工的改善は40対応週でも検出しにくい場合がある",
                "exports": claim_exports,
                "table": "publication/tables/claim_detection.csv",
                "plotted_rows": len(claim_rows),
                "primary_source": INPUTS["claims"][0],
                "interpretation_source": INPUTS["interpretation"][0],
                "grain": "One directly counted paired-claim selection frequency per outcome and equal-required shift.",
                "method": "marginal_envelope_iut",
                "scenario": "pooled4",
                "accepted_samples_per_setting": 8000,
                "selected_supported_weeks": 40,
                "candidate_calendar_slots": 46,
                "unit": "plotted rate in percent; probability dimensionless; injected shift in log_pp",
                "transformations": ["Use only primary equal_required_5/10/20 shifts: B and C receive the same percent of each market's fixed historical M0 MAE.", "Multiply saved probabilities and Wilson limits by 100 for display; retain counts, probabilities and source precision in CSV.", "Connect only the three tested settings; no intermediate simulation, model fit or extrapolation."],
                "caption_en": "Both M2-versus-M1 and M2-versus-M0 comparisons must pass. At the 10% injected shift, token/H100/A100 selection rates are 0.5625%, 61.6%, 21.7375%. All panels use 0–100%; error bars are pointwise 95% Wilson Monte Carlo intervals.",
                "caption_ja": "M2対M1とM2対M0の両比較が通る割合を直接集計した人工実験。10%のシフトではtoken/H100/A100が0.5625%/61.6%/21.7375%。縦軸は全パネル0–100%で、誤差棒は点ごとの95% Wilsonモンテカルロ区間。",
                "alt_en": "Synthetic paired-claim selection at 5%, 10%, 20% injected shifts: token 0.30%, 0.56%, 1.56%; H100 13.39%, 61.60%, 99.95%; A100 2.04%, 21.74%, 89.64%, each with Wilson error bars.",
                "limits": ["Not actual market forecasts or a real-market power guarantee.", "Pool centering does not establish zero conditional expected loss after support selection; shift parameters are not certified true risk improvements.", "Wilson intervals are pointwise Monte Carlo uncertainty only, not simultaneous or total uncertainty bands.", "The same simulated draws are reused across shifts and markets; plotted settings are not independent experiments.", "Historical M0 MAE scaling differs from CP54i M1 MAE scaling and from CP54l residual-SD structural signals; no direct power comparison across these constructions.", "The inherited_joint family with C=2B is deliberately excluded."],
            },
        ],
        "variables": [
            {"name": "MAE", "meaning_ja": "平均絶対予測誤差", "definition": "Mean of absolute differences between observed weekly change and forecast on 65 paired weeks", "si_unit": "1", "display_unit": "log_pp", "domain": "nonnegative real", "type": "scalar"},
            {"name": "B", "meaning_ja": "既存モデルに対する追加モデルの損失改善", "definition": "Absolute error of M1 minus absolute error of M2", "si_unit": "1", "display_unit": "log_pp", "domain": "real", "type": "scalar"},
            {"name": "C", "meaning_ja": "変化ゼロ予測に対する追加モデルの損失改善", "definition": "Absolute error of M0 minus absolute error of M2", "si_unit": "1", "display_unit": "log_pp", "domain": "real", "type": "scalar"},
            {"name": "injected shift percent", "meaning_ja": "人工的に加える改善量の尺度", "definition": "5, 10 or 20 percent of fixed historical M0 MAE, added equally to B and C", "si_unit": "1", "display_unit": "%", "domain": "5, 10, 20 only", "type": "scalar"},
            {"name": "both_pass_rate", "meaning_ja": "二条件同時採用の割合", "definition": "Saved joint-success count divided by 8,000 accepted samples", "si_unit": "1", "display_unit": "% after multiplication by 100", "domain": "0 through 1", "type": "probability estimate"},
            {"name": "Wilson95 bounds", "meaning_ja": "点ごとのモンテカルロ区間", "definition": "Saved lower/upper 95% Wilson bounds for a single count, no recalibration", "si_unit": "1", "display_unit": "% after multiplication by 100", "domain": "0 through 1 ordered bounds", "type": "two scalar probability bounds"},
        ],
        "unit_check": "Absolute weekly-change errors and injected shifts share log_pp, a dimensionless log-ratio scale. Counts divided by counts produce dimensionless selection probabilities; only display converts these to percent.",
    }
    destination = output_root / "publication/forecast_figures_notes.json"
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(notes, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return notes


if __name__ == "__main__":
    import argparse
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--output-root", type=Path)
    args = parser.parse_args()
    report = build(args.root, args.output_root or args.root)
    print(json.dumps({"figures": [item["id"] for item in report["figures"]], "tables": [item["table"] for item in report["figures"]]}, indent=2))
