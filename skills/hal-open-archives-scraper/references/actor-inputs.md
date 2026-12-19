# Actor inputs

The [HAL Open Archives Scraper Actor](https://apify.com/benthepythondev/hal-open-archives-scraper) reads two optional input keys. Values outside the limits are clamped by the Actor before the request is sent.

| Key | Type | Default | Limit or behavior |
| --- | --- | --- | --- |
| `query` | string | `climate` | Passed to HAL as the `q` parameter. Supports keywords and Apache Solr fielded syntax. Empty or omitted removes `q` and returns the unfiltered archive order. A whitespace-only value is sent raw and fails the run. The schema prefills `climate`. |
| `maxResults` | integer | `3` | Clamped to 1 through 1000 in the Actor, sent to HAL as `rows` and applied as `rows[:maxResults]`. One request only; no offset or pagination input. |

## Request mapping

- Endpoint: `GET https://api.archives-ouvertes.fr/search/?q=<query>&wt=json&rows=<maxResults>` (the Actor URL-encodes the query).
- The Actor sends a descriptive user agent (`benthepythondev Apify Actor/1.0`) and accepts JSON or XML responses.
- HAL answers in under a second. A request that hangs past 20 seconds is treated as blocked and retried.
- Each attempt makes two direct tries; HTTP 408, 425, 429, 500, 502, 503 and 504 and transport errors are retried with backoff. HTTP 4xx responses other than those stop the direct attempt.
- If the direct request still fails, the Actor retries through an Apify datacenter proxy and then a French residential proxy. HAL stopped answering Apify's own address in October 2026, so proxy retries can appear in the log.
- Rows come from `response.docs`. Each row is normalized with the field map in [output-fields.md](output-fields.md).
- Only two keys are read. Extra input keys are ignored.
- Every run writes one row per matched publication to the default dataset. The input limit controls dataset size and result-event spend.

## Verified input limits and traps

These were checked against the live Actor and live HAL API on 2026-12-19:

- **An empty query returns the unfiltered archive.** A live run with `{"query": "", "maxResults": 1}` returned document `1057111` (`DBAASP: Database of Antimicrobial Activity and Structure of Peptides`) because the Actor dropped the empty `q` parameter. HAL reported 4,794,696 records for `q=*:*` the same day. Always send a non-empty query.
- **A whitespace-only query fails the run.** A live run with `{"query": "   ", "maxResults": 1}` failed (run `ZLZ8yF5ym6T9qfBVe`). A direct `q=%20%20%20` request answered HTTP 200 with `{"error":{"msg":"Error. See help : \/docs"}}` and no `response` object, so the Actor found zero rows. Trim the query before sending.
- **Zero matches fail the run.** A live run with `{"query": "docType_s:THESE AND \"zzzzqqqnoresult998877\"", "maxResults": 1}` failed (run `1Gb2PA9ksJOeCnjJd`). HAL answers HTTP 200 with an empty docs array, the Actor raises `HAL Open Science returned no matching records. Check the input filters and try again.`, pushes no row and still bills the start event.
- **`maxResults` is one request up to 1000 rows.** HAL accepts `rows=1000` (returned 1,000 docs of 82,553 for `climate`) and also `rows=1001`. HAL documents a maximum of 10,000 rows per request and recommends `start` or `cursorMark` for deeper paging. The Actor slices to `maxResults` and has no offset input.
- **Fielded Solr syntax passes through unchanged.** Verified counts on 2026-12-19: `docType_s:THESE` 192,834; `docType_s:HDR` 10,661; `docType_s:ART` 2,295,614; `docType_s:COMM` 1,108,963; `docType_s:MEM` 101,456; `docType_s:REPORT` 81,645; `docType_s:THESE AND "machine learning"` 4,784; `authFullName_t:"Antoine Petit"` 85; `structName_t:CNRS` 401,691.
- **Books need quotes.** `docType_s:"OUV"` returned 127,841 records; bare `docType_s:OUV` returned 0.
- **HAL ID queries need the bare identifier.** `halId_s:halshs-00910707v1` returned 0 records while `halId_s:halshs-00910707` returned 1. A record's canonical host is often a portal such as `theses.hal.science` or `shs.hal.science`, so searching for the `hal.science/...` form can miss it.
- **README totals are stale.** The Actor README says HAL held 4,779,640 records and 1,919,917 theses on 2026-12-04. The live facet counts on 2026-12-19 were 4,794,696 records and 192,834 theses. Use the live API counts.

## Direct API call

The synchronous endpoint returns publication rows directly:

```bash
curl -sS -X POST \
  "https://api.apify.com/v2/acts/benthepythondev~hal-open-archives-scraper/run-sync-get-dataset-items?timeout=300&maxTotalChargeUsd=0.02005" \
  -H "Authorization: Bearer $APIFY_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"query":"climate","maxResults":10}'
```

`maxTotalChargeUsd` is a query parameter, not a body field. The bundled script's default cap is `maxResults * 0.002 + 0.00005` rounded to five decimals, which covers the Free plan price at the Actor's default 512 MB memory (`$0.02005` for 10 rows, `$0.20005` for 100 rows, `$2.00005` for 1,000 rows). On paid Apify plans the per-result and start prices are lower, so the same cap stays safe. The actual charge is based on rows pushed, so a query returning fewer rows than `maxResults` costs less than the estimate.

## Errors and empty results

- An upstream failure after retries, including a whitespace-only query that returns no `response` object, raises `HAL Open Science did not return a usable response after retries.` and produces no rows.
- A successful upstream call with zero matching rows raises `HAL Open Science returned no matching records. Check the input filters and try again.` The dataset is empty and the run is marked failed.
- The start event is charged when the run starts, so a failed attempt still costs `$0.00005` on the Free plan.
- The Actor does not push a `no_results` sentinel row. Treat a failed run and an empty array as the same "nothing matched" outcome.
