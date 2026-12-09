"""Independent, offline checks of the CP55 publication package.

This module does not import the figure builders or rerun the scientific analyses.
It reads the frozen inputs, recomputes the displayed arithmetic, checks exported
files and inspects links only in the new public entry documents. Passing this
check establishes publication consistency, not a causal or prospective result.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import html
import json
import math
import posixpath
import re
import sys
import xml.etree.ElementTree as ET
from collections import Counter
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path, PurePosixPath
from statistics import NormalDist, fmean
from urllib.parse import unquote, urlsplit

from PIL import Image


ROOT = Path(__file__).resolve().parents[1]
LEVELS = "data/collection_36/aligned_weekly_levels.csv"
EVENTS = "research/event_mix_2027/summary.json"
FORECASTS = "research/forecast_power_2027/result.json"
CLAIMS = "research/forecast_claim_2027/result.json"
ADDENDUM = "research/forecast_claim_2027/interpretation_addendum.json"
NOTICE = "data/collection_36/NOTICE.md"
NUMERIC_INPUTS = {LEVELS, EVENTS, FORECASTS, CLAIMS}
INPUTS = NUMERIC_INPUTS | {ADDENDUM, NOTICE}
FIGURES = ("market_history", "release_windows", "forecast_errors", "claim_detection")
PUBLIC_DOCS = (
    "README.md", "README.ja.md", "publication/FIGURE_GUIDE.md", "docs/REPRODUCING.md",
    "publication/PUBLICATION_AUDIT.md", "docs/checkpoints/55-publication.md"
)
OUTCOMES = ("token_sensitivity_log_pp", "h100_offer_log_pp", "a100_offer_log_pp")
MARKET_UNITS = {
    "token_sensitivity": "index_2024-06-02_100",
    "h100_offer": "USD_per_GPU_hour",
    "a100_offer": "USD_per_GPU_hour",
    "btc_usd": "USD_per_BTC",
    "hashrate_eh_s": "EH_per_second",
}
SVG_NS = "http://www.w3.org/2000/svg"


class Audit:
    def __init__(self) -> None:
        self.errors: list[str] = []
        self.counts: Counter = Counter()

    def require(self, condition: bool, message: str) -> None:
        if not condition:
            self.errors.append(message)

    def close(self, actual, expected, label: str, *, atol: float = 1e-12) -> None:
        a, b = float(actual), float(expected)
        self.require(
            math.isfinite(a) and math.isfinite(b)
            and math.isclose(a, b, rel_tol=1e-12, abs_tol=atol),
            f"{label}: got {actual!r}, expected {expected!r}",
        )

    def run(self, label: str, function, *args) -> None:
        try:
            function(self, *args)
        except (OSError, ValueError, TypeError, KeyError, IndexError, ArithmeticError, ET.ParseError) as exc:
            self.errors.append(f"{label}: {type(exc).__name__}: {exc}")


def read_json(root: Path, relative: str):
    return json.loads((root / relative).read_text(encoding="utf-8"))


def read_csv(root: Path, relative: str) -> list[dict[str, str]]:
    with (root / relative).open(encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream)
        if not reader.fieldnames or len(set(reader.fieldnames)) != len(reader.fieldnames):
            raise ValueError(f"{relative}: missing or duplicate CSV column names")
        rows = list(reader)
    if any(None in row or None in row.values() for row in rows):
        raise ValueError(f"{relative}: row width does not match CSV header")
    return rows


def index_rows(audit: Audit, rows, fields, label: str) -> dict:
    result = {}
    for row in rows:
        key = tuple(row[field] for field in fields)
        audit.require(key not in result, f"{label}: duplicate key {key}")
        result[key] = row
    return result


def repo_path(value: str) -> str:
    if not isinstance(value, str) or not value or "\\" in value:
        raise ValueError(f"invalid repository path: {value!r}")
    path = PurePosixPath(value)
    if path.is_absolute() or ".." in path.parts or str(path) != value:
        raise ValueError(f"noncanonical repository path: {value!r}")
    return value


def check_hash(audit: Audit, root: Path, row: dict, *, git_blob: bool = False) -> None:
    relative = repo_path(row["path"])
    resolved = (root / relative).resolve()
    if not resolved.is_relative_to(root.resolve()):
        raise ValueError(f"file escapes repository: {relative}")
    raw = resolved.read_bytes()
    audit.require(len(raw) == row["bytes"], f"{relative}: byte length changed")
    audit.require(hashlib.sha256(raw).hexdigest() == row["sha256"],
                  f"{relative}: SHA-256 changed")
    if git_blob:
        digest = hashlib.sha1(f"blob {len(raw)}\0".encode("ascii") + raw).hexdigest()
        audit.require(digest == row["git_blob"], f"{relative}: Git blob pin changed")
    audit.counts["hashed_files"] += 1


def verify_manifests(audit: Audit, root: Path) -> None:
    specification = read_json(root, "publication/inputs.json")
    manifest = read_json(root, "publication/manifest.json")
    audit.require(specification["schema_version"] == 1, "unsupported input schema")
    audit.require(manifest["schema_version"] == 1, "unsupported publication schema")
    snapshot = specification["source_snapshot"]
    audit.require(bool(re.fullmatch(r"[0-9a-f]{40}", snapshot)), "invalid source snapshot")
    audit.require(manifest["source_snapshot"] == snapshot, "source snapshots differ")
    expected = index_rows(audit, specification["inputs"], ("path",), "input pins")
    recorded = index_rows(audit, manifest["inputs"], ("path",), "manifest inputs")
    audit.require({key[0] for key in expected} == INPUTS,
                  "input specification must contain four numerical and two support files")
    audit.require(set(recorded) == set(expected), "manifest input membership differs")
    for key, row in expected.items():
        role = "numeric" if key[0] in NUMERIC_INPUTS else "interpretation_or_rights"
        audit.require(row.get("role") == role, f"{key[0]}: incorrect input role")
        if key in recorded:
            for field in ("git_blob", "sha256", "bytes"):
                audit.require(recorded[key][field] == row[field],
                              f"{key[0]}: manifest {field} differs from input pin")
        check_hash(audit, root, row, git_blob=True)
    audit.counts["input_pins"] = len(expected)
    check_hash(audit, root, manifest["input_specification"])
    audit.require(manifest["input_specification"]["path"] == "publication/inputs.json",
                  "manifest references the wrong input specification")
    artifacts = index_rows(audit, manifest["artifacts"], ("path",), "artifacts")
    required = {f"docs/figures/{name}.{extension}" for name in FIGURES
                for extension in ("svg", "png")}
    required |= {f"publication/tables/{name}.csv" for name in FIGURES}
    required |= {"publication/market_figures_notes.json", "publication/forecast_figures_notes.json"}
    audit.require(required <= {key[0] for key in artifacts}, "manifest omits required exports")
    generators = index_rows(audit, manifest["generators"], ("path",), "generators")
    audit.require(("publication/verify.py",) in generators,
                  "manifest must pin publication/verify.py")
    audit.require(not set(artifacts).intersection(generators),
                  "generator and artifact paths overlap")
    for row in (*manifest["artifacts"], *manifest["generators"]):
        check_hash(audit, root, row)
    figures = index_rows(audit, manifest["figures"], ("id",), "figure metadata")
    audit.require({key[0] for key in figures} == set(FIGURES), "figure metadata is incomplete")
    for name in FIGURES:
        metadata = figures[(name,)]
        audit.require(metadata["table"] == f"publication/tables/{name}.csv",
                      f"{name}: metadata points to another table")
        paths = metadata.get("artifacts", metadata.get("exports", []))
        audit.require(set(paths) == {f"docs/figures/{name}.svg", f"docs/figures/{name}.png"},
                      f"{name}: metadata export paths differ")
        row_count = len(read_csv(root, metadata["table"]))
        audit.require(metadata.get("table_rows", metadata.get("plotted_rows")) == row_count,
                      f"{name}: metadata table row count differs")


def verify_market(audit: Audit, root: Path) -> None:
    source = read_csv(root, LEVELS)
    rows = read_csv(root, "publication/tables/market_history.csv")
    indexed = index_rows(audit, rows, ("series", "week_ending"), "market table")
    dates = [date.fromisoformat(row["week_ending"]) for row in source]
    audit.require(len(source) == 131 and len(set(dates)) == 131,
                  "market source must contain 131 unique weekly slots")
    audit.require(all(right - left == timedelta(days=7) for left, right in zip(dates, dates[1:])),
                  "market source calendar is not contiguous and increasing")
    expected_keys = {(series, row["week_ending"]) for series in MARKET_UNITS for row in source}
    audit.require(set(indexed) == expected_keys, "market table does not preserve all five calendars")
    audit.require(len(rows) == len(source) * len(MARKET_UNITS), "market row count differs")
    blank_count = segment_count = 0
    for series, unit in MARKET_UNITS.items():
        segment = 0
        prior_regime = None
        for original in source:
            key = series, original["week_ending"]
            row = indexed[key]
            value = original[series]
            if series in ("h100_offer", "a100_offer"):
                regime = original[series.replace("_offer", "_regime")]
            else:
                regime = "historical_catalogue" if series == "token_sensitivity" else "coinmetrics_frozen_vintage"
            audit.require(row["unit"] == unit, f"{key}: wrong measurement unit")
            audit.require(row["source_regime"] == regime, f"{key}: source regime changed")
            if value == "":
                audit.require(row["value"] == "", f"{key}: a missing value was filled")
                audit.require(row["segment_id"] == "", f"{key}: missing observation has a line segment")
                prior_regime = None
                blank_count += 1
                continue
            audit.require(Decimal(row["value"]) == Decimal(value), f"{key}: frozen level changed")
            audit.require(Decimal(row["value"]).is_finite(), f"{key}: nonfinite level")
            if prior_regime is None or regime != prior_regime:
                segment += 1
                segment_count += 1
            audit.require(row["segment_id"] == f"{series}:{segment:02d}",
                          f"{key}: line segment bridges a gap or source change")
            prior_regime = regime
    audit.counts.update(market_rows=len(rows), missing_values=blank_count, market_segments=segment_count)


def verify_release(audit: Audit, root: Path) -> None:
    primary = read_json(root, EVENTS)["primary"]
    summaries = [row for row in primary["primary_summaries"]
                 if row["scope"] == "all" and row["date_shift"] == 0 and row["horizon"] == 4
                 and row["subset"] == "paired_net" and row["group"] in ("open_only", "closed_only")]
    source = index_rows(audit, summaries, ("model", "group"), "paired event source")
    support = {row["group"]: row["paired"] for row in primary["groups"]}
    audit.require((support["open_only"], support["closed_only"]) == (20, 23),
                  "release figure support differs from the frozen 20/23 contract")
    rows = read_csv(root, "publication/tables/release_windows.csv")
    table = index_rows(audit, rows, ("model", "contrast", "component"), "release table")
    models = {key[0] for key in source}
    audit.require(models == {"A100 SXM4", "H100 SXM"}, "release GPU model membership changed")
    contrasts = {"paired_post": "", "paired_post_minus_pre": "net_"}
    components = ("total", "within", "mix")
    expected_keys = {(model, contrast, component) for model in models
                     for contrast in contrasts for component in components}
    audit.require(len(rows) == 12 and set(table) == expected_keys, "release table must contain 12 contrasts")
    for model in models:
        opened, closed = source[(model, "open_only")], source[(model, "closed_only")]
        for group, summary in (("open_only", opened), ("closed_only", closed)):
            audit.require(summary["n"] == support[group], f"{model}/{group}: unmatched source support")
        for contrast, prefix in contrasts.items():
            for component in components:
                key = model, contrast, component
                row = table[key]
                left = Decimal(str(opened["metrics"][prefix + component]["mean"]))
                right = Decimal(str(closed["metrics"][prefix + component]["mean"]))
                for field, expected in (("open_group_mean", left), ("closed_group_mean", right),
                                        ("difference_pp", left - right)):
                    audit.require(Decimal(row[field]) == expected, f"{key}/{field}: paired mean mismatch")
                audit.require((int(row["n_open"]), int(row["n_closed"])) == (opened["n"], closed["n"]),
                              f"{key}: post and net use different support")
                audit.require((row["date_shift"], row["horizon"], row["source_subset"]) == ("0", "4", "paired_net"),
                              f"{key}: incorrect event-window selection")
            for field in ("difference_pp", "open_group_mean", "closed_group_mean"):
                values = [Decimal(table[(model, contrast, part)][field]) for part in components]
                # Stored input means are rounded to eight decimal places.
                audit.require(abs(values[0] - values[1] - values[2]) <= Decimal("0.00000002"),
                              f"{model}/{contrast}/{field}: total is not within plus mix")
    audit.counts["release_rows"] = len(rows)


def verify_forecasts(audit: Audit, root: Path) -> None:
    frozen = read_json(root, FORECASTS)
    predictions = frozen["predictions"]
    indexed = index_rows(audit, predictions, ("outcome", "target"), "frozen predictions")
    audit.require(len(predictions) == 195 and len(indexed) == 195, "expected 195 unique saved predictions")
    rows = read_csv(root, "publication/tables/forecast_errors.csv")
    table = index_rows(audit, rows, ("outcome", "model"), "forecast table")
    expected_keys = {(outcome, model) for outcome in OUTCOMES for model in ("M0", "M1", "M2")}
    audit.require(len(rows) == 9 and set(table) == expected_keys, "forecast table must contain nine MAEs")
    historical = index_rows(audit, read_json(root, CLAIMS)["historical"], ("outcome",), "CP54k historical")
    common_dates = None
    for outcome in OUTCOMES:
        sample = sorted((row for row in predictions if row["outcome"] == outcome), key=lambda row: row["target"])
        targets = [row["target"] for row in sample]
        audit.require(len(sample) == 65, f"{outcome}: expected 65 predictions")
        if common_dates is None:
            common_dates = targets
        audit.require(targets == common_dates, f"{outcome}: outcomes use different target weeks")
        audit.require((targets[0], targets[-1]) == (frozen["first_test"], frozen["last_test"]),
                      f"{outcome}: evaluation period differs from source")
        for prediction in sample:
            cutoff = date.fromisoformat(prediction["target"]) - timedelta(days=14)
            audit.require(date.fromisoformat(prediction["train_end"]) <= cutoff,
                          f"{outcome}/{prediction['target']}: training extends beyond lag-2 cutoff")
            audit.require(date.fromisoformat(prediction["feature_week"]) == cutoff,
                          f"{outcome}/{prediction['target']}: feature date is not lag 2")
            audit.require(prediction["train_n"] >= frozen["first_train_n"], "training support below first eligible sample")
            audit.close(prediction["zero"], 0, "M0 must be a zero-change prediction")
        for model, field, stored in (("M0", "zero", "zero_mae"), ("M1", "baseline", "btc_mae"), ("M2", "hash", "hash_mae")):
            row = table[(outcome, model)]
            mae = fmean(abs(float(point["actual"]) - float(point[field])) for point in sample)
            audit.close(row["mae"], mae, f"{outcome}/{model}: independently recomputed MAE")
            audit.close(historical[(outcome,)][stored], mae, f"{outcome}/{model}: CP54k historical crosscheck")
            audit.require(row["display_value"] == f"{mae:.4f}", f"{outcome}/{model}: rounded label mismatch")
            audit.require((row["unit"], row["si_unit"]) == ("log_pp", "1"), f"{outcome}/{model}: wrong units")
            audit.require(int(row["evaluation_weeks"]) == len(sample), f"{outcome}/{model}: wrong evaluation count")
            audit.require((row["first_target"], row["last_target"]) == (targets[0], targets[-1]), "forecast table period mismatch")
            audit.require(int(row["minimum_eligible_training_rows"]) == frozen["first_train_n"], "forecast minimum training count mismatch")
            audit.require(row["training_cutoff"] == "target_minus_2_weeks", "forecast cutoff label mismatch")
            audit.require(row["scope"] == "fixed_vintage_retrospective_descriptive", "forecast scope overstates evidence")
            audit.require(row["source_path"] == CLAIMS, "forecast source reference changed")
    audit.counts.update(forecast_rows=len(rows), saved_predictions=len(predictions))


def wilson95(count: int, total: int) -> tuple[float, float]:
    z = NormalDist().inv_cdf(0.975)
    p = count / total
    denominator = 1 + z * z / total
    center = (p + z * z / (2 * total)) / denominator
    radius = z * math.sqrt(p * (1 - p) / total + z * z / (4 * total * total)) / denominator
    return max(0.0, center - radius), min(1.0, center + radius)


def verify_claims(audit: Audit, root: Path) -> None:
    source = read_json(root, CLAIMS)
    validation = [row for row in source["validation"] if row["scenario"] == "pooled4"]
    audit.require(len(validation) == 1, "claim source must have one pooled4 validation")
    scenario = validation[0]
    selected = [row for row in scenario["methods"] if row["id"] == "marginal_envelope_iut"]
    audit.require(len(selected) == 1, "claim source must have one marginal-envelope IUT")
    powers = {row["id"]: row for row in selected[0]["power"]}
    scales = dict(zip(source["outcomes"], source["zero_mae_scale"], strict=True))
    rows = read_csv(root, "publication/tables/claim_detection.csv")
    table = index_rows(audit, rows, ("outcome", "shift_id"), "claim table")
    shifts = ("equal_required_5", "equal_required_10", "equal_required_20")
    audit.require(len(rows) == 9 and set(table) == {(outcome, shift) for outcome in OUTCOMES for shift in shifts},
                  "claim table must contain only the nine equal-required settings")
    for shift in shifts:
        power = powers[shift]
        claims = index_rows(audit, power["claims"], ("outcome",), f"{shift} claims")
        for outcome in OUTCOMES:
            row, claim = table[(outcome, shift)], claims[(outcome,)]
            label = f"{outcome}/{shift}"
            count, total = claim["count"], claim["n"]
            audit.require(isinstance(count, int) and isinstance(total, int) and 0 <= count <= total and total > 0,
                          f"{label}: invalid direct claim count")
            audit.require(total == scenario["accepted"], f"{label}: inconsistent accepted simulation count")
            audit.require((int(row["both_pass_count"]), int(row["accepted_samples"])) == (count, total),
                          f"{label}: joint counts differ from saved claims")
            low, high = wilson95(count, total)
            for source_field, csv_field, calculated in (("rate", "both_pass_rate", count / total),
                                                       ("lo", "wilson95_low", low), ("hi", "wilson95_high", high)):
                audit.close(claim[source_field], calculated, f"{label}: source {source_field}")
                audit.close(row[csv_field], calculated, f"{label}: table {csv_field}")
            for field, value in (("plot_rate_percent", count / total), ("plot_low_percent", low), ("plot_high_percent", high)):
                audit.close(row[field], 100 * value, f"{label}: percent conversion")
            audit.require(power["b_percent"] == power["c_percent"], f"{label}: unequal injected shifts")
            for component in ("b", "c"):
                audit.close(row[f"{component}_shift_percent_of_historical_m0_mae"], power[f"{component}_percent"],
                            f"{label}: {component} shift percent")
                audit.close(row[f"injected_{component}_shift_log_pp"], scales[outcome] * power[f"{component}_percent"] / 100,
                            f"{label}: {component} injected log-pp shift")
            audit.close(row["historical_m0_mae_log_pp"], scales[outcome], f"{label}: scale")
            audit.require((row["method"], row["scenario"], row["source_path"]) == ("marginal_envelope_iut", "pooled4", CLAIMS),
                          f"{label}: wrong selected source setting")
            audit.require((int(row["selected_supported_weeks"]), int(row["candidate_calendar_slots"])) == (40, 46),
                          f"{label}: design support differs from the frozen contract")
            audit.require(row["scope"] == "synthetic_fixed_shape_location_shift_conditional_selection"
                          and row["interval_scope"] == "pointwise_monte_carlo_only", f"{label}: scope labels overstate evidence")
    samples = [row for row in source["audit_samples"] if row["scenario"] == "pooled4"]
    audit.require(bool(samples), "claim source lacks pooled4 audit samples")
    for sample in samples:
        times = sample["times"]
        audit.require(len(times) == 40 and len(set(times)) == 40 and times == sorted(times)
                      and all(isinstance(t, int) and 0 <= t < 46 for t in times),
                      "saved claim sample conflicts with 40 supported / 46 candidate slots")
    audit.counts["claim_rows"] = len(rows)


def local_tag(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def verify_figures(audit: Audit, root: Path) -> None:
    manifest = read_json(root, "publication/manifest.json")
    metadata = {row["id"]: row for row in manifest["figures"]}
    dpi = float(manifest["runtime"]["png_dpi"])
    for name in FIGURES:
        path = root / f"docs/figures/{name}.svg"
        raw = path.read_bytes()
        lowered = raw.lower()
        audit.require(b"<!entity" not in lowered and b"<?xml-stylesheet" not in lowered,
                      f"{name}: SVG contains an entity or external stylesheet")
        # Matplotlib's standard external SVG 1.1 declaration is harmless here:
        # ElementTree does not fetch its DTD. Reject any internal DTD subset.
        declarations = re.findall(rb"<!doctype[^>]*>", lowered, re.DOTALL)
        audit.require(all(b"[" not in item for item in declarations), f"{name}: SVG has an internal DTD subset")
        if b"<!entity" in lowered or any(b"[" in item for item in declarations):
            continue
        svg = ET.fromstring(raw)
        audit.require(svg.tag == f"{{{SVG_NS}}}svg", f"{name}: invalid SVG root")
        identifiers = [node.attrib["id"] for node in svg.iter() if "id" in node.attrib]
        audit.require(len(set(identifiers)) == len(identifiers), f"{name}: duplicate SVG ids")
        identifier_set = set(identifiers)
        text_nodes = []
        font_sizes = []
        for node in svg.iter():
            tag = local_tag(node.tag).lower()
            audit.require(tag not in {"script", "foreignobject", "iframe", "object", "embed", "animate", "set"},
                          f"{name}: active SVG element {tag}")
            for key, value in node.attrib.items():
                attr = local_tag(key).lower()
                audit.require(not attr.startswith("on"), f"{name}: SVG event handler")
                if attr == "href":
                    audit.require(value.startswith("#") and value[1:] in identifier_set,
                                  f"{name}: external or broken SVG reference")
                for target in re.findall(r"url\(\s*['\"]?([^)'\"]+)['\"]?\s*\)", value, re.I):
                    target = target.strip()
                    audit.require(target.startswith("#") and target[1:] in identifier_set,
                                  f"{name}: external or broken SVG style reference")
                audit.require("@import" not in value.lower() and "expression(" not in value.lower(),
                              f"{name}: active SVG style")
            if tag == "style":
                style = "".join(node.itertext()).lower()
                audit.require("@import" not in style and "url(" not in style and "expression(" not in style,
                              f"{name}: external or active SVG stylesheet")
            if tag == "text":
                text_nodes.append("".join(node.itertext()).strip())
                size = re.search(r"font-size:\s*([0-9.]+)px", node.attrib.get("style", ""))
                audit.require(size is not None, f"{name}: text lacks an explicit font size")
                if size:
                    font_sizes.append(float(size.group(1)))
        audit.require(len(text_nodes) >= 15, f"{name}: missing searchable native SVG labels")
        audit.require(metadata[name]["title_en"] in text_nodes, f"{name}: visible title differs from metadata")
        audit.require(bool(font_sizes) and min(font_sizes) >= 9, f"{name}: SVG labels fall below the 9-unit minimum")
        viewbox = [float(value) for value in svg.attrib["viewBox"].split()]
        audit.require(len(viewbox) == 4 and viewbox[2] > 0 and viewbox[3] > 0, f"{name}: invalid SVG viewBox")
        png_path = path.with_suffix(".png")
        with Image.open(png_path) as raster:
            audit.require(raster.format == "PNG", f"{name}: raster is not PNG")
            width, height = raster.size
            audit.require(width >= 1600 and height >= 700, f"{name}: PNG is below the 1600 x 700 legibility minimum")
            audit.require(abs(width - viewbox[2] * dpi / 72) <= 2
                          and abs(height - viewbox[3] * dpi / 72) <= 2,
                          f"{name}: PNG and SVG dimensions do not match declared DPI")
            raster.verify()
        audit.counts["svg_files"] += 1
        audit.counts["png_files"] += 1
        audit.counts["native_text_labels"] += len(text_nodes)


def without_code(markdown: str, *, inline: bool = True) -> str:
    markdown = re.sub(r"(?ms)^\s*(`{3,}|~{3,})[^\n]*\n.*?^\s*\1\s*$", "", markdown)
    return re.sub(r"`+[^`\n]*`+", "", markdown) if inline else markdown


def heading_ids(markdown: str) -> set[str]:
    counts: Counter = Counter()
    anchors = set(re.findall(r"\b(?:id|name)=[\"']([^\"']+)[\"']", markdown))
    for line in without_code(markdown, inline=False).splitlines():
        match = re.match(r"^ {0,3}#{1,6}\s+(.+?)\s*#*\s*$", line)
        if not match:
            continue
        label = re.sub(r"<[^>]*>", "", html.unescape(match.group(1))).lower()
        label = re.sub(r"[^\w\- ]", "", label).replace(" ", "-")
        number = counts[label]
        counts[label] += 1
        anchors.add(f"{label}-{number}" if number else label)
    return anchors


def check_link(audit: Audit, root: Path, document: str, target: str, inventory: set[str] | None,
               *, image: bool = False, alt: str = "") -> None:
    target = html.unescape(target.strip())
    parsed = urlsplit(target)
    if image:
        audit.require(bool(alt.strip()), f"{document}: image has no descriptive alt text")
        audit.counts["image_alts"] += 1
    if parsed.scheme or parsed.netloc:
        audit.require(parsed.scheme in {"http", "https"} and bool(parsed.hostname)
                      and parsed.username is None and not re.search(r"\s", target),
                      f"{document}: invalid external URL {target!r}")
        audit.counts["external_url_syntax"] += 1
        return
    if not parsed.path:
        relative = document
    else:
        decoded = unquote(parsed.path)
        relative = posixpath.normpath(posixpath.join(posixpath.dirname(document), decoded))
        repo_path(relative)
    local = root / relative
    exists = local.exists()
    if not exists and inventory is not None:
        exists = relative in inventory or any(item.startswith(relative.rstrip("/") + "/") for item in inventory)
        if exists:
            audit.counts["inventory_only_links"] += 1
    audit.require(exists, f"{document}: missing local target {target!r}")
    if image:
        audit.require(local.is_file(), f"{document}: publication image must be available locally: {relative}")
    if parsed.fragment and local.is_file() and local.suffix.lower() == ".md":
        audit.require(unquote(parsed.fragment) in heading_ids(local.read_text(encoding="utf-8")),
                      f"{document}: unknown local heading {target!r}")
        audit.counts["heading_links"] += 1
    audit.counts["local_links"] += 1


def verify_links(audit: Audit, root: Path, inventory: set[str] | None) -> None:
    # Deliberately scoped to this publication package; legacy-document links are outside this check.
    inline = re.compile(r"(!?)\[([^\]\n]*(?:\[[^\]\n]*\][^\]\n]*)*)\]\(\s*(<[^>]+>|[^\s)]+)(?:\s+\"[^\"]*\")?\s*\)")
    for relative in PUBLIC_DOCS:
        markdown = without_code((root / relative).read_text(encoding="utf-8"))
        definitions = dict(re.findall(r"(?m)^ {0,3}\[([^\]]+)\]:\s*<?([^\s>]+)>?", markdown))
        for match in inline.finditer(markdown):
            marker, label, target = match.groups()
            check_link(audit, root, relative, target.strip("<>"), inventory, image=bool(marker), alt=label)
        for marker, label, reference in re.findall(r"(!?)\[([^\]\n]+)\]\[([^\]\n]*)\]", markdown):
            reference = reference or label
            audit.require(reference in definitions, f"{relative}: undefined link reference {reference!r}")
            if reference in definitions:
                check_link(audit, root, relative, definitions[reference], inventory, image=bool(marker), alt=label)
        for target in definitions.values():
            check_link(audit, root, relative, target, inventory)
        for image_tag in re.findall(r"<img\b[^>]*>", markdown, re.I):
            attributes = dict(re.findall(r"(\w+)\s*=\s*[\"']([^\"']*)[\"']", image_tag))
            audit.require("src" in attributes, f"{relative}: HTML image has no source")
            if "src" in attributes:
                check_link(audit, root, relative, attributes["src"], inventory, image=True, alt=attributes.get("alt", ""))
        for target in re.findall(r"<(https?://[^>\s]+)>", markdown):
            check_link(audit, root, relative, target, inventory)
        audit.counts["documents"] += 1
    citation = (root / "CITATION.cff").read_text(encoding="utf-8")
    urls = re.findall(r"(?m)^(?:repository-code|repository|url|license-url):\s*[\"']?([^\s\"']+)[\"']?\s*$", citation)
    audit.require(len(urls) >= 2, "CITATION.cff must provide repository and project URLs")
    for target in urls:
        audit.require(urlsplit(target).scheme in {"http", "https"}, "CITATION.cff contains a non-HTTP URL")
        check_link(audit, root, "CITATION.cff", target, inventory)
    audit.counts["documents"] += 1


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--link-inventory", type=Path, help="JSON list of verified repository paths, for a partial checkout only")
    args = parser.parse_args(argv)
    inventory = None
    if args.link_inventory:
        entries = json.loads(args.link_inventory.read_text(encoding="utf-8"))
        if not isinstance(entries, list) or not all(isinstance(entry, str) for entry in entries):
            parser.error("--link-inventory must contain a JSON list of repository path strings")
        inventory = {repo_path(entry) for entry in entries}
    audit = Audit()
    for label, function in (("manifests", verify_manifests), ("market", verify_market),
                            ("release", verify_release), ("forecasts", verify_forecasts),
                            ("claims", verify_claims), ("figures", verify_figures)):
        audit.run(label, function, ROOT)
    audit.run("links", verify_links, ROOT, inventory)
    if audit.errors:
        print(f"FAIL publication verification: {len(audit.errors)} issue(s)", file=sys.stderr)
        for error in audit.errors[:40]:
            print(f"- {error}", file=sys.stderr)
        if len(audit.errors) > 40:
            print(f"- {len(audit.errors) - 40} further issues omitted", file=sys.stderr)
        return 1
    counts = audit.counts
    print(f"PASS publication consistency: {counts['input_pins']} input pins; {counts['hashed_files']} file hashes")
    print(f"Tables: {counts['market_rows']} market rows ({counts['missing_values']} blanks, {counts['market_segments']} segments); "
          f"{counts['release_rows']} paired contrasts; {counts['forecast_rows']} MAEs from {counts['saved_predictions']} predictions; "
          f"{counts['claim_rows']} direct-count selection rates and Wilson intervals")
    print(f"Figures: {counts['svg_files']} safe SVGs with visible titles and {counts['native_text_labels']} native labels; "
          f"{counts['png_files']} dimension-checked PNGs")
    print(f"Links: {counts['documents']} public documents; {counts['local_links']} local targets; "
          f"{counts['image_alts']} image alts; {counts['external_url_syntax']} external URLs checked for syntax only")
    if inventory is not None:
        print(f"Partial-checkout mode: {counts['inventory_only_links']} local targets verified only against supplied inventory")
    print("Scope: arithmetic, provenance bytes, export structure and public-document links; "
          "no network, new simulations, causal validation or prospective forecasting validation. "
          "Visual review remains necessary for clipping and presentation quality.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
