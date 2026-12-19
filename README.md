# HAL Open Science (CNRS) Scraper: Agent Skill (SKILL.md) for coding agents

HAL Open Archives Scraper is an Apify Actor that searches the public HAL Open Science API (`api.archives-ouvertes.fr/search`) and returns one structured row per publication with the HAL document ID, the full citation line and the canonical HAL record URL. HAL is France's national open-access repository, run by CNRS, also called HAL Archives Ouvertes. This repository packages the Actor as a portable agent skill (`skills/hal-open-archives-scraper/SKILL.md`) so Claude Code, Cursor, Codex, Gemini CLI and other agents that load Agent Skills can find French academic papers, open access preprints and theses without writing HAL query code.

The skill teaches an agent when to use the Actor, which input keys it reads, which inputs fail on the current build, what each paid run costs and how to cap it. The bundled Python script uses only the standard library, prints JSON rows, filters results locally by text, URL host or document ID, and can write them to a file.

## Install

```bash
npx skills add benthepythondev00/hal-open-archives-scraper-skill --skill hal-open-archives-scraper -y
```

Requires an Apify API token in `APIFY_TOKEN` (or the Apify CLI sign-in) for live runs. A dry run needs no token.

## Quick start

```bash
export APIFY_TOKEN=...
python3 skills/hal-open-archives-scraper/scripts/query_hal_open_archives.py \
  --query "climate" --max-results 3
```

Preview the exact request and cost cap without spending:

```bash
python3 skills/hal-open-archives-scraper/scripts/query_hal_open_archives.py \
  --query 'docType_s:THESE AND "open access"' --max-results 2 --dry-run
```

Filter returned rows locally without extra Actor cost:

```bash
python3 skills/hal-open-archives-scraper/scripts/query_hal_open_archives.py \
  --query 'docType_s:THESE AND "machine learning"' --max-results 20 \
  --url-host theses.hal.science --contains privacy
```

The Actor is billed at `$0.002` per returned result plus a `$0.00005` Actor Start event on the Apify Free plan at the default 512 MB memory (`$2.00` per 1,000 results; paid plans go lower, to `$0.0016` per result on Gold in the live pricing record). State the estimated cost before the first paid run and keep the `maxTotalChargeUsd` cap. Send a non-empty query: an empty or omitted query returns HAL's unfiltered archive order, a whitespace-only query fails the run, and a request with zero rows fails the run and pushes no row.

## What is inside

| File | Contents |
| --- | --- |
| [skills/hal-open-archives-scraper/SKILL.md](skills/hal-open-archives-scraper/SKILL.md) | Skill instructions with YAML frontmatter (`name`, `description`) and progressive disclosure to references. |
| [skills/hal-open-archives-scraper/scripts/query_hal_open_archives.py](skills/hal-open-archives-scraper/scripts/query_hal_open_archives.py) | Standard-library CLI: validates the non-empty query and 1 to 1000 row limit, estimates cost, enforces a charge cap, calls the Apify REST API, applies local filters and prints or saves JSON rows. |
| [skills/hal-open-archives-scraper/references/actor-inputs.md](skills/hal-open-archives-scraper/references/actor-inputs.md) | Actor input keys, HAL request mapping, verified input traps, errors and cost. |
| [skills/hal-open-archives-scraper/references/output-fields.md](skills/hal-open-archives-scraper/references/output-fields.md) | Every output field with its HAL source path, cleaning rules, dropped fields and empty-run behavior. |
| [skills/hal-open-archives-scraper/references/hal-api.md](skills/hal-open-archives-scraper/references/hal-api.md) | HAL search API endpoints, Solr query syntax, parameters, pagination, facets and dated counts. |
| [skills/hal-open-archives-scraper/examples/real-sample-output.json](skills/hal-open-archives-scraper/examples/real-sample-output.json) | Two rows returned by a live Actor run on 2026-12-19. |
| [scripts/generate_snapshot.py](scripts/generate_snapshot.py) | Refreshes `data/actor.json` from the public Apify Store API and fails on drift with `--check`. |
| [tests/test_skill.py](tests/test_skill.py) | Offline checks for frontmatter, prose hygiene, documented traps, script mapping, cost caps, local filters, dry-run CLI, snapshot consistency, sample rows and prohibited links. |

## Data source and limits

The Actor calls the HAL search endpoint (`https://api.archives-ouvertes.fr/search/?q=<query>&wt=json&rows=<maxResults>`). The endpoint needs no API key. On 2026-12-19 HAL reported 4,794,696 records, including 192,834 theses and 2,295,614 journal articles.

Behaviors worth knowing before you rely on a result:

- An empty or omitted `query` returns HAL's unfiltered archive order; a whitespace-only query fails the run.
- A run with zero matching rows fails, pushes no row and still bills the start event.
- `maxResults` is 1 to 1000 and is sent as HAL `rows` in one request. The Actor has no offset input; use HAL's `start` or `cursorMark` directly for deeper exports.
- Each row has five fields: `document_id`, `label`, `publication_url`, `source` and `scraped_at`. Title, authors, year, document type and PDF link are not separate columns; request them from HAL with `fl`.
- `publication_url` may sit on any HAL portal host (`theses.hal.science`, `cnrs.hal.science`, `inria.hal.science` and others) and ends with a record version, while `document_id` stays stable.
- HAL ID queries need the bare identifier: `halId_s:halshs-00910707` matches, `halId_s:halshs-00910707v1` does not.
- The Actor README says HAL held 1,919,917 theses; the live `docType_s:THESE` count on 2026-12-19 was 192,834.
- Direct access to HAL can fail from Apify's address; the Actor retries through datacenter and French residential proxies.

## Verify locally

```bash
python3 -m unittest discover -s tests -v
python3 scripts/generate_snapshot.py --check
```

The test suite is offline. `generate_snapshot.py --check` calls the public Apify Store API and confirms the committed metadata still matches the live Actor.

## Attribution and live product

Built and maintained by Ben ([benthepythondev on Apify](https://apify.com/benthepythondev)). Run the Actor, read pricing, or connect it through MCP:

- Actor page: https://apify.com/benthepythondev/hal-open-archives-scraper
- MCP endpoint: https://mcp.apify.com/?tools=benthepythondev/hal-open-archives-scraper
- Data source: https://api.archives-ouvertes.fr/docs/search
