# Collection 22 — final source research and unresolved questions

As of 2026-12-06 JST. Parent: f08da337bf805a4bd9043e021126a9c95044b343 (CP21).
Read [the Japanese final research report](../../reports/final_research_ja.md).

This checkpoint updates information availability, corrects measurement claims, and records what remains unresolved and why. It does not add a new causal estimate or merge unlike indices.

## Results and corrections

- External Token Price Index acquired through the anonymous GET requests used by its public frontend: 50 snapshots, 172 published event rows, 30 current members. Only 30 snapshots from 2026-05-15 onward have formal weekly cadence. Current arithmetic reproduces to the published four-decimal precision. Historical memberships, retrospective notes, corrections and effective dates remain under review. The target June–October 2024 period is absent.
- CP19 is reinterpreted as a rented-machine **offer-price proxy**, not independently verified transaction prices. Source implementation averages stratum medians with count weights, then averages across calendar days; it is not a pooled transaction median. Historical deployed exporter versions remain unverified. Numeric frozen files retain original names for provenance.
- CP21 GetDeploying short-lag interpretations are suspended: old weekly rows are Monday captures, later rows are within-week aggregates, not Sunday spot closes. The transition week is kept distinct. GPU Economy reconstruction uses a source-defined ISO week-end catalog state, still not a tariff-effective timestamp.
- Quality-adjustment research and the latest Zhu data bundle were found and acquired. The ZIP's internal hashes pass, but it does not contain the Makefile, estimation source or environment lock needed for the advertised standalone full reproduction. Separate public code supports a partial capability fit, not a verified rerun of the revised price-index chain.
- CP20 developer count corrected from 15 to 14.
- CP21 baseline group medians, overlapping-event counts and common-quarter contrast were recomputed from frozen outputs. All 81 selected reconstructed-H100 five-week cohort windows contain later registered events; the saved token contrast reverses sign under core classification or a one-day date shift.

## Contents

- source_register.csv: exact source roles, checked scope and limitations.
- unresolved_issues.csv: 12 explicit open questions, reasons, required evidence and closure criteria.
- project_audit.json / audit_project.py: reproducible checks of the frozen project results and timing-regime counts.
- tpi_audit.json / tpi_computed_checks.json / collect_public_tpi.py: acquisition receipts, current arithmetic and historical adoption issues.
- gpu_source_audit.json: archive/source-code receipts, statistical definition and bounded daily availability checks.
- quality_source_audit.json: package manifests, executable inventory and partial public reproduction scope.
- verify_external_evidence.py: optional recheck of the local, separately stored source caches.
- manifest.json: hashes of the checkpoint deliverables.

## Reproduce within the supported scope

Python 3.11+ standard library; no GPU or model inference. The project audit is offline:

~~~bash
python3 data/collection_22/audit_project.py
~~~

To recheck the already acquired external caches:

~~~bash
python3 data/collection_22/collect_public_tpi.py --out /workspace/ai-compute-collection/token_final_probe_20261206 --verify-only
python3 data/collection_22/verify_external_evidence.py --cache-root /workspace/ai-compute-collection
~~~

The optional TPI collector contacts only publicly exposed anonymous endpoints; use a cache outside the public repository. A changed frontend, query cap, schema or conflicting price stops the script. The published history endpoint is dynamic: future acquisitions need not match this checkpoint's hashes.

## Rights and limits

Original project code is MIT. TPI data are marked CC BY-NC 4.0 by their publisher; original TPI rows are not redistributed here. Huang and Zhu author-created data have their stated CC BY 4.0 terms, and original code their stated MIT terms; rights in third-party inputs remain separate. Only audit metadata and our findings are included in CP22; source bodies and downloaded bundles remain in the collection cache. No private host or machine identifiers are published.

PASS for file hashes, cadence or arithmetic does not establish historical accuracy, market representativeness, correct exposure timing or causal identification. The research's main unresolved estimand is the causal response of comparable prices to model releases; a missing effect estimate is not an estimate of zero.
