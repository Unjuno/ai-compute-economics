"""Shared, deterministic styles for publication figures (Matplotlib 3.10.8)."""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

COLORS = {
    "ink": "#172D3A",
    "muted": "#52616B",
    "paper": "#FFFFFF",
    "grid": "#D9DFE3",
    "light": "#F2F5F6",
    "teal": "#007F86",
    "blue": "#256DAB",
    "rust": "#BC563D",
    "gold": "#AB7A19",
    "m0": "#172D3A",
    "m1": "#007F86",
    "m2": "#BC563D",
    "token": "#007F86",
    "h100": "#256DAB",
    "a100": "#BC563D",
}


def configure():
    """Use bundled DejaVu fonts and suppress nondeterministic SVG identifiers."""
    matplotlib.rcParams.update({
        "font.family": "DejaVu Sans",
        "font.size": 11,
        "axes.titlesize": 16,
        "axes.titleweight": "semibold",
        "axes.labelsize": 11,
        "axes.labelcolor": COLORS["ink"],
        "axes.edgecolor": COLORS["grid"],
        "axes.linewidth": .8,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.facecolor": COLORS["paper"],
        "figure.facecolor": COLORS["paper"],
        "savefig.facecolor": COLORS["paper"],
        "text.color": COLORS["ink"],
        "xtick.color": COLORS["muted"],
        "ytick.color": COLORS["muted"],
        "xtick.labelsize": 10,
        "ytick.labelsize": 10,
        "legend.fontsize": 10,
        "legend.frameon": False,
        "grid.color": COLORS["grid"],
        "grid.linewidth": .6,
        "grid.alpha": .7,
        "axes.axisbelow": True,
        "axes.unicode_minus": False,
        "lines.linewidth": 2,
        "svg.fonttype": "none",
        "svg.hashsalt": "ai-compute-economics-cp55-publication-v1",
        "path.simplify": False,
        "savefig.dpi": 170,
    })


def save_figure(fig, outbase):
    """Save matching vector and raster exports without dates or host metadata."""
    path = Path(outbase)
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path.with_suffix(".svg"), bbox_inches="tight", metadata={
        "Date": None,
        "Creator": "ai-compute-economics publication builder",
        "Description": "Frozen-source figure; data, transformations and terms are documented in publication/FIGURE_GUIDE.md.",
    })
    fig.savefig(path.with_suffix(".png"), bbox_inches="tight", dpi=170, metadata={
        "Software": "ai-compute-economics publication builder; Matplotlib 3.10.8",
    })
    return [path.with_suffix(".svg"), path.with_suffix(".png")]
