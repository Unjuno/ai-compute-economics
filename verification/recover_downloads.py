"""Recover authorized public source snapshots; no private or generated data."""
from pathlib import Path
import concurrent.futures
import datetime as dt
import hashlib
import json
import urllib.request

ROOT = Path(__file__).resolve().parent
SOURCES = {
    'price-index-history.csv': ('https://gpueconomy.com/price-index-history.csv', 'a8908fb28dfd9f959cea2f6c78adc7af928ec364f4b1736c7a76c9cb63d450b9'),
    'price-index.csv': ('https://gpueconomy.com/price-index.csv', '0bfd8c4875e6182a2b5f9f8167064e5d48616a2b6d0592e75e8e440e67002dc6'),
    'history.json': ('https://gpueconomy.com/history.json', '70accc827c06640a9b69c42881a6bbdd5f6b39922590a70ff4d80690dc0a42ea'),
    'prices.csv': ('https://gpueconomy.com/prices.csv', '2153dd1a9405fd68b627bcd975b0e26244d0ed93e4c6093fd037be2c97992e0c'),
    'price-index.json': ('https://gpueconomy.com/price-index.json', '1aca2135a1ce3be34af946445adcd6434fa4bfdabe25da8faf6a029734841082'),
    'prices.json': ('https://gpueconomy.com/prices.json', 'a3c7c0a378b5479998abcdac747bdfc4a68317bb313c9f5efac6bd768570a62a'),
    'llm-api-price-history.json': ('https://broadrouter.com/data/llm-api-price-history.json', '9f6b532edf33f728d67e55700c7fb70601b782b3e976706c78274bb2d86ccb0b'),
    'llm-api-price-history.csv': ('https://broadrouter.com/data/llm-api-price-history.csv', '3a967d9e38f8c6a8987d2bc5a1fba1f3e81e8610b2a61815b1a195d387fb8d40'),
}
RECEIPT_HASHES = {
    37: 'ae93fb2fed14f0539fdb050804a8bcd95832b6ae23798bce0837ad0c96a516e1',
    38: 'cba52f4cc3c5d4c59ca16a4cc109db1ccb4967d64ee0344e0bf620bc8ba5e024',
    39: 'dad640a77d1f3a656d259c0e78b60bab7bd14fcf4d746329b4acb374363fb385',
    40: 'de204dcfc6fc7e3f627a24efd2e126487f8876f577c4e482ae0299239abe7e3c',
    41: '719b4e270c1928d3b34da711ef7b766169b1a7aec0201263a8f3de75246b4b52',
    42: 'c015a59dfe0b065d83ef8490d1d69aa6a114f81b95d0c78168d59aaef1996491',
    43: 'f7d43229e3a7407c4e248c00fe8a244262b71cf80d83b628c91d3e780949fc52',
    44: '73b9e558ab4bd82f9d491e96ced3aefe1a9d0de2eff6bd9a457295a68ecb43a9',
    45: '0afda3cc156276635a4ee514054446c52ce8fee76ee939be147faf8cefa5f53e',
    46: 'a9e1ac569028b14113b627837b3c06dd2b395c272bbed20dc067e83fcfecebfa',
    47: '67eb36f704080fb4b6accd65ed7c1b610b53c63f4df916d2b99772fc090a50a1',
    48: '01a97159151ff1259ff93d5016a939bd6dcf1696acf8689293ceac72b443b744',
    49: '16d4353836a3d066846c2222d61e099c48499771c4edb6f25db448f417bca4a7',
}
for week, digest in RECEIPT_HASHES.items():
    name = f'2026-W{week}.csv'
    SOURCES['receipts/' + name] = ('https://gpueconomy.com/price-index/receipts/' + name, digest)


def fetch(item):
    name, (url, original_digest) = item
    try:
        request = urllib.request.Request(url, headers={'User-Agent': 'ai-compute-economics/0.3 (public data audit)'})
        with urllib.request.urlopen(request, timeout=35) as response:
            raw = response.read()
            status, content_type = response.status, response.headers.get('Content-Type')
        path = ROOT / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
        digest = hashlib.sha256(raw).hexdigest()
        return {'url': url, 'filename': name, 'path': str(path), 'status': status,
                'content_type': content_type, 'bytes': len(raw), 'sha256': digest,
                'previous_sha256': original_digest, 'matches_previous_download': digest == original_digest,
                'retrieved_at_utc': dt.datetime.now(dt.timezone.utc).isoformat()}
    except Exception as error:
        return {'url': url, 'filename': name, 'error': str(error),
                'previous_sha256': original_digest, 'attempted_at_utc': dt.datetime.now(dt.timezone.utc).isoformat()}


if __name__ == '__main__':
    records = list(concurrent.futures.ThreadPoolExecutor(max_workers=5).map(fetch, SOURCES.items()))
    (ROOT / 'source_manifest.json').write_text(json.dumps({'recovery': True, 'files': records}, indent=2) + '\n')
    print(json.dumps(records, indent=2), flush=True)
