# Legacy v0.3 reproducible descriptive analysis

For CP23–24 and future frozen research, use the [research control plane](../research/README.md). This directory retains the original generation pipeline; the final sentence below refers only to that legacy analysis.

[full.py](full.py) processes the full retrieved archives and writes exclusions,
coverage, event comparisons, and sensitivities to [full_results](full_results).
[report.py](report.py) builds the narrative reports. [render.py](render.py) draws figures
only from output CSVs.

~~~bash
python -m analysis.full
python -m analysis.report
python -m analysis.render
~~~

Statistics use Python's standard library; plotting uses the pinned optional dependency.
See [methods](../docs/methodology.md) for the variable table, units, calculation
derivation, and limits of before/after comparisons.

The original pilot remains in [pilot.py](pilot.py), [results](results), and
[data/pilot](../data/pilot). Its five-event seed is frozen separately so later event
additions cannot silently change it. All 112 GPU rows and 16 selected token changes
were subsequently reconciled against original data. The selected examples are not
used to estimate marketwide repricing.

No causal effect, untreated counterfactual, p-value, quality adjustment, or profit
estimate is produced.
