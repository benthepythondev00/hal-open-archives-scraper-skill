---
name: hal-open-archives-scraper
description: Search HAL Open Science (CNRS French academic repository) through the HAL Open Archives Scraper Apify Actor and return structured rows with HAL document IDs, full citation labels and canonical HAL or DOI URLs. Use for French academic papers, open access preprints and theses, CNRS research records, author or laboratory publication lists, bibliography backfills and literature review datasets.
---

# HAL Open Archives Scraper

## What this skill does

HAL Open Archives Scraper queries the public [HAL Open Science API](https://api.archives-ouvertes.fr/search/) (`GET /search/`, Apache Solr syntax, JSON) through the [HAL Open Archives Scraper Apify Actor](https://apify.com/benthepythondev/hal-open-archives-scraper) and returns one flat row per publication: the HAL document ID, HAL's citation line, the canonical publication URL, the source name and a run timestamp.

HAL is France's national open-access archive, run by CNRS. On 2026-12-19 it held 4,794,696 records, including 192,834 theses (`docType_s:THESE`), 2,295,614 journal articles (`docType_s:ART`) and 1,108,963 conference papers (`docType_s:COMM`).

Use it when a task asks for French academic papers, CNRS or HAL records, open access preprints and theses, one author's or laboratory's publications, or a clean bibliography dataset in JSON, CSV or Excel. The Actor returns citation rows only. Title, authors, abstract, year, document type and PDF links are not separate columns; for those, query the HAL API directly with `fl` as shown in [references/hal-api.md](references/hal-api.md).

## Output fields

| Field | Type | Meaning | Example |
| --- | --- | --- | --- |
| `document_id` | string | HAL document ID (`docid`), stable across record versions | `922600` |
| `label` | string or null | HAL citation line: authors, title, journal or institution, year and identifiers, with HTML entities decoded and whitespace collapsed | `Hachani Samir. L'Avenir du contrôle par les pairs ... ⟨tel-00922600⟩` |
| `publication_url` | string or null | Canonical record URL on `hal.science` or a HAL portal, ending with a version suffix such as `v1` | `https://theses.hal.science/tel-00922600v1` |
| `source` | string | Always `HAL Open Science` | `HAL Open Science` |
| `scraped_at` | string | ISO 8601 UTC extraction timestamp | `2026-12-19T00:05:31.306948+00:00` |

Full source paths, cleaning rules and fields the Actor does not return are in [references/output-fields.md](references/output-fields.md).

## Setup

1. Get an Apify API token from [Apify Console](https://console.apify.com/account/integrations) and export it as `APIFY_TOKEN`, or sign in with the Apify CLI (`apify login`).
2. Install this skill:

```bash
npx skills add benthepythondev00/hal-open-archives-scraper-skill --skill hal-open-archives-scraper -y
```

3. Or connect to the Actor directly through the Apify MCP server:

`https://mcp.apify.com/?tools=benthepythondev/hal-open-archives-scraper`

## Cost rule

The Actor charges `$0.002` per returned result on the Apify Free plan (`$2.00` per 1,000 results) plus a `$0.00005` one-time Actor Start event at the default 512 MB memory. The live pricing record on 2026-12-19 also listed lower per-result prices on paid plans: `$0.0018` on Bronze, `$0.0017` on Silver and `$0.0016` on Gold, with the start event down to `$0.00004`. State the estimated cost before the first paid run (10 results is about `$0.02005`, 100 results is about `$0.20005`, 1,000 results is about `$2.00005`) and cap the run with `maxTotalChargeUsd`. The bundled script sets the cap from `--max-results` and accepts an explicit `--max-charge-usd`.

## Verified input limits and traps

These behaviors were checked against the live build and live HAL API on 2026-12-19:

1. `query` must be non-empty. When `query` is omitted or empty, the Actor removes the `q` parameter and returns the unfiltered archive order. A live run with `{"query": "", "maxResults": 1}` returned document `1057111` out of 4,794,696 records. Always send a query.
2. A whitespace-only `query` fails the run. A live run with `{"query": "   ", "maxResults": 1}` failed (run `ZLZ8yF5ym6T9qfBVe`). HAL answered HTTP 200 with `{"error":{"msg":"Error. See help : \/docs"}}` and no `response` object, so the Actor found zero rows. Trim queries before sending.
3. A query with zero matching records fails the run. A live run with `{"query": "docType_s:THESE AND \"zzzzqqqnoresult998877\"", "maxResults": 1}` failed (run `1Gb2PA9ksJOeCnjJd`). HAL returns HTTP 200 with an empty docs array, the Actor raises `HAL Open Science returned no matching records. Check the input filters and try again.`, pushes no row and still bills the start event.
4. `maxResults` is 1 to 1000 and the Actor clamps values outside that range. It sends `rows=<maxResults>` in one request and slices the response; there is no offset or pagination input. HAL accepts `rows` up to 10,000 and documents `start` and `cursorMark` for paging. For more than 1,000 rows, call the HAL API directly (see [references/hal-api.md](references/hal-api.md)).
5. `label` is a citation line, not parsed metadata. It is HTML-unescaped and whitespace-collapsed. Identifiers appear inside angle brackets such as `⟨NNT : 2017CNAM1161⟩` and `⟨tel-01815122⟩`, and the line may be in French. Parse `document_id` and `publication_url` instead of splitting `label` when you need stable keys.
6. `publication_url` host varies by portal. A 100-row `climate` sample included `hal.science`, `theses.hal.science`, `cnrs.hal.science`, `inria.hal.science`, `sciencespo.hal.science`, `brgm.hal.science`, `hal.inrae.fr` and other hosts. URLs end with a version suffix (`v1`, `v2`), while `document_id` stays stable across versions. Key your upserts on `document_id`.
7. HAL ID queries need the bare identifier. `halId_s:halshs-00910707v1` returned 0 records while `halId_s:halshs-00910707` returned 1. A record's canonical host is often a portal such as `theses.hal.science` or `shs.hal.science`, so a literal `hal.science/...` URL search can miss it.
8. Fielded Solr syntax passes through `query` unchanged. Verified counts on 2026-12-19: `docType_s:THESE` 192,834; `docType_s:ART` 2,295,614; `docType_s:THESE AND "machine learning"` 4,784; `authFullName_t:"Antoine Petit"` 85; `structName_t:CNRS` 401,691. Quote `docType_s:"OUV"` for books (127,841 records); bare `docType_s:OUV` returned 0.
9. The Actor README says HAL held 1,919,917 theses, which is 10 times the live `docType_s:THESE` facet count of 192,834 on 2026-12-19. Use the live API count for current totals.
10. The Actor retries transient failures twice directly, then through an Apify datacenter proxy and finally a French residential proxy if direct access is blocked. A failed upstream call after retries raises `HAL Open Science did not return a usable response after retries.` and pushes no rows.

## Quick start with the bundled script

The script uses only the Python standard library.

```bash
export APIFY_TOKEN=...
python3 skills/hal-open-archives-scraper/scripts/query_hal_open_archives.py \
  --query "climate" --max-results 3
```

Preview the request and cost cap without spending:

```bash
python3 skills/hal-open-archives-scraper/scripts/query_hal_open_archives.py \
  --query "docType_s:THESE AND \"open access\"" --max-results 2 --dry-run
```

Filter returned rows locally without another paid call:

```bash
python3 skills/hal-open-archives-scraper/scripts/query_hal_open_archives.py \
  --query "docType_s:THESE AND \"machine learning\"" --max-results 20 \
  --url-host theses.hal.science --contains privacy
```

Useful flags: `--query` (required, non-empty), `--max-results` (1 to 1000, default 3), `--contains` (case-insensitive text filter over label, URL and document ID), `--url-host` (exact publication URL host such as `theses.hal.science`), `--document-id` (exact HAL document ID), `--max-charge-usd 0.05`, `--timeout 300`, `--output rows.json`, `--token ...`. Run `--help` for the full list. Local filters only inspect the rows returned by the paid Actor call; they do not widen the upstream search.

## Actor inputs

The Actor reads two optional keys (see [references/actor-inputs.md](references/actor-inputs.md)):

| Key | Type | Default | Notes |
| --- | --- | --- | --- |
| `query` | string | `climate` | Passed to HAL as the `q` parameter. Supports keywords and Solr fielded syntax. Empty or omitted removes `q` and returns the unfiltered archive; whitespace-only fails the run. Prefilled with `climate`. |
| `maxResults` | integer | `3` | Clamped to 1 to 1000 in the Actor, sent to HAL as `rows` and applied as a slice. One request only; no offset input. |

Direct synchronous API example:

```bash
curl -sS -X POST \
  "https://api.apify.com/v2/acts/benthepythondev~hal-open-archives-scraper/run-sync-get-dataset-items?timeout=300&maxTotalChargeUsd=0.02005" \
  -H "Authorization: Bearer $APIFY_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"query":"climate","maxResults":10}'
```

The `maxTotalChargeUsd` cap goes in the URL query string, never in the JSON body. See [references/hal-api.md](references/hal-api.md) for HAL query syntax, portals, field selection, pagination, sorting, filters and facets.

## Workflow

1. Pick a specific HAL query. Start with plain keywords (`"climate"`) or a fielded expression (`docType_s:THESE AND "machine learning"`), and keep `maxResults` small (3 to 10) while confirming the matches.
2. State the cost estimate (`maxResults * $0.002 + $0.00005` on the Free plan) and keep the `maxTotalChargeUsd` cap.
3. Run the bundled script or call the Actor API. Never send an empty or whitespace-only query.
4. Use `--contains`, `--url-host` or `--document-id` to narrow returned rows locally, or filter the JSON yourself.
5. Key rows on `document_id` for deduplication. Keep `publication_url` for traceability back to the record.
6. For more than 1,000 rows or separate title, author, year, type and PDF fields, call the HAL API directly with `start` or `cursorMark` and `fl` (see [references/hal-api.md](references/hal-api.md)). For monitoring, save an Apify Task with your input and diff rows by `document_id` between runs.

## References

- [references/actor-inputs.md](references/actor-inputs.md): input keys, HAL request mapping, verified traps, errors and cost caps.
- [references/output-fields.md](references/output-fields.md): every output field with its HAL source path, cleaning rules, dropped fields and empty-run behavior.
- [references/hal-api.md](references/hal-api.md): HAL endpoints, Solr query syntax, parameters, field selection, pagination, verified counts and reuse notes.
- [examples/input-theses.json](examples/input-theses.json): runnable Actor input.
- [examples/real-sample-output.json](examples/real-sample-output.json): two rows returned by a live Actor run on 2026-12-19.

## Attribution

Built by Ben ([benthepythondev on Apify](https://apify.com/benthepythondev)). Live Actor, pricing and input schema: [HAL Open Archives Scraper on Apify](https://apify.com/benthepythondev/hal-open-archives-scraper). Related Apify Actors: [DataCite DOI Scraper](https://apify.com/benthepythondev/datacite-doi-scraper), [Crossref Funders Scraper](https://apify.com/benthepythondev/crossref-funders-scraper), [Open ER API Scraper](https://apify.com/benthepythondev/open-er-api-scraper).
