# CP43 — bounded v2.0 research delivery

[Japanese research manuscript](../../reports/final_research_v2_0_ja.md) (not peer reviewed). [Dashboard](dashboard.html) is self-contained offline HTML: open locally in a browser (GitHub's file view may show source rather than execute). 131 aligned weekly levels and 292 searchable event profiles; separate price, quantity and BTC units. GPU lines disconnect at missing dates and source-regime changes. CSV index panel is a set of defined series, not a scalar index mixing units. CP39–42 provide the candidate/event DB, descriptive comparisons, regional context and identification gates. Python 3.12 stdlib builder and independent verifier; Node 22+ optional syntax check of the dashboard script, required by prior CP37. Existing NumPy/Matplotlib pins still required for full historical verification. Run from repo root:
```sh
python data/collection_43/build_v2.py --check
python data/collection_43/verify_v2.py
python -m src.research verify --historical --numerical
python -m src.research reproduce
```
Manifest hashes inputs and generated outputs. No raw EIA workbook/Mittal provider panel in repository; CP41 optional cache verification. Coin Metrics Community Data and BTC-derived outputs retain CC BY-NC 4.0. Other inputs retain original terms. No deployment to public website, no main merge, no claim of causal individual model ranking. This completes the bounded research package, not every aspirational identification goal.
