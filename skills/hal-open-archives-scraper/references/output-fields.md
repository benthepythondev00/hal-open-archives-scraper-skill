# Output fields

Every matched publication becomes one JSON object in the default dataset. String values are cleaned of HTML tags, HTML entities are decoded and whitespace is collapsed; missing values pass through as `null`.

| Field | Type | HAL source | Notes |
| --- | --- | --- | --- |
| `document_id` | string | `response.docs[].docid` | HAL document ID, always a string, e.g. `"922600"` |
| `label` | string or null | `response.docs[].label_s` | HAL citation line with authors, title, journal or institution, year and identifiers. Written as one wrapped string, in French for French-language records. Angle-bracket identifiers such as `⟨NNT : 2017CNAM1161⟩` and `⟨tel-01815122⟩` appear inline. |
| `publication_url` | string or null | `response.docs[].uri_s` | Canonical record URL on `hal.science` or a HAL portal host, ending with a version suffix such as `v1` or `v2` |
| `source` | string | constant | Always `HAL Open Science` |
| `scraped_at` | string | generated | ISO 8601 UTC timestamp for the run |

## What the Actor drops

HAL's API returns many more fields than the Actor keeps. A direct probe of the 2021 thesis `docid` `3592540` returned `title_s` (English and French titles), `authFullName_s`, `producedDateY_i`, `defenseDate_s`, `docType_s`, `language_s`, `domain_s`, `halId_s` and `fileMain_s` (the PDF document URL). The Actor keeps only `docid`, `label_s` and `uri_s`, so those fields appear only through the raw HAL API.

To get separate structured columns, call `https://api.archives-ouvertes.fr/search/` directly with the `fl` parameter listing the fields you want (for example `fl=docid,title_s,authFullName_s,producedDateY_i,docType_s,uri_s,fileMain_s`). See [hal-api.md](hal-api.md).

## Data types and quirks

- `document_id` is a string. Do not cast it to an integer for keys; leading structure is preserved as HAL issues it.
- `label` contains HTML entities decoded (`&#x27;` becomes `'`) and is whitespace-collapsed. It is not parsed into fields. Rely on `document_id` and `publication_url` for stable keys.
- `publication_url` may sit on any HAL portal host. A 100-row `climate` sample included `hal.science`, `theses.hal.science`, `cnrs.hal.science`, `inria.hal.science`, `sciencespo.hal.science`, `brgm.hal.science`, `hal.inrae.fr`, `hal.campus-aar.fr`, `normandie-univ.hal.science` and `univoak.hal.science`.
- `publication_url` ends with the record version (`v1`, `v2`) while `document_id` is stable across versions. Upsert on `document_id`.
- `label` and `publication_url` can be `null` if HAL omits them for a record; the Actor drops a row only when every mapped field is empty.

## Empty results

A run with zero matching rows fails and pushes no row. There is no `no_results` sentinel object. A failure to read the response, including a whitespace-only query, also pushes no row. Check the run status and log before treating an empty dataset as a successful zero-match search.

## Sample rows

[../examples/real-sample-output.json](../examples/real-sample-output.json) contains two rows from a live Actor run on 2026-12-19 (input `{"query": "docType_s:THESE AND \"open access\"", "maxResults": 2}`, 2 rows returned):

- Row 1: `document_id` `922600`, thesis on peer review, `https://theses.hal.science/tel-00922600v1`.
- Row 2: `document_id` `1815122`, thesis on scientific production at Casablanca medical faculty, `https://theses.hal.science/tel-01815122v1`.

A separate live run with the default input `{"query": "climate", "maxResults": 3}` returned `5228972` (`hal-05228972v1`) and `5123853` (`hal-05123853v1`) first. Row counts and first hits move as HAL is updated.

## Deterministic characteristics for filters

- Every row has `source: "HAL Open Science"` and a fresh `scraped_at`.
- Local filtering in the bundled CLI is deterministic and offline: `--url-host` compares the parsed URL host, `--document-id` compares the exact `document_id`, and `--contains` does a case-insensitive substring match over `label`, `publication_url` and `document_id`.
