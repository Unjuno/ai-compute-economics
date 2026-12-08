"""CP50 bounded public Coin Metrics capture into a NEW scratch cache.

One catalog, one fixed-window timeseries, optionally one reduced-metric retry
after an HTTP failure. No authentication, inference, pagination or paid access.
Never run against a frozen collection directory. Python standard library.
"""
import argparse
import datetime as dt
from hashlib import sha256
import json
from pathlib import Path
import urllib.error
import urllib.parse
import urllib.request

BASE = "https://community-api.coinmetrics.io/v4/"
METRICS = ("HashRate", "PriceUSD", "DiffMean", "RevUSD")
MAX_BYTES = 2_000_000


def stamp():
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="microseconds").replace("+00:00", "Z")


def url_for(kind, metrics):
    if kind == "catalog":
        return BASE + "catalog-v2/asset-metrics?" + urllib.parse.urlencode({"assets": "btc", "metrics": ",".join(metrics), "format": "json", "page_size": 100})
    return BASE + "timeseries/asset-metrics?" + urllib.parse.urlencode({"assets": "btc", "metrics": ",".join(metrics), "frequency": "1d", "start_time": "2026-12-01", "end_time": "2026-12-07", "page_size": 100})


def capture(cache, kind, metrics):
    cache = cache.resolve()
    repository = Path(__file__).resolve().parents[2]
    if cache == repository or repository in cache.parents:
        raise ValueError("Use an external acquisition cache")
    cache.mkdir(parents=True, exist_ok=True)
    output = cache / (kind + ".receipt.json")
    raw_path = cache / (kind + ".json")
    if output.exists() or raw_path.exists():
        raise ValueError("Preserve existing capture; no overwrite or repeated request")
    if not metrics or any(m not in METRICS for m in metrics) or len(set(metrics)) != len(metrics):
        raise ValueError("Unsupported or repeated metric")
    if kind != "catalog" and not (cache / "catalog.receipt.json").exists():
        raise ValueError("Catalog availability must be checked first")
    if kind == "timeseries_retry":
        previous = json.loads((cache / "timeseries.receipt.json").read_bytes())
        if previous["status"] != "http_error_captured" or not set(metrics) < set(previous["metrics"]):
            raise ValueError("Only one strictly reduced-metric retry after original HTTP failure")
    url = url_for(kind, metrics)
    receipt = {"request_id": kind, "url": url, "metrics": metrics, "started_utc": stamp(), "finished_utc": None,
               "http_status": None, "status": "transport_error", "body_sha256": None, "body_bytes": None,
               "body_file": None, "error_code": None, "response_headers": {}, "maximum_bytes": MAX_BYTES,
               "timeout_seconds": 25, "source_period": None if kind == "catalog" else ["2026-12-01", "2026-12-07"],
               "license": "Coin Metrics Community CC BY-NC 4.0", "authentication": "none"}
    try:
        request = urllib.request.Request(url, headers={"User-Agent": "AI-Compute-Economics/CP50 bounded public research", "Accept": "application/json"})
        try:
            response = urllib.request.urlopen(request, timeout=25)
        except urllib.error.HTTPError as error:
            response = error
        with response:
            receipt["http_status"] = response.status
            receipt["response_url"] = response.geturl()
            if receipt["response_url"] != url:
                raise ValueError("Unexpected redirect")
            body = response.read(MAX_BYTES + 1)
            if len(body) > MAX_BYTES:
                raise ValueError("Response exceeded byte cap")
            receipt["response_headers"] = {name: response.headers.get(name) for name in ["Date", "ETag", "Last-Modified", "Content-Type"] if response.headers.get(name)}
        with raw_path.open("xb") as handle:
            handle.write(body)
        receipt.update({"body_sha256": sha256(body).hexdigest(), "body_bytes": len(body), "body_file": raw_path.name,
                        "status": "captured" if receipt["http_status"] == 200 else "http_error_captured"})
        parsed = json.loads(body)
        receipt["top_level_keys"] = sorted(parsed) if isinstance(parsed, dict) else []
        receipt["returned_rows"] = len(parsed.get("data", [])) if isinstance(parsed, dict) else None
        receipt["pagination_present"] = bool(parsed.get("next_page_token") or parsed.get("next_page_url")) if isinstance(parsed, dict) else None
    except (OSError, ValueError, TypeError) as error:
        receipt["error_code"] = type(error).__name__
    receipt["finished_utc"] = stamp()
    with output.open("x", encoding="utf-8") as handle:
        json.dump(receipt, handle, indent=2, ensure_ascii=False)
        handle.write("\n")
    return receipt


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", required=True, type=Path)
    parser.add_argument("--kind", required=True, choices=["catalog", "timeseries", "timeseries_retry"])
    parser.add_argument("--metrics", default=",".join(METRICS))
    args = parser.parse_args()
    print(json.dumps(capture(args.cache, args.kind, args.metrics.split(",")), indent=2))
