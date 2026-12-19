# HAL Open Science API notes

The Actor reads the public search API of [HAL Open Science](https://hal.science/), France's national open-access archive operated by CNRS, also called HAL Archives Ouvertes. The API needs no login and no API key.

## Endpoints

- Search: `https://api.archives-ouvertes.fr/search/?q=<query>&wt=json&rows=<n>`
- TEL portal (theses and HDR only): `https://api.archives-ouvertes.fr/search/tel/?q=<query>&wt=json&rows=<n>`
- A collection: `https://api.archives-ouvertes.fr/search/<COLLECTION>/`
- Official API documentation: `https://api.archives-ouvertes.fr/docs/search`

The path segment after `/search/` is case-sensitive. The default endpoint covers all portals. The TEL portal reported 184,469 records on 2026-12-19.

## Query syntax

`q` takes plain keywords or Apache Solr syntax. The default operator is AND.

- Field search: `docType_s:THESE`, `title_t:japon`, `authFullName_t:"Antoine Petit"`, `structName_t:CNRS`
- Phrases: `"machine learning"`, `docType_s:THESE AND "machine learning"`
- Boolean: `AND` / `&&`, `OR` / `||`, `NOT` / `!`, `+` required, `-` excluded
- Wildcards: `agri*`, `agricol?`, fuzzy `aluminum~`, proximity `"aluminium fer"~3`
- Escaping: Solr special characters `+ - && || ! ( ) { } [ ] ^ " ~ * ? : \` are escaped with a backslash before sending.

## Parameters

| Parameter | Purpose | Notes |
| --- | --- | --- |
| `q` | Query string | Required. Empty `q` is ignored by the API and returns all records. Whitespace-only `q` returns an error object and no `response`. |
| `wt` | Response format | `json` (default), `xml`, `bibtex`, `csv`, `atom`, `rss`, `endnote`, `xml-tei` |
| `rows` | Number of rows | Default 30 in HAL; Actor sends `maxResults`. HAL allows up to 10,000 and advises 500 to 1000 per response. |
| `start` | Offset for paging | E.g. `start=50&rows=50` |
| `cursorMark` | Cursor paging | First request `cursorMark=*` with `sort=docid asc`; pass `nextCursorMark` back. Recommended for thousands of rows. |
| `fl` | Fields to return | E.g. `fl=docid,title_s,authFullName_s,producedDateY_i,docType_s,uri_s,fileMain_s` |
| `fq` | Filter query | E.g. `fq=docType_s:(THESE OR HDR)`, `fq=producedDateY_i:[2000 TO 2013]`, `fq=submitType_s:file` |
| `sort` | Sort order | Relevance by default. E.g. `sort=producedDate_tdate desc`, `sort=docid asc` |
| `facet` | Facet counts | E.g. `facet=true&facet.field=docType_s&rows=0` |

## Verified counts (2026-12-19)

- Total records (`*:*`): 4,794,696
- `docType_s:ART` journal articles: 2,295,614
- `docType_s:COMM` conference papers: 1,108,963
- `docType_s:THESE` theses: 192,834
- `docType_s:"OUV"` books: 127,841
- `docType_s:MEM` memoirs: 101,456
- `docType_s:REPORT` reports: 81,645
- `docType_s:POSTER` posters: 85,726
- `docType_s:HDR`: 10,661
- `climate`: 82,553
- `docType_s:THESE AND "machine learning"`: 4,784
- `docType_s:THESE AND "open access"`: 109
- `authFullName_t:"Antoine Petit"`: 85
- `structName_t:CNRS`: 401,691
- `halId_s:halshs-00910707`: 1; `halId_s:halshs-00910707v1`: 0
- TEL portal `q=machine learning`: 5,333

Counts are dated observations and move as records are added. The Actor fetches live data at run time.

## Response shape

A search response contains:

- `response.numFound`: total matching records
- `response.start`: offset of the first returned row
- `response.docs[]`: matching records with whatever fields `fl` selected (by default, all indexed fields)
- `facet_counts`: present when `facet=true`

Each doc carries keys such as `docid` (string), `label_s` (citation line), `uri_s` (canonical URL), `title_s` (list), `authFullName_s` (list), `docType_s`, `producedDateY_i`, `defenseDate_s`, `language_s`, `domain_s`, `halId_s` and `fileMain_s`.

## Pagination example

```bash
# First page
curl -sS 'https://api.archives-ouvertes.fr/search/?q=docType_s:THESE%20AND%20%22machine%20learning%22&wt=json&rows=100&sort=docid%20asc&cursorMark=*&fl=docid,title_s,uri_s'
# Next page: reuse nextCursorMark from the previous response
curl -sS 'https://api.archives-ouvertes.fr/search/?q=docType_s:THESE%20AND%20%22machine%20learning%22&wt=json&rows=100&sort=docid%20asc&cursorMark=<nextCursorMark>&fl=docid,title_s,uri_s'
```

Stop when `nextCursorMark` equals the `cursorMark` you sent.

## Reuse notes

HAL is an open archive. Preserve `document_id`, `publication_url` and the attribution in `label` when redistributing rows, and link back to the source record. The API has no key and no metered quota, but it asks clients to keep response sizes reasonable (500 to 1000 rows per request) and to use cursors for large exports. For one-off lookups of a known HAL ID or author, call the API directly instead of paying for an Actor run.
