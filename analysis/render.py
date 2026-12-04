"""Static figures from full-analysis CSV outputs (Matplotlib 3.10.8, CPU/Agg).

Run ``python -m analysis.render`` from the repository root. No network, GPU,
external font, or statistical resampling is used. Scenario bands are not CIs.
"""
from __future__ import annotations
import csv
import datetime as dt
import hashlib
import json
import math
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
from matplotlib.ticker import MaxNLocator

ROOT = Path(__file__).resolve().parents[1]
INPUT = ROOT / 'analysis/full_results'
OUTPUT = ROOT / 'reports/figures'
BLUE, TEAL, ORANGE, PURPLE = '#245D8C', '#137E78', '#C26F24', '#85629C'
INK, MUTED, GRID = '#203348', '#607082', '#E1E7ED'
INPUTS: set[Path] = set()


def read(name):
    path = INPUT / name
    INPUTS.add(path)
    with path.open(newline='', encoding='utf-8') as f:
        rows = list(csv.DictReader(f))
    if not rows:
        raise ValueError(f'Empty chart input: {path}')
    return rows


def num(value):
    result = float(value)
    if not math.isfinite(result):
        raise ValueError('Nonfinite chart value')
    return result


def truth(value):
    if value.lower() not in {'true', 'false'}:
        raise ValueError(f'Expected Boolean: {value!r}')
    return value.lower() == 'true'


def date(value):
    return dt.datetime.fromisoformat(value)


def title(fig, heading, subtitle, subtitle_y=.915):
    fig.suptitle(heading, x=.075, y=.97, ha='left', fontsize=18, fontweight='bold')
    fig.text(.075, subtitle_y, subtitle, fontsize=10.5, color=MUTED)


def caption(fig, text, y=.035):
    fig.text(.075, y, text, ha='left', va='bottom', fontsize=8.4,
             linespacing=1.5, color=MUTED)


def save(fig, name, description):
    OUTPUT.mkdir(parents=True, exist_ok=True)
    for ext in ('png', 'svg'):
        metadata = {'Title': name.replace('_', ' '), 'Description': description}
        if ext == 'svg':
            metadata['Date'] = None
        fig.savefig(OUTPUT / f'{name}.{ext}', dpi=180, metadata=metadata)
    plt.close(fig)


def h100():
    rows = read('gpu_h100_series.csv')
    fig, axes = plt.subplots(2, 2, figsize=(12, 8.2), sharex='col')
    fig.subplots_adjust(left=.075, right=.965, top=.83, bottom=.205, hspace=.22, wspace=.24)
    title(fig, 'H100 quotes: panel medians and matched indexes diverge',
          'Separate sources and periods; publicly listed rental prices, not realized transactions.')
    descriptions = []
    for col, (source, label) in enumerate([('reconstructed', 'SkyPilot-based reconstruction'),
                                          ('observed', 'Direct observations by GPU Economy')]):
        data = sorted((r for r in rows if r['source'] == source and r['vintage'] != 'provisional'),
                      key=lambda r: r['week_start'])
        if not data:
            raise ValueError(f'No completed weeks: {source}')
        x = [date(r['week_start']) for r in data]
        prices = [num(r['usd_per_gpu_hour']) for r in data]
        index = [num(r['index_base100']) for r in data]
        rebased = [100 * p / prices[0] for p in prices]
        start, end = data[0]['week_start'], data[-1]['week_start']
        descriptions.append(f'{source}: {start} to {end}, {len(data)} completed weeks')
        top, bottom = axes[0, col], axes[1, col]
        top.set_title(f'{label}\n{start} to {end}  |  {len(data)} completed weeks',
                      loc='left', fontsize=11.1, pad=12)
        top.step(x, prices, where='post', color=TEAL, lw=2.2)
        top.scatter([x[0], x[-1]], [prices[0], prices[-1]], s=26, color=TEAL, zorder=3)
        for i, offset, align in [(0, (6, 9), 'left'), (-1, (-5, 9), 'right')]:
            top.annotate(f'${prices[i]:.2f}', (x[i], prices[i]), xytext=offset,
                         textcoords='offset points', ha=align, fontsize=10, color=TEAL)
        top.set_ylabel('Median quote (USD / GPU-hour)')
        top.set_ylim(0, max(prices) * 1.22)
        top.yaxis.set_major_locator(MaxNLocator(5))
        top.grid(axis='y')
        bottom.axhline(100, color='#A6B1BC', lw=1, ls='--')
        for values, color, name, offset in [(index, BLUE, 'Matched provider-region index', 9),
                                             (rebased, ORANGE, 'Panel median, rebased', -16)]:
            bottom.step(x, values, where='post', color=color, lw=2.2, label=name)
            bottom.scatter([x[-1]], [values[-1]], color=color, s=24, zorder=3)
            bottom.annotate(f'{values[-1]:.1f}', (x[-1], values[-1]), xytext=(-6, offset),
                            textcoords='offset points', ha='right', color=color,
                            bbox={'facecolor': 'white', 'alpha': .85, 'edgecolor': 'none', 'pad': 1.2})
        bottom.set_ylabel('Index (each source start = 100)')
        bottom.set_ylim(35, 117)
        bottom.grid(axis='y')
        locator = mdates.AutoDateLocator(minticks=4, maxticks=6)
        bottom.xaxis.set_major_locator(locator)
        bottom.xaxis.set_major_formatter(mdates.ConciseDateFormatter(locator))
        bottom.tick_params(axis='x', labelsize=9)
        margin = max(dt.timedelta(days=3), (x[-1] - x[0]) * .045)
        bottom.set_xlim(x[0] - margin, x[-1] + margin)
    handles, labels = axes[1, 0].get_legend_handles_labels()
    fig.legend(handles, labels, loc='lower center', bbox_to_anchor=(.52, .115), ncol=2, fontsize=10.5)
    provisional = ', '.join(sorted({r['week_start'] for r in rows if r['vintage'] == 'provisional'})) or 'none'
    caption(fig, 'Source: GPU Economy / SkyPilot Catalog; analysis/full_results/gpu_h100_series.csv.\n'
            'The panel median can change when providers or regions enter or exit. The matched index uses common pairs.\n'
            f'Provisional weeks excluded: {provisional}. The two source series are not joined.')
    save(fig, 'h100_price_history', '; '.join(descriptions))


def provider_changes():
    rows = read('token_providers.csv')
    rows.sort(key=lambda r: (-sum(int(r[k]) for k in ('cuts', 'rises', 'mixed')), r['provider']))
    totals = {k: sum(int(r[k]) for r in rows) for k in ('cuts', 'rises', 'mixed')}
    total = sum(totals.values())
    leading_count = sum(int(rows[0][k]) for k in totals)
    names = {'deepinfra': 'DeepInfra', 'together': 'Together AI', 'groq': 'Groq', 'openai': 'OpenAI',
             'mistral': 'Mistral AI', 'fireworks': 'Fireworks AI', 'deepseek': 'DeepSeek', 'google': 'Google',
             'anthropic': 'Anthropic', 'cohere': 'Cohere', 'xai': 'xAI'}
    fig, ax = plt.subplots(figsize=(11.4, 7.3))
    fig.subplots_adjust(left=.16, right=.955, top=.79, bottom=.20)
    title(fig, 'Observed tariff changes are concentrated in one provider',
          f'{total} nonpromotional USD changes: {totals["cuts"]} cuts, {totals["rises"]} rises, {totals["mixed"]} mixed.')
    fig.text(.075, .865, f'{names.get(rows[0]["provider"], rows[0]["provider"])} accounts for '
             f'{leading_count}/{total} changes ({100 * leading_count / total:.1f}%).', fontsize=11)
    y, left = list(range(len(rows))), [0] * len(rows)
    for key, label, color in [('cuts', 'Cut', TEAL), ('rises', 'Rise', ORANGE), ('mixed', 'Mixed input/output', PURPLE)]:
        values = [int(r[key]) for r in rows]
        ax.barh(y, values, left=left, color=color, height=.63, label=label)
        for pos, value, start in zip(y, values, left):
            if value >= 8:
                ax.text(start + value / 2, pos, str(value), ha='center', va='center', color='white',
                        fontsize=10, fontweight='semibold')
        left = [a + b for a, b in zip(left, values)]
    for pos, value in zip(y, left):
        ax.text(value + 1.1, pos, str(value), va='center', fontsize=10)
    ax.set_yticks(y, [names.get(r['provider'], r['provider']) for r in rows])
    ax.invert_yaxis()
    ax.set_xlim(0, max(left) * 1.10)
    ax.set_xlabel('Recorded price changes (count)')
    ax.xaxis.set_major_locator(MaxNLocator(integer=True, nbins=7))
    ax.set_axisbelow(True)
    ax.grid(axis='x')
    handles, labels = ax.get_legend_handles_labels()
    fig.legend(handles, labels, loc='upper center', bbox_to_anchor=(.60, .85), ncol=3, fontsize=10)
    first, last = min(r['first_date'] for r in rows), max(r['last_date'] for r in rows)
    caption(fig, f'Source: BroadRouter archive compilation; USD capture period {first} to {last}.\n'
            'Counts compare repeated provider/API-name pairs; coverage differs by provider and is not market share.\n'
            'Mixed means input and output prices move in opposite directions. Promotional transitions are excluded.')
    save(fig, 'token_provider_changes', f'{total} nonpromotional USD changes; source token_providers.csv')


def monthly_index():
    all_rows = read('token_monthly_links.csv')
    needed = {'latest_source_month_incomplete', 'eligible_for_chain', 'segment', 'provider_balanced_index'}
    if not needed.issubset(all_rows[0]):
        raise ValueError('Rerun full analysis: monthly completeness fields required')
    rows = [r for r in all_rows if truth(r['eligible_for_chain']) and not truth(r['latest_source_month_incomplete'])]
    shares = sorted({num(r['input_share']) for r in rows})
    if shares != [0.0, 0.5, 0.75, 1.0]:
        raise ValueError('Expected four input-share scenarios')
    fig, (ax, counts) = plt.subplots(2, 1, figsize=(12, 7.6), sharex=True,
                                    gridspec_kw={'height_ratios': [3.3, 1]})
    fig.subplots_adjust(left=.075, right=.95, top=.825, bottom=.22, hspace=.18)
    first = min(rows, key=lambda r: r['month'])
    last = max(r['month'] for r in rows)
    title(fig, 'Same-API-name token tariff index, balanced by provider',
          f'Base: {first["previous_month"]} = 100  |  Last complete source month shown: {last}')
    ax.axhline(100, color='#A6B1BC', lw=1, ls='--')
    for i, segment in enumerate(sorted({r['segment'] for r in rows}, key=int)):
        selected = [r for r in rows if r['segment'] == segment]
        months = sorted({r['month'] for r in selected})
        by_month = {m: {num(r['input_share']): r for r in selected if r['month'] == m} for m in months}
        if any(set(v) != set(shares) for v in by_month.values()):
            raise ValueError('Scenario coverage differs')
        x = [date(m + '-01') for m in months]
        lo = [min(num(r['provider_balanced_index']) for r in by_month[m].values()) for m in months]
        hi = [max(num(r['provider_balanced_index']) for r in by_month[m].values()) for m in months]
        central = [num(by_month[m][.75]['provider_balanced_index']) for m in months]
        ax.fill_between(x, lo, hi, color=BLUE, alpha=.13,
                        label='Input-share scenario range (not a confidence interval)' if i == 0 else None)
        ax.plot(x, central, color=BLUE, lw=2.4, label='75% input / 25% output scenario' if i == 0 else None)
        ax.scatter([x[-1]], [central[-1]], color=BLUE, s=28, zorder=3)
        ax.annotate(f'{central[-1]:.1f}', (x[-1], central[-1]), xytext=(7, 0), textcoords='offset points',
                    va='center', color=BLUE, fontsize=11, fontweight='semibold')
        counts.bar(x, [int(by_month[m][.75]['matched_series']) for m in months], width=20, color='#A9C1D4')
    ax.set_ylabel('Provider-balanced index')
    ax.set_ylim(40, 107)
    ax.grid(axis='y')
    ax.legend(loc='lower left', fontsize=9.3)
    counts.set_ylabel('Matched\nAPI-name pairs', fontsize=9.2)
    counts.set_axisbelow(True)
    counts.grid(axis='y')
    counts.yaxis.set_major_locator(MaxNLocator(3, integer=True))
    locator = mdates.AutoDateLocator(minticks=5, maxticks=8)
    counts.xaxis.set_major_locator(locator)
    counts.xaxis.set_major_formatter(mdates.ConciseDateFormatter(locator))
    counts.set_xlim(date(first['month'] + '-01') - dt.timedelta(days=20), date(last + '-01') + dt.timedelta(days=42))
    excluded = ', '.join(sorted({r['month'] for r in all_rows if truth(r['latest_source_month_incomplete'])})) or 'none'
    caption(fig, 'Source: BroadRouter archived USD list prices; analysis/full_results/token_monthly_links.csv.\n'
            'Adjacent-month matches; at least 20 positive-price API-name pairs and 3 providers per link. Promotions excluded.\n'
            f'Band spans input shares 0%, 50%, 75%, 100%; it measures scenario sensitivity. Partial source month excluded: {excluded}.\n'
            'Same API names may conceal model revisions. This is not a quality-adjusted or market-consumption-weighted index.', y=.032)
    save(fig, 'token_monthly_index', f'Complete-month matched tariff chain through {last}; four input-share scenarios')


def event_comparison():
    gpu, tokens = read('gpu_event_windows.csv'), read('token_event_sensitivity.csv')
    if 'source_window_complete' not in tokens[0]:
        raise ValueError('Rerun full analysis: source_window_complete required')
    focus = [('deepseek-r1-20250120', 'DeepSeek-R1'), ('qwen3-20250429', 'Qwen3'), ('gpt-oss-20250805', 'gpt-oss')]
    table_rows = []
    for event_id, label in focus:
        g = [r for r in gpu if r['event_id'] == event_id and r['source'] == 'reconstructed'
             and r['day_shift'] == '0' and r['horizon_weeks'] == '4' and r['status'] == 'available']
        t = [r for r in tokens if r['event_id'] == event_id and r['day_shift'] == '0' and r['window_days'] == '42'
             and r['cohort'] == 'other_providers' and num(r['input_share']) == .75 and truth(r['source_window_complete'])
             and int(r['provider_full_window_count']) == int(r['matched_providers'])]
        if len(g) != 1 or len(t) != 1:
            raise ValueError(f'Need one complete comparison per event: {event_id}')
        g, t = g[0], t[0]
        overlaps = len([x for x in t['other_known_events'].split(';') if x])
        table_rows.append([f'{label}\n{t["announcement_date"]}', f'{num(g["index_change_pct"]):+.2f}%',
                           f'{num(t["equal_provider_change_pct"]):+.2f}%', f'{t["matched_series"]} / {t["matched_providers"]}',
                           f'{t["unchanged_series"]} / {t["matched_series"]}', str(overlaps)])
    fig, ax = plt.subplots(figsize=(12, 5.4))
    fig.subplots_adjust(left=.055, right=.965, top=.73, bottom=.29)
    ax.axis('off')
    title(fig, 'Three releases: GPU and API tariff movements differ',
          'Descriptive before/after comparisons. Complete source windows only; no causal effect is estimated.', subtitle_y=.865)
    columns = ['Release\n(official date)', 'H100 matched index\n+4 weeks', 'Other-provider API tariffs\n42-day window',
               'Matched API names\n/ providers', 'Unchanged tariffs\n/ matched names', 'Other known releases\nin API window']
    table = ax.table(cellText=table_rows, colLabels=columns, colWidths=[.17, .15, .22, .15, .16, .15],
                     loc='center', cellLoc='center', bbox=[0, 0, 1, 1])
    table.auto_set_font_size(False)
    table.set_fontsize(10)
    for (row, col), cell in table.get_celld().items():
        cell.set_edgecolor('#DCE3EB')
        cell.set_linewidth(.65)
        cell.PAD = .11
        if row == 0:
            cell.set_facecolor('#ECF2F6')
            cell.set_text_props(color=INK, fontweight='semibold', fontsize=9.3)
        else:
            cell.set_facecolor('white' if row % 2 else '#F7F9FB')
            if col in (1, 2):
                cell.set_text_props(color=BLUE if col == 1 else TEAL, fontweight='bold', fontsize=13)
    caption(fig, 'Sources: GPU Economy / SkyPilot Catalog and BroadRouter; analysis/full_results event CSVs.\n'
            'GPU: prior complete week to the complete week beginning +4 weeks after the release week.\n'
            'API: last pre-release capture versus last post-release capture within 42 days on each side; releasing provider excluded.\n'
            'API returns balance providers; scenario uses 75% input tokens. Listed prices and overlapping releases limit interpretation.', y=.06)
    save(fig, 'release_comparison', 'Selected 2025 releases with matched-pair denominators and overlapping-event counts')


def main():
    plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 10, 'text.color': INK,
        'axes.labelcolor': INK, 'axes.titlecolor': INK, 'axes.titlesize': 12, 'axes.titleweight': 'semibold',
        'axes.edgecolor': '#BBC6D0', 'axes.spines.top': False, 'axes.spines.right': False,
        'xtick.color': MUTED, 'ytick.color': MUTED, 'figure.facecolor': 'white', 'axes.facecolor': 'white',
        'grid.color': GRID, 'grid.linewidth': .7, 'legend.frameon': False,
        'svg.fonttype': 'none', 'svg.hashsalt': 'ai-compute-economics-v0.3', 'savefig.facecolor': 'white'})
    h100(); provider_changes(); monthly_index(); event_comparison()
    files = sorted(OUTPUT.glob('*.png')) + sorted(OUTPUT.glob('*.svg'))
    manifest = {'renderer': 'analysis/render.py', 'matplotlib_version': matplotlib.__version__,
        'backend': matplotlib.get_backend(), 'scope': 'Static figures from full-analysis CSVs only',
        'input_sha256': {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(INPUTS)},
        'output_sha256': {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in files},
        'caption_notes': ['Scenario bands are not confidence intervals.',
            'Provisional GPU weeks and incomplete latest token month are excluded.',
            'Release comparison requires complete source and participating-provider windows.']}
    (OUTPUT / 'manifest.json').write_text(json.dumps(manifest, indent=2, sort_keys=True) + '\n', encoding='utf-8')
    print(f'Rendered {len(files)} figure files to {OUTPUT}')


if __name__ == '__main__':
    main()
