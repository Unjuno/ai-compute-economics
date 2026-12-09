# Checkpoint54k: claim-specific retrospective forecast evaluation

Design precommitted at93140055b0ea8d4df6372c16722fdbd813948268. [Report](../../research/forecast_claim_2027/README.md), [complete conditional proofs](../../research/forecast_claim_2027/THEORY.md), [design](../../research/forecast_claim_2027/design.json), [result](../../research/forecast_claim_2027/result.json).

24,000calibration plus64,000validation accepted samples; three market claims each require M2 improvement against both M1 and M0. All8 least-favourable null orientations included. Normal IUT fails64/72 conditional cells; marginal-envelope IUT, six-max envelope and frozenCP54j envelope each pass72/72 under the predeclared pointwiseWilsonupper6% rule. No general strongFWER certification. No historical market showsM2 superiority toboth baselines. New observations/production forecasts/causal estimates0; prior frozen data and registry unchanged.

Replay: `node research/forecast_claim_2027/analyze.mjs --check`; independent check: `node research/forecast_claim_2027/verify.mjs`. Final published-head verification is linked from the integrated closeout and GitHub Actions; a historical commit's CI success is not proof about later commits.
