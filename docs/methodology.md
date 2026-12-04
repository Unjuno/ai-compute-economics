# Methods, units, and limitations

Version 0.3. These are exploratory specifications, not a preregistered causal study.

## 1. Evidence and scope

The question is how publicly listed GPU rental and LLM API prices move around selected
open-weight releases. GPU Economy's directly observed H100 series and reconstruction
from SkyPilot have different panels; they are never concatenated. Per-model histories
include sparse early coverage. An open week is identified from the source's UTC update
timestamp, never a hard-coded date.

BroadRouter is a secondary extraction of providers' primary archived pricing pages.
We independently checked its row-level JSON/CSV equivalence and price changes, not
every original webpage. Current LiteLLM catalog entries are kept separate from historical
observations. These are not hardware sale prices, transactions, actual bills, profits,
GPU utilization, or quality-adjusted intelligence costs.

## 2. Variable table / 変数表

Financial units are not SI units. Tokens and GPUs are counting conventions; an hour
equals 3,600 SI seconds. A bundled instance and a GPU-only quote are different scopes.

| Symbol | Meaning / 意味 | Unit / 単位 | Definition / 定義 | Domain and assumptions / 条件 | Type / 型 |
|---|---|---|---|---|---|
| \(p^{in}_{i,t}\) | 入力単価 | USD / million tokens, non-SI | Listed standard text input tariff | Finite, nonnegative; positive for ratios | Scalar |
| \(p^{out}_{i,t}\) | 出力単価 | USD / million tokens, non-SI | Listed standard text output tariff | Same | Scalar |
| \(i\) | 提供元・API名系列 | Dimensionless label | Exact provider plus source series key | Not a fixed model revision | Categorical index |
| \(t\) | 取得月 | Calendar month | UTC month of archived capture | Irregular observations, no forward fill | Ordered date label |
| \(\alpha\) | 入力比率 | Dimensionless | Fixed workload scenario | 0, 0.5, 0.75, 1 | Scalar |
| \(c_{i,t}\) | 合成単価 | USD / million total tokens | Weighted input/output tariff | Not observed usage | Scalar |
| \(S_{j,t}\) | 提供元jの対応系列集合 | Countable set | Names present in adjacent months | Positive, non-promo, USD, non-anomalous | Finite set |
| \(n_{j,t}\) | 対応系列数 | Count | Size of \(S_{j,t}\) | Positive for included provider | Integer scalar |
| \(G_{j,t}\) | 提供元内価格倍率 | Dimensionless | Geometric mean of matched price ratios | Equal weights within provider | Positive scalar |
| \(J_t\) | 対応提供元集合 | Countable set | Providers with valid links | Chain guard: 3 providers and 20 names overall | Finite set |
| \(m_t\) | 対応提供元数 | Count | Size of \(J_t\) | Positive | Integer scalar |
| \(L_t\) | 提供元均等月次倍率 | Dimensionless | Geometric mean of provider links | Not usage/revenue weighted | Positive scalar |
| \(I_t\) | 連鎖価格指数 | Index points, dimensionless | Base 100, compounded links | Gaps start a new segment | Positive scalar |
| \(R\) | 騰落率 | Percent, dimensionless | Ratio minus one, times 100 | Positive baseline | Real scalar |
| \(T_e\) | 公開日 | Calendar date, day precision | Date in primary release source | Intraday order usually unknown | Date scalar |
| \(w_e\) | 公開週 | ISO week, 7 days | Monday containing \(T_e\) | Source week labels | Date scalar |
| \(h\) | GPU期間 | Weeks | 0, 1, 2, 4, 8 after release week | All intermediate weeks final | Integer scalar |
| \(d\) | API比較窓 | Days, UTC captures | 28, 42, 56 on each side | Same-day captures excluded | Integer scalar |
| \(u_c\) | 合成標準不確かさ | Same unit as estimate | Not estimated | No justified random sampling/error model | Unestimated scalar |
| \(k\) | 包含係数 | Dimensionless | Not assigned | Scenario bands are not confidence intervals | Unestimated scalar |

## 3. Price-index derivation and unit check

For one million total tokens at fixed input fraction:

\[
c_{i,t}=\alpha p^{in}_{i,t}+(1-\alpha)p^{out}_{i,t}.
\]

Both terms have USD per million tokens as their unit. Their ratio is unitless. Average
log price ratios over names observed in both months, within each provider:

\[
G_{j,t}=\exp\left(\frac{1}{n_{j,t}}\sum_{i\in S_{j,t}}
\log\frac{c_{i,t}}{c_{i,t-1}}\right).
\]

Then average provider links equally and compound:

\[
L_t=\exp\left(\frac{1}{m_t}\sum_{j\in J_t}\log G_{j,t}\right),
\quad I_t=I_{t-1}L_t,\quad I_{\mathrm{base}}=100.
\]

The reported return is:

\[
R=100\left(\frac{I_{\mathrm{end}}}{I_{\mathrm{base}}}-1\right).
\]

Every logarithm takes a positive dimensionless ratio: the calculation is dimensionally
valid. Zero prices stay in the archive but do not enter logarithmic indices.

For example, input 2 and output 8 USD/million tokens with input share 0.75 gives
\(0.75\times2+0.25\times8=3.5\) USD/million total tokens.
If provider A's two models halve and provider B's one model doubles, equal provider
weights give 0% change. Equal weights on the three models give approximately −20.63%.
An independent hand-calculation test checks this distinction.

Select the latest non-anomalous USD capture in each month. If that last tariff is
promotional or zero, exclude it; do not substitute an older standard/positive quote.
No missing month is bridged. An anomalous capture's exclusion can leave an older
non-anomalous capture in that month; this particular archive has no such case.
A chain needs at least 20 matched names and 3 providers. After a missing or undercovered
link, rebase a new segment to the previous month of its first valid link. These are
reporting guards, not statistically derived sample-size thresholds.

The incomplete November 2026 capture month is excluded from headline plots.
Source-exclusion sensitivities use the same June 2024–October 2026 anchor and require
all 28 links. Input-share bands are scenarios, not confidence intervals. Same API
names can route to newer models; no fixed-quality or market-share interpretation follows.

## 4. Event design

### GPU

Use the complete week before the release week as baseline. Compare to the close of the
week starting h weeks after the release week. Horizon zero includes the release week,
which can contain pre-release days. Every intervening week must exist and be final.
A separate four-week-before versus four-week-after average excludes the event week.

### API

Within each provider/API-name series, use the last capture strictly before the release
within d days and the last capture strictly after within d days. Same-day captures
are excluded because exact release timezones are usually unknown. Require standard,
positive USD endpoints. Never replace a promotional last endpoint with an older quote.

The primary cohort excludes the releasing company's own API prices. Qwen and Meta
are not providers in this archive, so no provider is removed for them. A secondary
cohort consists of OpenAI, Anthropic, Google, and xAI, again excluding the releasing
provider. This is a company cohort, not a verified open/closed-weight model label.

The endpoint comparison can contain a price change that happened before release.
Record matched sample sizes, capture lags, incomplete source windows, provider-specific
follow-up, and other known events. Changing the width can change cohort membership.
Date ±1 day addresses day-level ambiguity without inventing intraday timestamps.

### Interval classification

Adjacent captures identify only an interval: after the old price was captured and no
later than the new-price capture. Distinguish intervals wholly after the announcement
inside 42 days from possible overlaps. A before-capture on the final window day can
still overlap intraday and is not discarded. A verified effective date overrides that
uncertainty only when provider/series and both before/after prices match the confirmation.
The o3 confirmation is a provider tariff announcement, not proof about every invoice.

The release list is selected and non-exhaustive. Llama 3.3 uses the official model-card
release date and a distinct event type. Two announcements with verified API availability
but unverified corresponding weight releases remain separate.
Overlap flags refer to the registered release list and cannot rule out unlisted news.

## 5. Quality and limits

Raw bytes, URLs, retrieval times, SHA-256, normalized outputs, and exact LiteLLM license
notices are retained. Validation repeats normalization; checks dates, integer provider
counts, finite prices, source labels and timestamp identity; keeps same-day distinct
captures; and separates EUR, promotional, anomalous, and zero-price rows.

A minimum may exceed a cent-rounded GPU median by at most 0.005 USD/GPU-hour when the
minimum retains more digits. Flag the row and preserve both values. Larger differences
fail validation. This is a rounding allowance, not statistical uncertainty.

The direct H100 index is independently recalculated from receipts; medians use decimal
half-up rounding as the source specifies. The token change inventory is recomputed from
rows and matched to the source's inventory. Every underlying provider capture and every
SkyPilot source commit has not been independently read.

There is no untreated counterfactual, random provider sample, or independent event
sample. Hence no causal effect, p-value, profit estimate, significance claim, or combined
statistical uncertainty is asserted. More elaborate regression cannot repair missing
identification by itself.

## 6. Runtime

Python 3.11+ standard library for collection/statistics; Git for optional LiteLLM history.
Plots: Matplotlib 3.10.8, Agg backend, bundled fonts, CPU. No GPU benchmark, inference
batch, hardware clock, numerical precision mode, or throughput measurement is performed.
