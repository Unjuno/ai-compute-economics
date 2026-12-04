"""Collect, validate and publish price observations; Python 3.11+, stdlib only."""
from __future__ import annotations
import argparse
import csv
import datetime as dt
from decimal import Decimal
import gzip
import hashlib
import io
import json
import math
import os
from pathlib import Path
import re
import subprocess
import tempfile
import urllib.request
import urllib.parse

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data'
UTC = dt.timezone.utc
GPU = 'https://gpueconomy.com/'
BROADROUTER = 'https://broadrouter.com/data/llm-api-price-history.json'
LITE_REPO = 'https://github.com/BerriAI/litellm.git'
LITE_PATH = 'model_prices_and_context_window.json'
LITE_RAW = 'https://raw.githubusercontent.com/BerriAI/litellm/'
TOKEN_FIELDS = ['model_key', 'provider', 'mode', 'input_usd_per_million_tokens', 'output_usd_per_million_tokens', 'source_commit', 'catalog_commit_at', 'source_url', 'price_status']
GPU_HISTORY_FIELDS = ['gpu_id', 'week_start', 'source', 'providers', 'median_usd_per_gpu_hour', 'min_usd_per_gpu_hour', 'min_provider', 'min_region', 'min_source_url', 'rounding_note']
BROADROUTER_FIELDS = ['id', 'provider', 'model', 'series', 'slug', 'observation_date', 'snapshot_timestamp', 'currency', 'input_per_million_tokens', 'output_per_million_tokens', 'cached_per_million_tokens', 'promo', 'anomaly', 'price_status', 'eligible_standard_usd', 'eligible_paid_standard_usd', 'unit_original', 'archive_url', 'page_url', 'note', 'extractor']


def now() -> str:
    return dt.datetime.now(UTC).isoformat(timespec='seconds')


def hash_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def fetch(url: str) -> bytes:
    valid_url(url)
    request = urllib.request.Request(url, headers={'User-Agent': 'ai-compute-economics/0.3 (public research data pipeline)'})
    with urllib.request.urlopen(request, timeout=40) as response:
        return response.read()


def source_bytes(url: str, source_dir: Path | None = None) -> bytes:
    """Import exact saved bytes, explicitly distinguished from a live retrieval."""
    if source_dir is None:
        return fetch(url)
    return (source_dir / Path(urllib.parse.urlsplit(url).path).name).read_bytes()


def atomic_write(path: Path, b: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        f.write(b)
        temp = Path(f.name)
    try:
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)


def csv_bytes(fields: list[str], rows: list[dict]) -> bytes:
    out = io.StringIO(newline='')
    writer = csv.DictWriter(out, fieldnames=fields, lineterminator='\n')
    writer.writeheader()
    writer.writerows(rows)
    return out.getvalue().encode('utf-8')


def read_csv(b: bytes) -> tuple[list[str], list[dict]]:
    reader = csv.DictReader(io.StringIO(b.decode('utf-8-sig'), newline=''))
    if not reader.fieldnames or len(set(reader.fieldnames)) != len(reader.fieldnames):
        raise ValueError('Invalid or duplicate CSV headers')
    rows = list(reader)
    if not rows or any(None in r or any(v is None for v in r.values()) for r in rows):
        raise ValueError('Empty or malformed CSV')
    return reader.fieldnames, rows


def numeric(value, *, positive=False) -> float:
    if isinstance(value, bool) or value is None:
        raise ValueError(f'Not a price: {value!r}')
    x = float(value)
    if not math.isfinite(x) or x < 0 or (positive and x == 0):
        raise ValueError(f'Invalid price: {value!r}')
    return x


def count(value, *, positive=False) -> int:
    x = numeric(value, positive=positive)
    if not x.is_integer():
        raise ValueError(f'Count is not an integer: {value!r}')
    return int(x)


def valid_url(value: str) -> None:
    parts = urllib.parse.urlsplit(value)
    if parts.scheme not in {'http', 'https'} or not parts.hostname or parts.username or parts.password:
        raise ValueError(f'Expected HTTP(S) source URL: {value!r}')


def valid_timestamp(value: str) -> None:
    if dt.datetime.fromisoformat(value.replace('Z', '+00:00')).tzinfo is None:
        raise ValueError('Timestamp requires a timezone')


def valid_week(value: str) -> None:
    valid_day(value)
    if dt.date.fromisoformat(value).weekday() != 0:
        raise ValueError('week_start must be Monday')


def price_status(input_price: float, output_price: float) -> str:
    if input_price == 0 and output_price == 0:
        return 'zero_listed'
    if input_price == 0 or output_price == 0:
        return 'one_sided_zero'
    return 'positive_listed'


def median_rounding_note(minimum, median) -> str:
    """Half-cent bound for cent-rounded medians; never alter source values.

    This is a reporting-precision bound, not statistical uncertainty.
    """
    delta = Decimal(str(minimum)) - Decimal(str(median))
    if delta > Decimal('0.005'):
        raise ValueError('Minimum exceeds median by more than its half-cent reporting bound')
    return 'minimum_above_cent_rounded_median' if delta > 0 else ''


def unique(rows, keys):
    seen = set()
    for row in rows:
        key = tuple(row[k] for k in keys)
        if key in seen:
            raise ValueError(f'Duplicate key: {key}')
        seen.add(key)


def valid_day(s: str) -> None:
    if dt.date.fromisoformat(s).isoformat() != s:
        raise ValueError(f'Invalid day {s}')


def gpu_index(b: bytes, *, historical: bool) -> list[dict]:
    fields, rows = read_csv(b)
    needed = {'week_start', 'usd_per_gpu_hour', 'providers', 'source' if historical else 'vintage'}
    if not needed.issubset(fields):
        raise ValueError(f'GPU index schema changed: {needed - set(fields)}')
    for r in rows:
        valid_week(r['week_start'])
        numeric(r['usd_per_gpu_hour'], positive=True)
        count(r['providers'], positive=True)
        if 'index_base100' in r:
            numeric(r['index_base100'], positive=True)
        if 'quotes' in r and count(r['quotes'], positive=True) < count(r['providers'], positive=True):
            raise ValueError('Quote count is smaller than provider count')
        if historical and r['source'] != 'skypilot-catalog':
            raise ValueError('Unexpected historical provenance')
        if not historical and r['vintage'] not in {'final', 'provisional'}:
            raise ValueError('Unexpected index vintage')
    unique(rows, ['week_start'])
    return rows


def gpu_quotes(b: bytes) -> list[dict]:
    fields, rows = read_csv(b)
    needed = {'provider_id', 'gpu_id', 'price_type', 'region', 'usd_per_gpu_hour', 'source_url', 'scraped_at', 'status'}
    if not needed.issubset(fields):
        raise ValueError(f'GPU quote schema changed: {needed - set(fields)}')
    live = 0
    for r in rows:
        if not r['provider_id'] or not r['gpu_id']:
            raise ValueError('Missing GPU/provider identity')
        if r['status'] not in {'live', 'stopped', 'unconfirmed', 'thin_market'}:
            raise ValueError('Unknown GPU quote status')
        numeric(r['usd_per_gpu_hour'], positive=True)
        valid_url(r['source_url'])
        valid_timestamp(r['scraped_at'])
        if r['status'] == 'live':
            live += 1
    if not live:
        raise ValueError('No live GPU quotes')
    return rows


def gpu_history(b: bytes) -> list[dict]:
    payload = json.loads(b)
    rows = []
    for model in payload['models']:
        for series in model['series']:
            source = series['source']
            if source not in {'gpueconomy', 'skypilot-catalog'}:
                raise ValueError(f'Unknown provenance {source}')
            for week in series['weeks']:
                row = {k: week.get(k) if week.get(k) is not None else '' for k in GPU_HISTORY_FIELDS}
                row.update(gpu_id=model['gpu_id'], source=source)
                if not row['gpu_id']:
                    raise ValueError('Missing GPU identifier')
                valid_week(row['week_start'])
                numeric(row['median_usd_per_gpu_hour'], positive=True)
                numeric(row['min_usd_per_gpu_hour'], positive=True)
                count(row['providers'], positive=True)
                if row['min_source_url']:
                    valid_url(row['min_source_url'])
                row['rounding_note'] = median_rounding_note(row['min_usd_per_gpu_hour'], row['median_usd_per_gpu_hour'])
                rows.append(row)
    if not rows:
        raise ValueError('Empty GPU model history')
    unique(rows, ['gpu_id', 'source', 'week_start'])
    return sorted(rows, key=lambda r: (r['gpu_id'], r['source'], r['week_start']))


def token_rows(b: bytes, commit: str, commit_at: str) -> tuple[list[dict], dict]:
    if not re.fullmatch(r'[0-9a-f]{40}', commit):
        raise ValueError('Expected immutable commit SHA')
    valid_timestamp(commit_at)
    payload = json.loads(b)
    if not isinstance(payload, dict):
        raise ValueError('Token catalog is not an object')
    rows = []
    excluded = {'non_chat_or_completion': 0, 'missing_price_or_provider': 0}
    for key, item in sorted(payload.items()):
        if not isinstance(item, dict) or item.get('mode') not in {'chat', 'completion'}:
            excluded['non_chat_or_completion'] += 1
            continue
        provider = item.get('litellm_provider')
        if not provider or item.get('input_cost_per_token') is None or item.get('output_cost_per_token') is None:
            excluded['missing_price_or_provider'] += 1
            continue
        price_in = numeric(item['input_cost_per_token']) * 1_000_000
        price_out = numeric(item['output_cost_per_token']) * 1_000_000
        if not math.isfinite(price_in) or not math.isfinite(price_out):
            raise ValueError('Price overflow')
        rows.append(dict(zip(TOKEN_FIELDS, [key, provider, item['mode'], format(price_in, '.12g'), format(price_out, '.12g'), commit, commit_at, f'https://github.com/BerriAI/litellm/blob/{commit}/{LITE_PATH}', price_status(price_in, price_out)])))
    if not rows:
        raise ValueError('No eligible token observations')
    unique(rows, ['model_key'])
    return rows, excluded


def record(source, source_url, b, rows, file, collected, **extra):
    return {'source': source, 'source_url': source_url, 'source_sha256': hash_bytes(b), 'rows': rows, 'file': str(file.relative_to(ROOT)), 'file_sha256': hash_bytes(file.read_bytes()), 'collected_at_utc': collected, **extra}


def save_manifest(path: Path, manifest):
    atomic_write(path, (json.dumps(manifest, indent=2, sort_keys=True) + '\n').encode())


def store_raw(out: Path, name: str, b: bytes) -> Path:
    """Retain exact fetched bytes, reversibly compressed and content addressed."""
    path = out / 'raw' / f'{hash_bytes(b)}{Path(name).suffix or ".bin"}.gz'
    if path.exists():
        if gzip.decompress(path.read_bytes()) != b:
            raise ValueError(f'Corrupt existing source archive: {path}')
    else:
        atomic_write(path, gzip.compress(b, mtime=0))
    return path


def collect_gpu(source_dir: Path | None = None):
    collected = now()
    out = DATA / 'gpu'
    # Fetch and validate all inputs before publishing any output.
    jobs = []
    for name, file, historical in [('observed_index', 'price-index.csv', False), ('reconstructed_index', 'price-index-history.csv', True)]:
        b = source_bytes(GPU + file, source_dir)
        rows = gpu_index(b, historical=historical)
        jobs.append((name, file, b, b, len(rows)))
    b = source_bytes(GPU + 'history.json', source_dir)
    rows = gpu_history(b)
    jobs.append(('model_history', 'history.json', b, csv_bytes(GPU_HISTORY_FIELDS, rows), len(rows)))
    b = source_bytes(GPU + 'prices.csv', source_dir)
    rows = gpu_quotes(b)
    jobs.append(('latest_quotes', 'prices.csv', b, b, len(rows)))
    entries = []
    for name, upstream, raw, normalized, count in jobs:
        path = out / f'{name}.csv'
        raw_path = store_raw(out, upstream, raw)
        # Retain each distinct published version (gzip with deterministic timestamp).
        archive = out / 'archive' / name / f'{hash_bytes(raw)}.csv.gz'
        if archive.exists() and gzip.decompress(archive.read_bytes()) != normalized:
            raise ValueError(f'Existing normalized archive differs: {archive}')
        if not archive.exists():
            atomic_write(archive, gzip.compress(normalized, mtime=0))
        atomic_write(path, normalized)
        entries.append(record('GPU Economy', GPU + upstream, raw, count, path, collected, license='CC BY 4.0', archive=str(archive.relative_to(ROOT)), raw_file=str(raw_path.relative_to(ROOT)), collection_kind='local_source_import' if source_dir else 'http_download'))
    save_manifest(out / 'manifest.json', entries)


def broadrouter_rows(b: bytes) -> tuple[list[dict], dict]:
    """Normalize all rows while retaining currency and free-price distinctions."""
    payload = json.loads(b)
    if payload.get('license', {}).get('name') != 'CC BY 4.0':
        raise ValueError('BroadRouter compilation license needs review')
    originals = payload['rows']
    if not isinstance(originals, list) or not originals:
        raise ValueError('Empty BroadRouter observations')
    providers = {p['id'] for p in payload['providers']}
    rows = []
    for r in originals:
        if not all(isinstance(r.get(k), str) and r[k] for k in ['id', 'provider', 'model', 'series', 'date', 'timestamp', 'currency']):
            raise ValueError('Missing BroadRouter observation identity')
        if r['provider'] not in providers:
            raise ValueError('Unknown BroadRouter provider')
        valid_day(r['date'])
        if not re.fullmatch(r'\d{14}', r['timestamp']) or dt.datetime.strptime(r['timestamp'], '%Y%m%d%H%M%S').date().isoformat() != r['date']:
            raise ValueError('Capture timestamp and date disagree')
        if not re.fullmatch(r'[A-Z]{3}', r['currency']):
            raise ValueError('Unknown currency format')
        for key in ['promo', 'anomaly']:
            if not isinstance(r.get(key), bool):
                raise ValueError(f'Expected Boolean {key}')
        for key in ['archiveUrl', 'pageUrl']:
            valid_url(r[key])
        if r['timestamp'] not in urllib.parse.urlsplit(r['archiveUrl']).path:
            raise ValueError('Archive URL lacks capture timestamp')
        a, z = numeric(r['input']), numeric(r['output'])
        status = price_status(a, z)
        standard = r['currency'] == 'USD' and not r['promo'] and not r['anomaly'] and status != 'one_sided_zero'
        rows.append(dict(zip(BROADROUTER_FIELDS, [
            r['id'], r['provider'], r['model'], r['series'], r.get('slug') or '', r['date'], r['timestamp'], r['currency'],
            format(a, '.12g'), format(z, '.12g'), '' if r.get('cached') is None else format(numeric(r['cached']), '.12g'),
            str(r['promo']).lower(), str(r['anomaly']).lower(), status, str(standard).lower(), str(standard and status == 'positive_listed').lower(),
            r['unitOriginal'], r['archiveUrl'], r['pageUrl'], r.get('note') or '', r.get('extractor') or '',
        ])))
    unique(rows, ['id'])
    unique(rows, ['provider', 'series', 'snapshot_timestamp'])
    if count(payload['summary']['rows']) != len(rows):
        raise ValueError('BroadRouter declared row count disagrees with raw observations')
    if count(payload['summary']['usdRows']) != sum(r['currency'] == 'USD' for r in rows):
        raise ValueError('BroadRouter declared USD count disagrees with observations')
    quality = {
        'rows': len(rows), 'providers': len({r['provider'] for r in rows}),
        'currencies': {c: sum(r['currency'] == c for r in rows) for c in sorted({r['currency'] for r in rows})},
        'promo_rows': sum(r['promo'] == 'true' for r in rows), 'anomaly_rows': sum(r['anomaly'] == 'true' for r in rows),
        'zero_listed_rows': sum(r['price_status'] == 'zero_listed' for r in rows),
        'eligible_standard_usd_rows': sum(r['eligible_standard_usd'] == 'true' for r in rows),
        'eligible_paid_standard_usd_rows': sum(r['eligible_paid_standard_usd'] == 'true' for r in rows),
        'first_observation': min(r['observation_date'] for r in rows), 'last_observation': max(r['observation_date'] for r in rows),
        'upstream_version': payload['version'], 'upstream_checked': payload['checked'],
        'note': 'Capture dates, not price effective dates. Normalized rows omit quoted page excerpts; exact source JSON is retained.',
    }
    return sorted(rows, key=lambda r: (r['provider'], r['series'], r['snapshot_timestamp'])), quality


def collect_broadrouter(source_dir: Path | None = None):
    collected = now()
    b = source_bytes(BROADROUTER, source_dir)
    rows, quality = broadrouter_rows(b)
    payload = json.loads(b)
    out = DATA / 'broadrouter'
    raw = store_raw(out, 'llm-api-price-history.json', b)
    path = out / 'observations.csv'
    atomic_write(path, csv_bytes(BROADROUTER_FIELDS, rows))
    save_manifest(out / 'manifest.json', record('BroadRouter', BROADROUTER, b, len(rows), path, collected,
        raw_file=str(raw.relative_to(ROOT)), license=payload['license'], quality=quality,
        collection_kind='local_source_import' if source_dir else 'http_download'))


def git(repo: Path, *args: str) -> bytes:
    return subprocess.check_output(['git', '-C', str(repo), *args])


def ensure_lite_repo(cache: Path):
    if not cache.exists():
        cache.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(['git', 'clone', '--bare', '--filter=blob:none', '--single-branch', LITE_REPO, str(cache)], check=True)
    else:
        git(cache, 'fetch', '--prune', 'origin', '+refs/heads/*:refs/heads/*')


def commit_time(repo, commit):
    return git(repo, 'show', '-s', '--format=%cI', commit).decode().strip()


def publish_token(b, license_bytes, commit, commit_at, *, kind):
    # Preserve exact upstream license for each published revision; fail closed if MIT notice changes.
    license_text = license_bytes.decode('utf-8')
    if 'MIT License' not in license_text or 'Permission is hereby granted' not in license_text or 'Berri' not in license_text:
        raise ValueError('LiteLLM license needs manual review; do not publish')
    rows, excluded = token_rows(b, commit, commit_at)
    collected = now()
    out = DATA / 'tokens'
    content = csv_bytes(TOKEN_FIELDS, rows)
    path = out / 'snapshots' / f'{commit}.csv.gz'
    notice = out / 'licenses' / f'{hash_bytes(license_bytes)}.txt'
    manifest_path = out / 'manifests' / f'{commit}.json'
    if manifest_path.exists():
        existing = json.loads(manifest_path.read_text())
        if not path.exists() or existing['file_sha256'] != hash_bytes(path.read_bytes()) or existing['source_sha256'] != hash_bytes(b) or gzip.decompress(path.read_bytes()) != content:
            raise ValueError(f'Existing token snapshot differs: {commit}')
        if not notice.exists() or notice.read_bytes() != license_bytes:
            raise ValueError('Existing license notice differs')
    else:
        raw_path = store_raw(out, LITE_PATH, b)
        atomic_write(path, gzip.compress(content, mtime=0))
        atomic_write(notice, license_bytes)
        save_manifest(manifest_path, record('LiteLLM', f'https://github.com/BerriAI/litellm/blob/{commit}/{LITE_PATH}', b, len(rows), path, collected, source_commit=commit, catalog_commit_at=commit_at, collection_kind=kind, excluded=excluded, upstream_license_file=str(notice.relative_to(ROOT)), upstream_license_sha256=hash_bytes(license_bytes), raw_file=str(raw_path.relative_to(ROOT)), normalization_version='1.1'))
    return content


def collect_tokens():
    # Query the latest commit affecting the price file, not an unrelated repository revision.
    url = 'https://api.github.com/repos/BerriAI/litellm/commits?path=' + LITE_PATH + '&per_page=1'
    info = json.loads(fetch(url))[0]
    commit = info['sha']
    commit_at = info['commit']['committer']['date']
    b = fetch(LITE_RAW + commit + '/' + LITE_PATH)
    license_bytes = fetch(LITE_RAW + commit + '/LICENSE')
    content = publish_token(b, license_bytes, commit, commit_at, kind='live_catalog_snapshot')
    atomic_write(DATA / 'tokens' / 'latest.csv', content)


def backfill_tokens(since: str, cadence: str, cache: Path):
    valid_day(since)
    ensure_lite_repo(cache)
    # First-parent history follows the mainline catalog; timestamps approximate catalog publication, never price effective time.
    history = git(cache, 'log', '--first-parent', '--format=%H%x09%cI', 'HEAD', '--', LITE_PATH).decode().splitlines()
    chosen = {}
    for line in history:
        sha, timestamp = line.split('\t', 1)
        instant = dt.datetime.fromisoformat(timestamp).astimezone(UTC)
        if instant.date().isoformat() < since:
            continue
        key = instant.date().isoformat() if cadence == 'daily' else f'{instant.isocalendar().year}-W{instant.isocalendar().week:02}'
        if key not in chosen or instant > chosen[key][0]:
            chosen[key] = (instant, sha, timestamp)
    if not chosen:
        raise ValueError('No historical commits found')
    for _, sha, timestamp in sorted(chosen.values()):
        if (DATA / 'tokens' / 'manifests' / f'{sha}.json').exists():
            continue
        b = git(cache, 'show', f'{sha}:{LITE_PATH}')
        license_bytes = git(cache, 'show', f'{sha}:LICENSE')
        # Canonical UTC timestamp to align with live API timestamps.
        stamp = dt.datetime.fromisoformat(timestamp).astimezone(UTC).isoformat(timespec='seconds').replace('+00:00','Z')
        publish_token(b, license_bytes, sha, stamp, kind=f'git_reconstruction_{cadence}')
        print(f'Backfilled {stamp} {sha}', flush=True)


def validate():
    events_path = DATA / 'events' / 'model_releases.csv'
    _, events = read_csv(events_path.read_bytes())
    unique(events, ['event_id'])
    for e in events:
        valid_day(e['announcement_date'])
        valid_url(e['source_url'])
        if e['event_type'] not in {'official_announcement', 'official_model_release'}:
            raise ValueError('Invalid event source or type')
    gpu_manifest = DATA / 'gpu' / 'manifest.json'
    if gpu_manifest.exists():
        entries = json.loads(gpu_manifest.read_text())
        if {entry['file'] for entry in entries} != {f'data/gpu/{name}.csv' for name in ['observed_index', 'reconstructed_index', 'model_history', 'latest_quotes']}:
            raise ValueError('GPU manifest does not cover all published tables')
        for entry in entries:
            path = ROOT / entry['file']
            b = path.read_bytes()
            if hash_bytes(b) != entry['file_sha256']:
                raise ValueError(f'GPU hash mismatch: {path}')
            if gzip.decompress((ROOT / entry['archive']).read_bytes()) != b:
                raise ValueError(f'GPU archive mismatch: {path}')
            if len(read_csv(b)[1]) != entry['rows']:
                raise ValueError('GPU row count mismatch')
            raw = gzip.decompress((ROOT / entry['raw_file']).read_bytes())
            if hash_bytes(raw) != entry['source_sha256']:
                raise ValueError('GPU raw source checksum mismatch')
            expected = csv_bytes(GPU_HISTORY_FIELDS, gpu_history(raw)) if path.name == 'model_history.csv' else raw
            if b != expected:
                raise ValueError('GPU normalized table differs from preserved source')
        gpu_index((DATA/'gpu/observed_index.csv').read_bytes(), historical=False)
        gpu_index((DATA/'gpu/reconstructed_index.csv').read_bytes(), historical=True)
        gpu_quotes((DATA/'gpu/latest_quotes.csv').read_bytes())
        _, model_rows = read_csv((DATA/'gpu/model_history.csv').read_bytes())
        unique(model_rows, ['gpu_id', 'source', 'week_start'])
        for r in model_rows:
            valid_week(r['week_start'])
            count(r['providers'], positive=True)
            if r['source'] not in {'gpueconomy', 'skypilot-catalog'}:
                raise ValueError('Unknown history provenance')
            numeric(r['median_usd_per_gpu_hour'], positive=True)
            numeric(r['min_usd_per_gpu_hour'], positive=True)
            if r['rounding_note'] != median_rounding_note(r['min_usd_per_gpu_hour'], r['median_usd_per_gpu_hour']):
                raise ValueError('Incorrect median-rounding annotation')
    broad_manifest = DATA / 'broadrouter' / 'manifest.json'
    if broad_manifest.exists():
        entry = json.loads(broad_manifest.read_text())
        b = (ROOT / entry['file']).read_bytes()
        raw = gzip.decompress((ROOT / entry['raw_file']).read_bytes())
        if hash_bytes(b) != entry['file_sha256'] or hash_bytes(raw) != entry['source_sha256']:
            raise ValueError('BroadRouter checksum mismatch')
        rows, quality = broadrouter_rows(raw)
        if b != csv_bytes(BROADROUTER_FIELDS, rows) or len(rows) != entry['rows'] or entry['quality'] != quality:
            raise ValueError('BroadRouter normalized table or quality counts differ from source')
    snapshots = list((DATA/'tokens/manifests').glob('*.json'))
    for file in snapshots:
        entry = json.loads(file.read_text())
        path = ROOT / entry['file']
        if hash_bytes(path.read_bytes()) != entry['file_sha256']:
            raise ValueError(f'Token hash mismatch: {path}')
        if hash_bytes((ROOT / entry['upstream_license_file']).read_bytes()) != entry['upstream_license_sha256']:
            raise ValueError('License hash mismatch')
        content = gzip.decompress(path.read_bytes())
        _, rows = read_csv(content)
        raw = gzip.decompress((ROOT / entry['raw_file']).read_bytes())
        if hash_bytes(raw) != entry['source_sha256']:
            raise ValueError('Token raw source checksum mismatch')
        expected_rows, expected_exclusions = token_rows(raw, entry['source_commit'], entry['catalog_commit_at'])
        if content != csv_bytes(TOKEN_FIELDS, expected_rows) or expected_exclusions != entry['excluded']:
            raise ValueError('Token normalized data differ from preserved catalog')
        if len(rows) != entry['rows']:
            raise ValueError('Token row count mismatch')
        unique(rows, ['model_key'])
        for r in rows:
            numeric(r['input_usd_per_million_tokens'])
            numeric(r['output_usd_per_million_tokens'])
            if r['source_commit'] != entry['source_commit']:
                raise ValueError('Token provenance mismatch')
    latest = DATA/'tokens/latest.csv'
    if latest.exists():
        _, rows = read_csv(latest.read_bytes())
        sha = rows[0]['source_commit']
        if latest.read_bytes() != gzip.decompress((DATA/'tokens/snapshots'/f'{sha}.csv.gz').read_bytes()):
            raise ValueError('Latest token data differs from archived snapshot')
    print(f'PASS: {len(events)} events; GPU data present={gpu_manifest.exists()}; BroadRouter data present={broad_manifest.exists()}; {len(snapshots)} token snapshots')


def summarize():
    lines = ['# Dataset status', '', 'Generated from files in this repository. Dates are source observation/catalog dates, not necessarily price effective dates.', '', '| Dataset | Rows/snapshots | Earliest | Latest |', '|---|---:|---|---|']
    for name in ['observed_index', 'reconstructed_index', 'model_history']:
        path = DATA/'gpu'/f'{name}.csv'
        if path.exists():
            _, rows = read_csv(path.read_bytes())
            days = [r['week_start'] for r in rows]
            lines.append(f'| [GPU {name}](../data/gpu/{name}.csv) | {len(rows)} | {min(days)} | {max(days)} |')
        else:
            lines.append(f'| GPU {name} | 0 | — | — |')
    quotes = DATA/'gpu/latest_quotes.csv'
    if quotes.exists():
        _, rows = read_csv(quotes.read_bytes())
        stamps = [r['scraped_at'] for r in rows if r['scraped_at']]
        days = sorted(s[:10] for s in stamps)
        lines.append(f'| [Current GPU quotes](../data/gpu/latest_quotes.csv) | {len(rows)} | {days[0] if days else "—"} | {days[-1] if days else "—"} |')
    else:
        lines.append('| Current GPU quotes | 0 | — | — |')
    manifests = [json.loads(p.read_text()) for p in (DATA/'tokens/manifests').glob('*.json')]
    dates = [dt.datetime.fromisoformat(m['catalog_commit_at'].replace('Z','+00:00')).astimezone(UTC).date().isoformat() for m in manifests]
    lines.append(f'| [Token catalog snapshots](../data/tokens/) | {len(manifests)} | {min(dates) if dates else "—"} | {max(dates) if dates else "—"} |')
    broad_manifest = DATA / 'broadrouter' / 'manifest.json'
    if broad_manifest.exists():
        quality = json.loads(broad_manifest.read_text())['quality']
        lines.append(f'| [BroadRouter archived observations](../data/broadrouter/observations.csv) | {quality["rows"]} | {quality["first_observation"]} | {quality["last_observation"]} |')
    else:
        lines.append('| BroadRouter archived observations | 0 | — | — |')
    _, events = read_csv((DATA/'events/model_releases.csv').read_bytes())
    dates = [e['announcement_date'] for e in events]
    lines.append(f'| [Curated announcements](../data/events/model_releases.csv) | {len(events)} | {min(dates)} | {max(dates)} |')
    lines += ['', 'Zero means not collected, not a zero market price. The event list is a non-exhaustive seed. Historical and directly observed GPU series are separate.']
    atomic_write(ROOT/'docs/status.md', ('\n'.join(lines)+'\n').encode())


def main():
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest='command', required=True)
    collect = sub.add_parser('collect')
    collect.add_argument('--sources', nargs='+', choices=['gpu', 'broadrouter', 'tokens'], default=['gpu', 'broadrouter', 'tokens'])
    collect.add_argument('--source-dir', type=Path, help='Import exact saved files; use --sources gpu broadrouter (LiteLLM needs commit provenance).')
    for command in ['collect-gpu', 'collect-broadrouter']:
        cmd = sub.add_parser(command)
        cmd.add_argument('--source-dir', type=Path)
    sub.add_parser('collect-tokens')
    sub.add_parser('validate')
    sub.add_parser('status')
    backfill = sub.add_parser('backfill-tokens')
    backfill.add_argument('--since', default='2023-10-01')
    backfill.add_argument('--cadence', choices=['daily','weekly'], default='weekly')
    backfill.add_argument('--cache', type=Path, default=ROOT/'.cache/litellm.git')
    args = parser.parse_args()
    if args.command == 'collect':
        if args.source_dir is not None and 'tokens' in args.sources:
            parser.error('--source-dir supports gpu and broadrouter; LiteLLM must be pinned to a verified commit')
        for source in args.sources:
            if source == 'gpu':
                collect_gpu(args.source_dir)
            elif source == 'broadrouter':
                collect_broadrouter(args.source_dir)
            else:
                collect_tokens()
        validate()
        summarize()
    elif args.command == 'collect-gpu':
        collect_gpu(args.source_dir)
        validate()
        summarize()
    elif args.command == 'collect-broadrouter':
        collect_broadrouter(args.source_dir)
        validate()
        summarize()
    elif args.command == 'collect-tokens':
        collect_tokens()
        validate()
        summarize()
    elif args.command == 'backfill-tokens':
        backfill_tokens(args.since, args.cadence, args.cache)
        validate()
        summarize()
    elif args.command == 'validate':
        validate()
    else:
        summarize()

if __name__ == '__main__':
    main()
