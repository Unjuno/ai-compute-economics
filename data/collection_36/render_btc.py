"""Render CP36 scientific figures from the frozen numerical outputs.

Run with Python, NumPy 2.3.5 and Matplotlib 3.10.8. No network access,
interpolation or estimation occurs here. Figure metadata omit wall-clock time.
"""
from __future__ import annotations

import csv
import hashlib
import json
import platform
from datetime import date, timedelta
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.ticker import FuncFormatter


HERE = Path(__file__).resolve().parent
COLORS = {"btc": "#E18210", "h100": "#2875B9", "a100": "#138A80",
          "token": "#7248AC", "raw": "#B08BCC", "ink": "#263449"}
EXPECTED_VERSIONS = {"matplotlib": "3.10.8", "numpy": "2.3.5"}


def read_csv(name: str) -> list[dict[str, str]]:
    with (HERE / name).open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def fingerprint(path: Path) -> dict[str, object]:
    payload = path.read_bytes()
    return {"file": path.name, "bytes": len(payload),
            "sha256": hashlib.sha256(payload).hexdigest()}


def segments(rows: list[dict[str, str]], value: str,
             regime: str | None = None):
    """Keep gaps and changes of GPU source regime disconnected."""
    xs, ys = [], []
    previous_date, previous_regime = None, None
    for row in rows:
        current_date = date.fromisoformat(row["week_ending"])
        current_regime = row.get(regime, "") if regime else "single_source"
        present = bool(row[value]) and (not regime or bool(current_regime))
        contiguous = (previous_date is not None
                      and current_date - previous_date == timedelta(days=7)
                      and current_regime == previous_regime)
        if not present or (xs and not contiguous):
            if xs:
                yield xs, ys
            xs, ys = [], []
        if present:
            xs.append(current_date)
            ys.append(float(row[value]))
        previous_date = current_date if present else None
        previous_regime = current_regime if present else None
    if xs:
        yield xs, ys


def draw_series(ax, rows, value, label, color, regime=None, **kwargs):
    for index, (xs, ys) in enumerate(segments(rows, value, regime)):
        ax.plot(xs, ys, label=label if index == 0 else None,
                color=color, linewidth=1.9, **kwargs)


def style_axes(ax):
    ax.set_axisbelow(True)
    ax.grid(axis="y", color="#DDE2E9", linewidth=0.7)
    ax.spines[["top", "right"]].set_visible(False)
    ax.spines[["left", "bottom"]].set_color("#B9C2CD")
    ax.tick_params(colors=COLORS["ink"], labelsize=10)


def save(fig, name):
    fig.savefig(HERE / name, dpi=180, facecolor="white",
                metadata={"Software": "ai-compute-economics CP36 renderer"})
    plt.close(fig)


def context_figure(rows):
    fig, axs = plt.subplots(2, 2, figsize=(12.8, 10.2), sharex=True)
    fig.subplots_adjust(left=0.09, right=0.975, bottom=0.16,
                        top=0.86, hspace=0.34, wspace=0.23)
    fig.suptitle("BTC mining and AI prices on the same calendar",
                 x=0.09, y=0.965, ha="left", fontsize=19, fontweight="bold")
    fig.text(0.09, 0.921, "131 weekly labels  |  2 June 2024 to 29 November 2026  |  UTC weeks",
             fontsize=11.5, color="#536276")
    specifications = [
        (axs[0, 0], "A  Bitcoin network hashrate", "EH/s"),
        (axs[0, 1], "B  Bitcoin market price", "USD / BTC"),
        (axs[1, 0], "C  Token price indices", "Index (2 June 2024 = 100)"),
        (axs[1, 1], "D  GPU rental offer prices", "USD / GPU-hour"),
    ]
    for ax, title, unit in specifications:
        style_axes(ax)
        ax.set_title(title, loc="left", fontsize=13, pad=13, fontweight="bold")
        ax.set_ylabel(unit, fontsize=11, labelpad=10)
        ax.xaxis.set_major_locator(mdates.MonthLocator(interval=6))
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %Y"))
        ax.margins(x=0.02)
    draw_series(axs[0, 0], rows, "hashrate_eh_s", "7-day mean", COLORS["btc"])
    draw_series(axs[0, 1], rows, "btc_usd", "Mean of daily closes", COLORS["btc"])
    axs[0, 0].yaxis.set_major_formatter(FuncFormatter(lambda value, _: f"{value:,.0f}"))
    axs[0, 1].yaxis.set_major_formatter(FuncFormatter(lambda value, _: f"{value:,.0f}"))
    draw_series(axs[1, 0], rows, "token_raw", "Raw first-parent index", COLORS["raw"], linestyle="--")
    draw_series(axs[1, 0], rows, "token_sensitivity", "Scope / fix / timing sensitivity", COLORS["token"])
    draw_series(axs[1, 1], rows, "h100_offer", "H100 SXM", COLORS["h100"], "h100_regime")
    draw_series(axs[1, 1], rows, "a100_offer", "A100 SXM4", COLORS["a100"], "a100_regime")
    for ax in axs.flat:
        ax.legend(loc="best", frameon=False, fontsize=10)
    for ax in axs[1]:
        ax.set_xlabel("Week ending Sunday (UTC)", fontsize=11, labelpad=10)
    fig.text(0.09, 0.087, "BTC: Coin Metrics Community Data (CC BY-NC 4.0). AI series: frozen research sources.",
             fontsize=10.5, color="#536276")
    fig.text(0.09, 0.057, "GPU lines stop at missing weeks and source changes. Offer prices are proxies, not paid transaction prices.",
             fontsize=10.5, color="#536276")
    fig.text(0.09, 0.027, "Shared time trends do not establish a causal relationship or convert ASIC hashrate into AI compute capacity.",
             fontsize=10.5, color="#536276")
    save(fig, "btc_context.png")


def coefficient_figure(rows):
    primary = {row["outcome"]: row for row in rows if row["primary"] == "True"}
    names = [("token_sensitivity", "Token price index\n(sensitivity)", "token"),
             ("h100_offer", "H100 SXM\noffer price", "h100"),
             ("a100_offer", "A100 SXM4\noffer price", "a100")]
    if set(primary) != {name[0] for name in names}:
        raise ValueError("Expected exactly three primary regression coefficients")
    if {row["n"] for row in primary.values()} != {"121"}:
        raise ValueError("CP36 coefficient figure expects the fixed 121-week common sample")
    fig, ax = plt.subplots(figsize=(12.8, 6.8))
    fig.subplots_adjust(left=0.2, right=0.70, bottom=0.26, top=0.77)
    fig.suptitle("Conditional association with a 10% hashrate increase",
                 x=0.06, y=0.955, ha="left", fontsize=18, fontweight="bold")
    fig.text(0.06, 0.895, "Weekly changes  |  Same 121 weeks  |  23 June 2024 to 29 November 2026",
             fontsize=11.5, color="#536276")
    style_axes(ax)
    ax.grid(False)
    ax.grid(axis="x", color="#DDE2E9", linewidth=0.7)
    ax.axvline(0, color="#6B7788", linewidth=1.2)
    ax.set_xlim(-4.8, 1.8)
    ax.set_ylim(-0.6, 2.6)
    ax.set_yticks([2, 1, 0], [x[1] for x in names], fontsize=12)
    ax.tick_params(axis="y", length=0, pad=16)
    ax.set_xlabel("Fitted change in price (%)", fontsize=12, labelpad=12)
    fig.text(0.745, 0.785, "Estimate [nominal 95% interval]", fontsize=11,
             fontweight="bold", color=COLORS["ink"])
    for (name, _, color), y in zip(names, [2, 1, 0]):
        row = primary[name]
        center = float(row["hash_plus10pct_fitted_pct"])
        low = float(row["hash_plus10pct_ci95_lower_pct"])
        high = float(row["hash_plus10pct_ci95_upper_pct"])
        ax.errorbar(center, y, xerr=[[center - low], [high - center]],
                    fmt="o", markersize=9, color=COLORS[color],
                    capsize=6, elinewidth=2.2, capthick=1.8)
        ypos = fig.transFigure.inverted().transform(ax.transData.transform((0, y)))[1]
        fig.text(0.745, ypos, f"{center:+.2f}%  [{low:+.2f}%, {high:+.2f}%]",
                 va="center", fontsize=11.5, color=COLORS[color])
    fig.text(0.06, 0.155, "Controls: BTC price change and own prior-week change; GPU models also include a source-regime intercept.",
             fontsize=10.5, color="#536276")
    fig.text(0.06, 0.108, "Intervals: HAC with a 4-calendar-week Bartlett kernel, transformed from log changes; no multiplicity adjustment.",
             fontsize=10.5, color="#536276")
    fig.text(0.06, 0.061, "Conditional association, not causal. Nominal intervals exclude measurement and selection uncertainty.",
             fontsize=11, color=COLORS["ink"])
    save(fig, "btc_coefficients.png")


def main():
    actual = {"matplotlib": matplotlib.__version__, "numpy": np.__version__}
    if actual != EXPECTED_VERSIONS:
        raise RuntimeError(f"Deterministic figure runtime requires {EXPECTED_VERSIONS}; found {actual}")
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 11,
                         "text.color": COLORS["ink"], "axes.labelcolor": COLORS["ink"],
                         "axes.titlecolor": COLORS["ink"], "axes.unicode_minus": True,
                         "savefig.bbox": None, "path.simplify": False})
    context_figure(read_csv("aligned_weekly_levels.csv"))
    coefficient_figure(read_csv("regressions.csv"))
    manifest = {
        "checkpoint": 36,
        "renderer": "render_btc.py",
        "input_hashes": {name: fingerprint(HERE / name)["sha256"] for name in
                         ["aligned_weekly_levels.csv", "regressions.csv"]},
        "outputs": [fingerprint(HERE / name) for name in
                    ["btc_context.png", "btc_coefficients.png"]],
        "runtime": {"python": platform.python_version(), **actual,
                    "backend": "Agg", "font": "DejaVu Sans", "dpi": 180},
        "figure_notes": [
            "Context figure uses 131 Sunday labels; GPU source-regime and calendar gaps remain disconnected.",
            "Coefficient figure uses three prespecified primary contemporaneous models on 121 common weeks.",
            "Nominal 95% HAC intervals are transformed into percentage price changes; not causal effects or forecasts.",
            "Coin Metrics source data are licensed CC BY-NC 4.0; see source_receipt.json and CP36 README.",
        ],
    }
    (HERE / "figure_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print("CP36: rendered two figures and figure_manifest.json")


if __name__ == "__main__":
    main()
