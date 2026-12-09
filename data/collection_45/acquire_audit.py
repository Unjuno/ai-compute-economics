"""Bounded, unauthenticated CP45 availability probes; raw bodies stay in a cache.

Replay into NEW directories. This does not refresh a frozen collection and does
not establish historical prices, effective dates, license grants or paid rates.
Python 3.11+ standard library; no credentials or paid API calls.
"""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import urllib.error
import urllib.parse
import urllib.request

MAX_BYTES = 8 * 1024 * 1024
TIMEOUT_SECONDS = 25
USER_AGENT = "AI Compute Economics bounded public-source research"


def now():
    return datetime.now(timezone.utc).isoformat()


def azure_url(product):
    query = (
        f"productName eq '{product}' and armRegionName eq 'eastus' "
        "and priceType eq 'Consumption'"
    )
    return "https://prices.azure.com/api/retail/prices?" + urllib.parse.urlencode(
        {"api-version": "2023-01-01-preview", "currencyCode": "USD", "$filter": query}
    )


REQUESTS = [
    ("aws_version_index", "data", "https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/AmazonBedrock/index.json"),
    ("azure_wrong_service_filter", "data", "https://prices.azure.com/api/retail/prices?api-version=2023-01-01-preview&currencyCode=USD&%24filter=serviceName%20eq%20%27Azure%20OpenAI%27%20and%20armRegionName%20eq%20%27eastus%27"),
    ("azure_openai_eastus", "data", azure_url("Azure OpenAI")),
    ("azure_openai_gpt5_eastus", "data", azure_url("Azure OpenAI GPT5")),
    ("google_catalog_unauthenticated_probe", "access_probe", "https://cloudbilling.googleapis.com/v1/services?pageSize=1"),
    ("aws_manual_download_docs", "documentation", "https://docs.aws.amazon.com/awsaccountbilling/latest/aboutv2/using-the-aws-price-list-bulk-api-fetching-price-list-files-manually.html"),
    ("aws_version_index_docs", "documentation", "https://docs.aws.amazon.com/awsaccountbilling/latest/aboutv2/service-version-index-file-for-aws-service.html"),
    ("aws_price_list_scope_docs", "documentation", "https://docs.aws.amazon.com/awsaccountbilling/latest/aboutv2/price-changes.html"),
    ("azure_retail_api_docs", "documentation", "https://learn.microsoft.com/en-us/rest/api/cost-management/retail-prices/azure-retail-prices"),
    ("azure_openai_faq", "documentation", "https://learn.microsoft.com/en-us/azure/foundry-classic/openai/faq"),
    ("google_catalog_setup_docs", "documentation", "https://docs.cloud.google.com/billing/v1/how-tos/catalog-api"),
    ("google_catalog_skus_docs", "documentation", "https://docs.cloud.google.com/billing/docs/reference/rest/v1/services.skus/list"),
    ("google_pricing_api_docs", "documentation", "https://docs.cloud.google.com/billing/docs/reference/pricing-api/rest"),
    ("google_vertex_pricing_page", "pricing_context", "https://cloud.google.com/vertex-ai/generative-ai/pricing"),
    ("google_gemini_developer_pricing_page", "pricing_context", "https://ai.google.dev/gemini-api/docs/pricing"),
]


def fetch(request_id, kind, url, cache):
    result = {
        "request_id": request_id, "kind": kind, "url": url,
        "started_utc": now(), "finished_utc": None,
        "http_status": None, "status": "transport_error",
        "bytes": None, "sha256": None, "cache_filename": None,
        "response_headers": {}, "error": None,
    }
    body = None
    response = None
    try:
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        try:
            response = urllib.request.urlopen(req, timeout=TIMEOUT_SECONDS)
        except urllib.error.HTTPError as exc:
            response = exc
        with response:
            result["http_status"] = response.status
            result["resolved_url"] = response.geturl()
            result["response_headers"] = {
                name: response.headers.get(name)
                for name in ["Date", "Last-Modified", "ETag", "Content-Type"]
                if response.headers.get(name) is not None
            }
            declared = response.headers.get("Content-Length")
            if declared and int(declared) > MAX_BYTES:
                raise ValueError("declared response exceeds byte cap")
            body = response.read(MAX_BYTES + 1)
            if len(body) > MAX_BYTES:
                raise ValueError("response exceeds byte cap")
        result["status"] = "captured" if result["http_status"] == 200 else "http_error_captured"
        result["bytes"] = len(body)
        result["sha256"] = sha256(body).hexdigest()
        result["cache_filename"] = request_id + ".body"
        (cache / result["cache_filename"]).write_bytes(body)
        if kind in {"data", "access_probe"}:
            parsed = json.loads(body)
            result["json_keys"] = sorted(parsed)
            if "Items" in parsed:
                items = parsed["Items"]
                result["observed"] = {
                    "count_field": parsed.get("Count"), "item_count": len(items),
                    "next_page_present": bool(parsed.get("NextPageLink")),
                    "complete_for_exact_filter": not bool(parsed.get("NextPageLink")),
                    "unit_counts": dict(sorted(Counter(x.get("unitOfMeasure") for x in items).items())),
                    "product_names": sorted({x.get("productName") for x in items}),
                    "service_names": sorted({x.get("serviceName") for x in items}),
                    "currency_codes": sorted({x.get("currencyCode") for x in items}),
                    "regions": sorted({x.get("armRegionName") for x in items}),
                    "meter_ids": len({x.get("meterId") for x in items}),
                    "sku_ids": len({x.get("skuId") for x in items}),
                    "zero_retail_price_rows": sum(x.get("retailPrice") == 0 for x in items),
                    "effective_start_min": min((x.get("effectiveStartDate") for x in items if x.get("effectiveStartDate")), default=None),
                    "effective_start_max": max((x.get("effectiveStartDate") for x in items if x.get("effectiveStartDate")), default=None),
                    "missing_effective_start_rows": sum(not x.get("effectiveStartDate") for x in items),
                }
            elif "versions" in parsed:
                result["observed"] = {
                    "offer_code": parsed.get("offerCode"),
                    "current_version": parsed.get("currentVersion"),
                    "publication_date": parsed.get("publicationDate"),
                    "version_count": len(parsed["versions"]),
                }
            elif "error" in parsed:
                result["observed"] = {
                    "api_error_code": parsed["error"].get("code"),
                    "api_error_status": parsed["error"].get("status"),
                    "api_error_message": parsed["error"].get("message"),
                }
    except Exception as exc:
        result["error"] = type(exc).__name__ + ": " + str(exc)[:300]
        if result["status"] == "captured":
            result["status"] = "captured_parse_error"
    result["finished_utc"] = now()
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, required=True, help="New scratch directory for full source bodies")
    parser.add_argument("--output", type=Path, required=True, help="New receipt file; refuses overwrite")
    args = parser.parse_args()
    if args.cache.exists() or args.output.exists():
        raise SystemExit("Use new cache/output paths; existing evidence must not be overwritten.")
    args.cache.mkdir(parents=True)
    rows = []
    for request_id, kind, url in REQUESTS:
        row = fetch(request_id, kind, url, args.cache)
        rows.append(row)
        print(json.dumps({"request_id": request_id, "status": row["status"], "http_status": row["http_status"], "bytes": row["bytes"]}), flush=True)
        if request_id == "aws_version_index" and row["status"] == "captured":
            data = json.loads((args.cache / row["cache_filename"]).read_bytes())
            version = data["currentVersion"]
            relative = data["versions"][version]["offerVersionUrl"]
            if not relative.startswith("/offers/v1.0/aws/AmazonBedrock/") or not relative.endswith("/index.json"):
                raise ValueError("unexpected AWS version path")
            regional_url = "https://pricing.us-east-1.amazonaws.com" + relative[:-len("/index.json")] + "/us-east-1/index.json"
            regional = fetch("aws_current_us_east_1", "data", regional_url, args.cache)
            rows.append(regional)
            if regional["status"] == "captured":
                d = json.loads((args.cache / regional["cache_filename"]).read_bytes())
                rates = [p for terms in d.get("terms", {}).get("OnDemand", {}).values() for term in terms.values() for p in term.get("priceDimensions", {}).values()]
                regional["observed"] = {
                    "offer_code": d.get("offerCode"), "version": d.get("version"),
                    "publication_date": d.get("publicationDate"),
                    "product_count": len(d.get("products", {})), "on_demand_rate_count": len(rates),
                    "unit_counts": dict(sorted(Counter(x.get("unit") for x in rates).items())),
                    "attribute_names": sorted({k for product in d.get("products", {}).values() for k in product.get("attributes", {})}),
                    "products_with_modelId_attribute": sum("modelId" in product.get("attributes", {}) for product in d.get("products", {}).values()),
                }
            print(json.dumps({"request_id": regional["request_id"], "status": regional["status"], "http_status": regional["http_status"], "bytes": regional["bytes"]}), flush=True)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "schema_version": 1, "scope": "CP45 bounded provider availability audit",
        "request_count": len(rows), "maximum_request_count": len(REQUESTS) + 1,
        "maximum_bytes_per_response": MAX_BYTES, "timeout_seconds_per_request": TIMEOUT_SECONDS,
        "retries": 0, "pagination_policy": "one page per Azure filter; incompleteness retained if a next link is present",
        "authorization": "No authentication, credentials, paid contracts or inference calls used.",
        "raw_bodies_in_repository": False,
        "raw_policy": "Raw bodies held in local acquisition cache only; public receipts do not grant redistribution rights.",
        "requests": rows,
    }
    with args.output.open("x", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2, ensure_ascii=False)
        handle.write("\n")


if __name__ == "__main__":
    main()
