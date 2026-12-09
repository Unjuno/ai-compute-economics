# Public research package audit — CP55

Audit date: 2026-12-09 JST. Baseline: research commit `921323d420c3eec4e300b6a27ad139e8153295ef`. This document records a read-only publication audit; it is not a new statistical study or a legal clearance.

## Integration update

After this baseline audit, [PR #1](https://github.com/Unjuno/ai-compute-economics/pull/1) was merged into `main` at commit `a67201570ca0eebd13471844a21f125b5906de6e`. Its parents retain the then-current main `d4b0daf4a2ce8d48d6054e0efb5b255b34bd0db3` and verified research head `7810b791473827e66f431003041067645459594b`. The public package is now available from the default repository entry point. The earlier branch heads, draft state and divergence below are historical audit observations, not the current integration state.

## Repository and review state at baseline

The repository is public and its default branch is `main`. At inspection, main was `d4b0daf4a2ce8d48d6054e0efb5b255b34bd0db3`, while the research branch was `921323d420c3eec4e300b6a27ad139e8153295ef`.

The compare API reported **93 commits ahead and 3 commits behind**, status `diverged`. Its file list returned 300 entries, so 300 is not presented as a complete changed-file count. The branch histories should be reviewed before integration.

An existing open **draft [PR #1](https://github.com/Unjuno/ai-compute-economics/pull/1)** already proposes the research branch into main. Its inspected title was “Research v2.3: BTC-aware AI compute evidence and prospective evaluation readiness.” Publishing new commits on the same branch updates that review; a duplicate PR is unnecessary. No main merge, force push, branch-visibility change or website deployment was performed by this audit.

The PR API reported `mergeable: true`, `mergeable_state: clean` and `rebaseable: true`. Its reported base SHA was `85f50c785de8e951d59de0cfc6de4dc36f819be9`, which differed from the separately inspected main head above. Treat that response as observed review metadata, not proof of a clean merge against the later main head. Recheck the PR integration state at the intended merge time.

The reverse comparison identified 46 paths changed by the three main-only refresh commits: current GPU/token/BroadRouter data and manifests, raw/archive additions, legacy GPU analysis tables, `docs/status.md`, legacy analysis reports and H100 figures. No new `publication/` path, supplemental CP54k/l path, root README or CI workflow was among those main-only changes. Preparing the public package does not itself require merging main into research. Any later integration must retain the frozen-input contract and pass CI on its actual merge result.

Public-ready branch contents and an updated default-branch landing page are distinct states. Before a merge, readers must use the research-branch link for the completed research package.

## Findings and changes needed

| Finding | Evidence at baseline | Publication treatment |
|---|---|---|
| Root entry page is a chronological checkpoint log | Root README on the research branch starts at CP54c and contains many old checkpoint sections | Lead with the research question, four figures, current findings, limitations and reproducibility; link the history from the research index |
| Default landing page is the legacy v0.3 view | Main README has the original 23-event/initial-snapshot scope | State research branch/PR location until integration; do not describe default main as updated |
| Recent completed forecast diagnostics are easy to miss | CP54h–l completed report is linked from the research index, not the old root lead | Make current bounded completion visible alongside the original price/release purpose |
| Completed calculations and future evidence can be confused | Synthetic evaluation readiness and real future pilot coexist | Put completed retrospective work and pending prospective observations in an explicit status table |
| Software MIT notice is insufficient as a dataset label | CP36 NOTICE retains Coin Metrics CC BY-NC4.0; other sources have separate terms | Keep source-specific attribution with figures and tables; no blanket MIT badge for the data |
| Public plots need both readable images and auditable values | Historical figures and dashboards have separate roles and scopes | Regenerate native SVG/PNG, export exact plotted CSVs and preserve source/transform/support metadata |
| Python registered-study checks omit supplemental modules | Frozen control plane ends at registered CP54; CI separately runs CP54a–l | Document both command groups and the fast publication rebuild |

## Runtime and reproducibility audit

- CI uses Python 3.12 and Node.js22. Exact package pins are in `requirements-analysis.txt`; key numerical/plot packages are NumPy2.3.5 and Matplotlib3.10.8.
- `src.research verify --historical` requires full Git history and ancestor checkpoint pins; an archive download cannot satisfy that condition.
- `src.research reproduce` stages frozen input aliases in a temporary tree and checks reconstructed outputs. It does not refresh remote sources.
- The legacy `analysis.report` writer writes only `reports/analysis_ja.md` and `reports/analysis_en.md`. Neither it nor the inspected `src.pipeline` code writes the root README.
- The `reproduce` CI job validates the legacy pipeline and generated outputs. The `frozen-research` job validates the history, registered study and all listed supplemental scripts.
- Figure-only reconstruction should need checked-in derived inputs and installed packages, not private raw caches or provider credentials.
- The latest publication commit must be checked in CI. Prior CP54l CI success is evidence about that prior commit, not a self-attestation of new publication files.

The step-by-step guide is [docs/REPRODUCING.md](../docs/REPRODUCING.md). The citation file identifies the project author as the known GitHub identity “Unjuno”; it does not invent a legal name, institution, DOI or peer-reviewed publication.

## Data-rights boundaries

Original project software is covered by `LICENSE`. The existing [source register](../docs/sources.md) and collection notices govern source material. In particular:

- [CP36 NOTICE](../data/collection_36/NOTICE.md) attributes Coin Metrics Community Data and states CC BY-NC4.0 for data/adaptations.
- GPU Economy and BroadRouter/BroadNet compilations retain CC BY4.0 attribution conditions; provider page text and trademarks have their own rights.
- LiteLLM catalogue captures retain their saved upstream notice. Provider terms do not become MIT terms.
- Public derivative figures should identify their contributing sources and transformations. Readily downloadable is not a blanket permission for every downstream use.
- No private acquisition archive, credentials, new restricted source material or paid dataset is required to reproduce the four public figures.

These points summarize the repository's documented terms; they do not provide a new legal opinion or assert that every upstream original page has been independently re-audited for republication.

## Completion language

The defensible publication claim is: “The bounded retrospective research and its public presentation are reproducible; the evidence does not establish a causal release effect or demonstrated real-world forecasting advantage.”

Future 2027 observations, actual pre-issued predictions, invoice prices, strict constant-composition/quality-adjusted indices and causal identification remain separate evidence gates. Never turn lack of data into a zero value or mark a future evaluation complete.

## Acceptance checklist for the publication commit

1. Root README leads to the latest bounded conclusions and original research question.
2. Four figures have readable labels, units, time/support scope, noncausal/synthetic warnings where material, and companion numeric tables.
3. Input provenance and transformations are saved; old frozen files are preserved.
4. Figure reconstruction and existing analysis CI succeed on the exact commit.
5. Links to reports, figure files, CSVs and reproducibility instructions resolve.
6. README/PR make branch-versus-main publication state explicit until integration.
7. Citation and source-license notices do not imply blanket MIT rights over source data.

This audit does not self-certify future checks. The parent publication workflow records their observed results after execution.
