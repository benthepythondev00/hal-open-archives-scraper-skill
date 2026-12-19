#!/usr/bin/env python3
"""Run the HAL Open Archives Scraper Apify Actor from the command line.

Standard library only. Prints publication rows as JSON. Use --dry-run to see
the exact request and cost cap without making a paid call. The optional local
filters (--contains, --url-host, --document-id) filter the rows returned by the
Actor and do not increase the charge.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request

ACTOR = "benthepythondev~hal-open-archives-scraper"
API_BASE = "https://api.apify.com/v2"
PRICE_PER_RESULT_USD = 0.002
START_PRICE_USD = 0.00005
MAX_RESULTS_LIMIT = 1000


def build_payload(args: argparse.Namespace) -> dict:
    query = (args.query or "").strip()
    if not query:
        raise ValueError(
            "--query must be non-empty; an empty or omitted query returns HAL's "
            "unfiltered archive order, and a whitespace-only query fails the run"
        )
    if not 1 <= args.max_results <= MAX_RESULTS_LIMIT:
        raise ValueError(
            f"--max-results must be between 1 and {MAX_RESULTS_LIMIT}; the Actor "
            "clamps maxResults to 1 through 1000"
        )
    return {"query": query, "maxResults": args.max_results}


def cost_cap(payload: dict, max_charge_usd: float | None) -> float:
    if max_charge_usd is not None:
        if max_charge_usd <= 0:
            raise ValueError("--max-charge-usd must be greater than 0")
        return round(max_charge_usd, 5)
    estimate = payload["maxResults"] * PRICE_PER_RESULT_USD + START_PRICE_USD
    return round(max(START_PRICE_USD, estimate), 5)


def local_filters(
    rows: list,
    contains: str = "",
    url_host: str = "",
    document_id: str = "",
) -> list:
    needle = (contains or "").strip().lower()
    wanted_host = (url_host or "").strip().lower()
    wanted_doc = (document_id or "").strip()
    kept = []
    for row in rows:
        if wanted_doc and str(row.get("document_id") or "") != wanted_doc:
            continue
        if wanted_host:
            host = urllib.parse.urlparse(str(row.get("publication_url") or "")).netloc.lower()
            if host != wanted_host:
                continue
        if needle:
            haystack = " ".join(
                str(row.get(key) or "") for key in ("label", "publication_url", "document_id")
            ).lower()
            if needle not in haystack:
                continue
        kept.append(row)
    return kept


def run_request(payload: dict, cap: float, timeout: int, token: str,
                base: str = API_BASE) -> list:
    query = urllib.parse.urlencode({"timeout": timeout, "maxTotalChargeUsd": cap})
    url = f"{base}/acts/{ACTOR}/run-sync-get-dataset-items?{query}"
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        method="POST",
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "hal-open-archives-scraper-skill/1.0",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout + 30) as resp:
            body = resp.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")[:600]
        raise RuntimeError(f"Apify API HTTP {exc.code}: {detail}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Apify API request failed: {exc.reason}") from exc
    data = json.loads(body) if body.strip() else []
    if not isinstance(data, list):
        raise RuntimeError(f"unexpected Apify response: {body[:400]}")
    return data


def parse_args(argv: list[str]) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="Run the HAL Open Archives Scraper Apify Actor and print JSON publication rows.",
        epilog=(
            "Cost: $0.002 per returned publication plus a $0.00005 Actor Start event on "
            "the Apify Free plan at 512 MB. Send a non-empty query: an empty or omitted "
            "query returns HAL's unfiltered archive order, and a whitespace-only query "
            "fails the run. A run with zero matching rows fails and pushes no row."
        ),
    )
    p.add_argument("--query", required=True,
                   help="HAL search expression or keywords, e.g. 'climate' or "
                        "'docType_s:THESE AND \"machine learning\"'.")
    p.add_argument("--max-results", type=int, default=3,
                   help="Maximum publication rows to request (1-1000, default 3).")
    p.add_argument("--contains", default="",
                   help="Local filter: keep rows whose label, URL or document_id contains this text.")
    p.add_argument("--url-host", default="",
                   help="Local filter: keep rows whose publication_url host equals this value, "
                        "e.g. 'theses.hal.science' or 'hal.science'.")
    p.add_argument("--document-id", default="",
                   help="Local filter: keep the row with this exact HAL document_id.")
    p.add_argument("--max-charge-usd", type=float,
                   help="Explicit maxTotalChargeUsd cap. Default is maxResults * $0.002 + $0.00005.")
    p.add_argument("--timeout", type=int, default=300,
                   help="Apify run timeout in seconds (default 300).")
    p.add_argument("--token", default=None,
                   help="Apify API token. Defaults to the APIFY_TOKEN environment variable.")
    p.add_argument("--dry-run", action="store_true",
                   help="Print the request body and cost cap without calling Apify.")
    p.add_argument("--output", default=None,
                   help="Write the returned JSON rows to this file.")
    return p.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(sys.argv[1:] if argv is None else argv)
    try:
        payload = build_payload(args)
        estimate = round(payload["maxResults"] * PRICE_PER_RESULT_USD + START_PRICE_USD, 5)
        cap = cost_cap(payload, args.max_charge_usd)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    if args.dry_run:
        print(json.dumps({
            "dry_run": True,
            "actor": ACTOR,
            "body": payload,
            "max_total_charge_usd": cap,
            "estimated_cost_usd": estimate,
            "local_filters": {
                "contains": (args.contains or "").strip(),
                "url_host": (args.url_host or "").strip(),
                "document_id": (args.document_id or "").strip(),
            },
            "note": (
                "The Actor charges $0.002 per returned result plus a $0.00005 Actor "
                "Start event on the Apify Free plan at 512 MB. Send a non-empty query: "
                "an empty or omitted query returns HAL's unfiltered archive order, and "
                "a whitespace-only query fails the run. A run with zero matching rows "
                "fails without pushing a row and still bills the start event. "
                "maxResults is 1 to 1000. Local filters run after the paid Actor call "
                "and do not add cost."
            ),
        }, indent=2))
        return 0

    token = args.token or os.environ.get("APIFY_TOKEN")
    if not token:
        print("error: set APIFY_TOKEN or pass --token", file=sys.stderr)
        return 2
    try:
        rows = run_request(payload, cap, args.timeout, token)
    except RuntimeError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    rows = local_filters(rows, args.contains, args.url_host, args.document_id)
    text = json.dumps(rows, indent=2, ensure_ascii=False)
    if args.output:
        with open(args.output, "w", encoding="utf-8") as fh:
            fh.write(text + "\n")
        print(f"wrote {len(rows)} rows to {args.output}", file=sys.stderr)
    else:
        print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
