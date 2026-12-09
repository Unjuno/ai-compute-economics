"""Public figures from immutable CP36 levels and CP54f release-window summaries.

This module displays existing results. It neither refits models nor infers new
effects. Importing it does not generate artifacts or modify source files.
"""
from __future__ import annotations

import csv
import hashlib
import json
from datetime import datetime, timedelta
from decimal import Decimal
from pathlib import Path

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
from matplotlib.ticker import FuncFormatter, MaxNLocator
import numpy as np

from publication.style import COLORS, configure, save_figure


SOURCE_PINS = {
    "data/collection_36/aligned_weekly_levels.csv": "c108c6e2eecb2d47a1b1c8699cd3c8cc8741d638",
    "research/event_mix_2027/summary.json": "4fb6665e004f5d1538997378b0127ad80789ec76",
}
BASE_COMMIT = "921323d420c3eec4e300b6a27ad139e8153295ef"


def _read_pinned(root: Path, relative: str) -> bytes:
    data = (root / relative).read_bytes()
    blob = hashlib.sha1(b"blob " + str(len(data)).encode("ascii") + b"\0" + data).hexdigest()
    if blob != SOURCE_PINS[relative]:
        raise ValueError(f"Publication input pin mismatch: {relative}")
    return data


def _write_csv(path: Path, fields: list[str], rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def _clean_axes(ax) -> None:
    ax.grid(axis="y", color=COLORS["grid"], linewidth=0.7, alpha=0.8)
    ax.set_axisbelow(True)
    ax.spines[["top", "right"]].set_visible(False)
    ax.tick_params(axis="both", labelsize=10.5)


def _history(root: Path, output_root: Path, raw: bytes) -> dict:
    rows = list(csv.DictReader(raw.decode("utf-8").splitlines()))
    dates = [datetime.strptime(r["week_ending"], "%Y-%m-%d") for r in rows]
    if len(rows) != 131 or dates[0].isoformat()[:10] != "2024-06-02" or dates[-1].isoformat()[:10] != "2026-11-29":
        raise ValueError("Unexpected CP36 publication calendar")
    if any((b - a).days != 7 for a, b in zip(dates, dates[1:])):
        raise ValueError("CP36 calendar is not consecutive weekly slots")
    specs = [
        ("token_sensitivity", "index_2024-06-02_100", None, "historical_catalogue"),
        ("h100_offer", "USD_per_GPU_hour", "h100_regime", None),
        ("a100_offer", "USD_per_GPU_hour", "a100_regime", None),
        ("btc_usd", "USD_per_BTC", None, "coinmetrics_frozen_vintage"),
        ("hashrate_eh_s", "EH_per_second", None, "coinmetrics_frozen_vintage"),
    ]
    tidy, segments, counts, missing = [], {}, {}, {}
    for column, unit, regime_column, constant_regime in specs:
        segment = 0
        previous_regime = None
        segment_rows = []
        count = 0
        missing_dates = []
        for row in rows:
            value = row[column]
            regime = row[regime_column] if regime_column else constant_regime
            if value == "":
                segment_id = ""
                previous_regime = None
                missing_dates.append(row["week_ending"])
            else:
                if not regime:
                    raise ValueError("Observed price has no source regime")
                if not np.isfinite(float(value)) or float(value) <= 0:
                    raise ValueError("Nonpositive or nonfinite level")
                if regime != previous_regime:
                    segment += 1
                segment_id = f"{column}:{segment:02d}"
                previous_regime = regime
                count += 1
            tidy.append({"week_ending": row["week_ending"], "series": column,
                         "value": value, "unit": unit, "source_regime": regime or "",
                         "segment_id": segment_id})
            segment_rows.append(segment_id)
        segments[column] = segment_rows
        counts[column] = count
        missing[column] = missing_dates
    if counts != {"token_sensitivity": 131, "h100_offer": 127, "a100_offer": 127,
                  "btc_usd": 131, "hashrate_eh_s": 131}:
        raise ValueError("Unexpected published support")
    _write_csv(output_root / "publication/tables/market_history.csv",
               ["week_ending", "series", "value", "unit", "source_regime", "segment_id"], tidy)

    values = {key: np.array([float(row[key]) if row[key] else np.nan for row in rows]) for key, *_ in specs}
    fig, axes = plt.subplots(2, 2, figsize=(14, 9.5))
    fig.subplots_adjust(left=0.085, right=0.96, bottom=0.17, top=0.83, hspace=0.52, wspace=0.25)
    fig.suptitle("AI compute prices and Bitcoin network context", x=0.085, y=0.97,
                 ha="left", fontsize=22, fontweight="bold", color=COLORS["ink"])
    fig.text(0.085, 0.927, "131 study weeks  |  2 Jun 2024–29 Nov 2026  |  Sunday UTC labels  |  Frozen historical vintage",
             fontsize=11.5, color=COLORS["muted"])
    titles = ["A  Token catalogue sensitivity index", "B  GPU rented-offer price proxies",
              "C  Bitcoin price", "D  Estimated Bitcoin network hashrate"]
    for ax, title in zip(axes.flat, titles):
        _clean_axes(ax)
        ax.set_title(title, loc="left", fontsize=14, fontweight="bold", pad=14)
        ax.set_xlim(dates[0] - timedelta(days=7), dates[-1] + timedelta(days=21))
        ax.xaxis.set_major_locator(mdates.MonthLocator(bymonth=[1, 7]))
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %Y"))
        ax.yaxis.set_major_locator(MaxNLocator(nbins=5))

    ax = axes[0, 0]
    ax.plot(dates, values["token_sensitivity"], color=COLORS["token"], linewidth=2.6)
    ax.scatter(dates[-1], values["token_sensitivity"][-1], s=24, color=COLORS["token"], zorder=4)
    ax.annotate(f"{values['token_sensitivity'][-1]:.2f}", (dates[-1], values["token_sensitivity"][-1]),
                xytext=(-6, 10), textcoords="offset points", ha="right", fontsize=11,
                fontweight="bold", color=COLORS["token"])
    ax.axhline(100, color=COLORS["muted"], linestyle=(0, (2, 3)), linewidth=1, alpha=0.65)
    ax.set_ylabel("Index; 2 Jun 2024 = 100", fontsize=11)
    # A line chart may focus on the observed index range; the labelled axis is explicit.
    ax.set_ylim(80, 103)

    ax = axes[0, 1]
    exporter_start = min(date for date, row in zip(dates, rows) if row["h100_regime"] == "vastai-exporter:8622")
    ax.axvspan(exporter_start, dates[-1] + timedelta(days=21), color=COLORS["light"], alpha=0.7)
    for column, color in [("h100_offer", COLORS["h100"]), ("a100_offer", COLORS["a100"])]:
        # Plot each contiguous source segment separately. A missing row or a regime
        # boundary ends the segment; even neighbouring regimes are never connected.
        segment_ids = [s for s in dict.fromkeys(segments[column]) if s]
        for segment_id in segment_ids:
            indices = [i for i, s in enumerate(segments[column]) if s == segment_id]
            regime = rows[indices[0]][column.split("_")[0] + "_regime"]
            linestyle = "-" if regime == "backfill" else (0, (4, 2))
            ax.plot([dates[i] for i in indices], values[column][indices], color=color,
                    linewidth=2.25, linestyle=linestyle)
    ax.axvline(exporter_start, color=COLORS["muted"], linewidth=0.8, linestyle=(0, (2, 3)))
    ax.text(exporter_start + timedelta(days=10), 0.98, "Exporter source", transform=ax.get_xaxis_transform(),
            va="top", fontsize=9.5, color=COLORS["muted"])
    ax.set_ylim(bottom=0)
    ax.set_ylabel("USD / GPU-hour", fontsize=11)
    ax.legend(handles=[Line2D([0], [0], color=COLORS["h100"], lw=2.5, label="H100 SXM"),
                       Line2D([0], [0], color=COLORS["a100"], lw=2.5, label="A100 SXM4")],
              loc="upper left", frameon=False, fontsize=10)

    ax = axes[1, 0]
    ax.plot(dates, values["btc_usd"], color=COLORS["gold"], linewidth=2.2)
    ax.set_ylabel("USD / BTC; weekly mean", fontsize=11)
    ax.yaxis.set_major_formatter(FuncFormatter(lambda x, _: f"{x:,.0f}"))
    ax.set_ylim(bottom=0)

    ax = axes[1, 1]
    ax.plot(dates, values["hashrate_eh_s"], color=COLORS["blue"], linewidth=2.2)
    ax.set_ylabel("EH/s; weekly mean", fontsize=11)
    ax.yaxis.set_major_formatter(FuncFormatter(lambda x, _: f"{x:,.0f}"))
    ax.set_ylim(bottom=0)
    fig.text(0.085, 0.095, "GPU: solid = backfill; dashed = exporter. Missing weeks and source changes remain disconnected.",
             fontsize=10, color=COLORS["ink"])
    fig.text(0.085, 0.067, "Token: historical catalogue sensitivity, not a constant-quality or strict prospective endpoint. Separate units; no pooled price index.",
             fontsize=9.4, color=COLORS["muted"])
    fig.text(0.085, 0.039, "Source: frozen CP36. Coin Metrics Community Data: CC BY-NC 4.0; AI inputs retain their original source terms.",
             fontsize=9.4, color=COLORS["muted"])
    save_figure(fig, output_root / "docs/figures/market_history")
    plt.close(fig)

    return {
        "id": "market_history", "title_en": "AI compute prices and Bitcoin network context",
        "title_ja": "AI計算資源価格とBitcoinネットワークの履歴",
        "artifacts": ["docs/figures/market_history.svg", "docs/figures/market_history.png"],
        "table": "publication/tables/market_history.csv", "table_rows": len(tidy),
        "source": "data/collection_36/aligned_weekly_levels.csv", "calendar_rows": len(rows),
        "first_week": rows[0]["week_ending"], "last_week": rows[-1]["week_ending"],
        "nonmissing": counts, "missing_weeks": missing,
        "transformation_en": "Select five frozen aligned level columns, parse numeric values for plotting, retain all 131 calendar slots and blank observations. Plot contiguous GPU source segments separately. No rebase, interpolation, smoothing, source splice or new estimation.",
        "caption_en": "Native measurement units on four panels. Token index is historical catalogue sensitivity; GPU rented-offer proxies are not a constant-composition price index. BTC price is the mean of seven daily closes and hashrate is the mean of daily network estimates. Solid GPU paths are backfill, dashed paths exporter; missing weeks and source changes are unconnected.",
        "caption_ja": "4面を固有の単位で表示。tokenは過去カタログの感度指数、GPUは貸出中オファーの提示価格代理値であり固定構成指数ではない。BTC価格は7日間の日次終値平均、ハッシュレートは日次推計値平均。GPU実線はbackfill、破線はexporterで、欠測と取得方式境界を接続しない。",
        "decisive_values": {"token_start": rows[0]["token_sensitivity"], "token_end": rows[-1]["token_sensitivity"],
                             "h100_last": rows[-1]["h100_offer"], "a100_last": rows[-1]["a100_offer"],
                             "hashrate_first_eh_s": rows[0]["hashrate_eh_s"], "hashrate_last_eh_s": rows[-1]["hashrate_eh_s"],
                             "exporter_start": exporter_start.strftime("%Y-%m-%d")},
        "limits": ["No causal relationship follows from aligned levels.",
                   "Historical fixed vintage does not establish contemporaneous public availability.",
                   "Weekly BTC/GPU means and token Sunday catalogues are not synchronous effective prices.",
                   "The token axis is explicitly displayed from 80 to 103; other panel levels start at 0."]
    }


def _release(root: Path, output_root: Path, raw: bytes) -> dict:
    summary = json.loads(raw)
    primary = summary["primary"]
    selected = [row for row in primary["primary_summaries"]
                if row["scope"] == "all" and row["date_shift"] == 0 and row["horizon"] == 4
                and row["subset"] == "paired_net" and row["group"] in ["open_only", "closed_only"]]
    if len(selected) != 4 or primary["paired_pre_post_weeks"] != 97:
        raise ValueError("Expected matched primary CP54f summary rows")
    table = []
    values = {}
    for model in ["A100 SXM4", "H100 SXM"]:
        groups = {row["group"]: row for row in selected if row["model"] == model}
        if groups["open_only"]["n"] != 20 or groups["closed_only"]["n"] != 23:
            raise ValueError("Expected identical20/23 matched anchors")
        values[model] = {}
        for contrast, prefix in [("paired_post", ""), ("paired_post_minus_pre", "net_")]:
            values[model][contrast] = {}
            for component in ["total", "within", "mix"]:
                key = prefix + component
                open_mean = groups["open_only"]["metrics"][key]["mean"]
                closed_mean = groups["closed_only"]["metrics"][key]["mean"]
                difference = Decimal(str(open_mean)) - Decimal(str(closed_mean))
                table.append({"model": model, "contrast": contrast, "component": component,
                              "difference_pp": str(difference), "open_group_mean": str(open_mean),
                              "closed_group_mean": str(closed_mean), "n_open": 20, "n_closed": 23,
                              "date_shift": 0, "horizon": 4, "source_subset": "paired_net"})
                values[model][contrast][component] = float(difference)
            component_values = values[model][contrast]
            if abs(component_values["total"] - component_values["within"] - component_values["mix"]) > 3e-8:
                raise ValueError("Published rounded additive decomposition does not reconcile")
        original = next(row for row in primary["primary_contrasts"] if row["subset"] == "paired_net" and row["model"] == model)
        for component in ["total", "within", "mix"]:
            if abs(values[model]["paired_post_minus_pre"][component] - original[f"net_{component}_mean_difference"]) > 2e-8:
                raise ValueError("Stored contrast and group means differ")
        if not (values[model]["paired_post"]["total"] < 0 < values[model]["paired_post_minus_pre"]["total"]):
            raise ValueError("Expected published total-contrast sign reversal")
    _write_csv(output_root / "publication/tables/release_windows.csv",
               ["model", "contrast", "component", "difference_pp", "open_group_mean", "closed_group_mean",
                "n_open", "n_closed", "date_shift", "horizon", "source_subset"], table)

    fig, axes = plt.subplots(1, 2, figsize=(14, 7.4), sharex=True, sharey=True)
    fig.subplots_adjust(left=0.14, right=0.97, bottom=0.25, top=0.72, wspace=0.26)
    fig.suptitle("The pre-period comparison reverses the mean total-price contrast",
                 x=0.06, y=0.96, ha="left", fontsize=19, fontweight="bold", color=COLORS["ink"])
    fig.text(0.06, 0.913, "Open-only minus closed-only registered anchor weeks  |  Identical paired support for both comparisons",
             fontsize=11.1, color=COLORS["muted"])
    fig.legend(handles=[Patch(facecolor=COLORS["teal"], label="Post only, matched anchors"),
                        Patch(facecolor=COLORS["rust"], label="Post minus preceding period")],
               loc="upper center", bbox_to_anchor=(0.54, 0.875), ncol=2, frameon=False, fontsize=11)
    components = ["total", "within", "mix"]
    ypos = np.arange(3)
    for ax, model in zip(axes, ["A100 SXM4", "H100 SXM"]):
        ax.set_title(model, loc="left", fontsize=16, fontweight="bold", pad=16)
        ax.set_axisbelow(True)
        ax.grid(axis="x", color=COLORS["grid"], linewidth=0.7, alpha=0.85)
        ax.spines[["top", "right", "left"]].set_visible(False)
        ax.tick_params(axis="y", length=0, labelsize=11.5)
        ax.tick_params(axis="x", labelsize=10.5)
        ax.axvline(0, color=COLORS["ink"], linewidth=1)
        for contrast, offset, color in [("paired_post", -0.17, COLORS["teal"]),
                                         ("paired_post_minus_pre", 0.17, COLORS["rust"])]:
            numbers = [values[model][contrast][key] for key in components]
            ax.barh(ypos + offset, numbers, height=0.28, color=color)
            for y, value in zip(ypos + offset, numbers):
                ax.text(value + (0.09 if value >= 0 else -0.09), y, f"{value:+.3f}",
                        va="center", ha="left" if value >= 0 else "right", fontsize=10.5,
                        color=COLORS["ink"], fontweight="bold")
        ax.set_yticks(ypos, ["Total\nchange", "Within-state\nprice", "Rental-state\nmix"])
        ax.set_xlim(-3.2, 5.45)
        ax.set_xticks([-3, -1, 0, 1, 3, 5])
        ax.set_xlabel("Open − closed mean difference (percentage points)", fontsize=10.5, labelpad=13)
    axes[0].invert_yaxis()
    fig.text(0.06, 0.145, "Both comparisons: 20 open-only and 23 closed-only anchor weeks. Post = anchor link + next 4; pre = preceding 5 links.",
             fontsize=9.7, color=COLORS["ink"])
    fig.text(0.06, 0.108, "Two-state composite offered-price proxy; different from rented-offer prices in the history figure. Components sum to total.",
             fontsize=9.7, color=COLORS["muted"])
    fig.text(0.06, 0.071, "Source: frozen CP54f. Overlapping descriptive windows; no causal effect or uncertainty interval is estimated.",
             fontsize=9.7, color=COLORS["muted"])
    save_figure(fig, output_root / "docs/figures/release_windows")
    plt.close(fig)
    return {
        "id": "release_windows", "title_en": "The pre-period comparison reverses the mean total-price contrast",
        "title_ja": "同じ対応標本でも、事前期間を考慮すると総価格の平均差の符号が逆転する",
        "artifacts": ["docs/figures/release_windows.svg", "docs/figures/release_windows.png"],
        "table": "publication/tables/release_windows.csv", "table_rows": len(table),
        "source": "research/event_mix_2027/summary.json", "source_subset": "primary.primary_summaries: all, shift0, H4, paired_net",
        "support": {"open_only": 20, "closed_only": 23, "all_paired_groups": 97,
                    "all_post_anchors": 112, "post_anchors_with_other_event_overlap": 112},
        "values_pp": values,
        "transformation_en": "For each GPU and component, subtract closed_only mean from open_only mean within the same paired_net summary rows. Read total/within/mix as matched-anchor post values and net_total/net_within/net_mix as matched post-minus-pre values. Decimal subtraction retains stored decimal precision; no inference or fitting.",
        "caption_en": "Mean open-only minus closed-only difference on identical 20/23 matched anchor weeks. Post contains the anchor-week link plus 4 following links; pre contains the immediately preceding 5. Total and two additive components are shown. All 112 post windows contain other registered clusters. No causal interpretation, independent-event count or uncertainty interval is implied.",
        "caption_ja": "open_only群とclosed_only群の平均差を、同一の前後対応標本20/23週で比較。事後はアンカー週リンクと続く4リンク、事前は直前5リンク。総変化と状態内価格・貸出状態構成の加法的寄与を示す。全112事後窓に他の登録クラスタが重なるため、因果効果や独立イベント数と解釈しない。区間推定は行わない。",
        "limits": ["Group labels are the pre-existing broad registry classification, not proof of exact access start dates.",
                   "This composite proxy differs from the rented-offer level displayed in market_history.",
                   "Within-state prices can still change fine datacenter or bundle composition.",
                   "Matched windows overlap and are not independent shocks; this is not difference-in-differences.",
                   "The public figure uses the fixed primary H4/shift0 contrast, not a selected significant sensitivity.",
                   "Differences derived from 8-decimal stored means may differ from unrounded contrast outputs by <=2e-8 pp."]
    }


def build(root: Path, output_root: Path) -> dict:
    """Write two SVG/PNG figures, exact plotted CSV tables and provenance notes."""
    root, output_root = Path(root).resolve(), Path(output_root).resolve()
    configure()
    sources = {path: _read_pinned(root, path) for path in SOURCE_PINS}
    figure_notes = [_history(root, output_root, sources["data/collection_36/aligned_weekly_levels.csv"]),
                    _release(root, output_root, sources["research/event_mix_2027/summary.json"])]
    notes = {"schema_version": 1, "scope": "PUBLICATION_DISPLAY_OF_EXISTING_FROZEN_RESULTS",
             "base_commit": BASE_COMMIT,
             "sources": [{"path": path, "git_blob": SOURCE_PINS[path], "sha256": hashlib.sha256(data).hexdigest()}
                         for path, data in sources.items()],
             "figures": figure_notes,
             "license": {"software": "MIT; repository LICENSE", "btc_data_and_adaptations": "Coin Metrics Community Data, CC BY-NC4.0; data/collection_36/NOTICE.md", "ai_inputs": "Original source-specific terms remain; no relicense under software MIT."},
             "checks": {"input_blob_pins": 2, "consecutive_calendar_slots": 131,
                        "plotted_level_rows_including_missing": 655, "paired_contrast_rows": 12,
                        "gpu_source_segments_separated": True, "matched_anchor_counts_verified": True,
                        "rounded_additive_components_reconciled": True, "new_estimates": False}}
    notes_path = output_root / "publication/market_figures_notes.json"
    notes_path.parent.mkdir(parents=True, exist_ok=True)
    notes_path.write_text(json.dumps(notes, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return notes


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--outdir", type=Path)
    args = parser.parse_args()
    repository_root = Path(__file__).resolve().parents[1]
    result = build(repository_root, args.outdir or repository_root)
    print(f"Built {len(result['figures'])} frozen market figures and their source tables")
