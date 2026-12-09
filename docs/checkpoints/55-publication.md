# CP55 — Public research presentation

Date: 2026-12-09 JST. Source research snapshot: `921323d420c3eec4e300b6a27ad139e8153295ef`.

## Purpose and scope

Make the completed bounded retrospective research readable and reproducible from the public repository's entry page. This is a presentation and verification checkpoint. It does not introduce new market observations, model fits, simulations, forecasts, causal estimates or a promotion of the frozen-data registry.

This checkpoint was first delivered on the research branch and is now integrated into `main` through [PR #1](https://github.com/Unjuno/ai-compute-economics/pull/1), merge commit `a67201570ca0eebd13471844a21f125b5906de6e`. Integration followed the user's instruction to complete the current public package. A merge commit preserves both the existing main changes and the frozen checkpoint ancestry; no history was rewritten. The [research change policy](../../research/README.md) remains unchanged.

## Deliverables

| Deliverable | Purpose |
|---|---|
| [English README](../../README.md) and [Japanese README](../../README.ja.md) | Research question, four figures, supported conclusions, evidence limits and reproduction |
| [Four figure pairs](../figures) | Scalable SVG and PNG previews with units, support and captions |
| [Four CSV tables](../../publication/tables) | Exact plotted values, missing rows, counts and interval bounds |
| [Figure guide](../../publication/FIGURE_GUIDE.md) | Source-to-display transformation, variable definitions, uncertainty and rights |
| [Reproduction guide](../REPRODUCING.md) | Figure-only, frozen research, supplemental and legacy verification paths |
| [Source pins](../../publication/inputs.json) and [manifest](../../publication/manifest.json) | Six immutable input records, runtime, code hashes and output hashes |
| [Independent verifier](../../publication/verify.py) | Numerical correspondence, support, artifact structure and local links |
| [Citation metadata](../../CITATION.cff) | Known author identity and commit-specific citation without an invented DOI |
| [Publication audit](../../publication/PUBLICATION_AUDIT.md) | Baseline repository state, rights boundaries and integration limitations |

The prior chronological root README remains available at the source commit. Existing historical files and supplemental numerical results are preserved.

## Acceptance contract

**H — Falsifiable expectation.** With the recorded source snapshot and pinned Python 3.12 plotting stack, the four public figures and their data/provenance products regenerate exactly and represent the specified stored results.

**T — Minimum verification.** An isolated rebuild compares 15 generated files. A separate verifier checks 655 market series-week rows, 12 matched release contrasts, nine historical MAEs reconstructed from 195 saved prediction rows, and nine directly counted joint-claim rates with Wilson bounds. It also checks input/output/code hashes, SVG/PNG structure, and publication links. Run all existing legacy and frozen-research CI checks on the actual publication commit. No sequential sampling or new experiment is used here.

**D — Decision.** PASS requires every declared check to succeed. Any numerical, hash, image-structure or required-link mismatch is FAIL. A pending or failed CI run is not a completion certificate. Final observed CI must identify its exact commit; an earlier CP54l green run is insufficient.

**C — Failure alternatives.** A wrong proxy can look like a price index; missing weeks can be mistaken for zeros; unmatched samples can change the group comparison; marginal counts can be mistaken for joint claims; synthetic shifts can be mistaken for actual risk improvements. Explicit captions and independent calculations guard those boundaries. A runtime/font change may alter rendering bytes without changing numerical values and must be investigated separately.

**U — Uncertainty.** Source selection, timing, composition and causal identification limits remain. Figure 4 carries existing pointwise Monte Carlo intervals only. No new empirical uncertainty intervals, combined uncertainty estimate or universal coverage factor is claimed. Finite-decimal release component reconciliation allows the documented source-rounding difference of up to 0.00000002 percentage points.

## Commands and environment

```sh
python -m publication.build --check
python -m publication.verify
```

Python 3.12, Matplotlib 3.10.8, NumPy 2.3.5, Pillow 13.0.0, FreeType 2.6.1, Agg, bundled DejaVu Sans, CPU binary64. The full analysis CI also uses Node.js 22. The new `publication` CI job is separate from `reproduce` and `frozen-research`, preserving the existing analysis gates. See [requirements](../../requirements-analysis.txt) and [workflow](../../.github/workflows/ci.yml).

## Scientific completion boundary

The public figures retain the existing conclusions: release-group contrasts are definition- and window-sensitive; historical M2 does not beat both M1 and M0; synthetic selection frequencies do not certify real-market power or error control. The scheduled pilot, pre-issued real predictions and future outcomes remain pending in the [completion record](../../research/forecast_completion_2027.json). Their status is not changed by publication work.
