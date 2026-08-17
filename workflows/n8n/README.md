# n8n workflow (M5) — orchestration

Built and verified end-to-end. Import `ihrm-quarterly-report-consolidation-poc.json` (or rebuild
from scratch below) once n8n is reachable at `localhost:5678` (see `../../infra/README.md`).

```
Manual Trigger -> Read/Write Files from Disk -> Extract from File -> Code -> HTTP Request
```

Workflow name: `IHRM Quarterly Report Consolidation PoC`.

**Scope note**: this n8n port covers the `All House` category only (`TABLE I`, index values —
no `average_price`), matching what M4's Dify prompt was validated against. The Python reference
implementation (`scripts/prepare_analytics_summary.py`) is more complete — it also handles
`TABLE II` (average price) and the other 4 house categories (Terraced/High-Rise/Semi-D/Detached).
Extending this n8n workflow to match is future work (see "Next steps" below), not required for
the M5 milestone (a working automated trigger → summary → narrative round-trip).

## 1. Manual Trigger
Default settings — this PoC is triggered by hand, not scheduled (matches the thesis's scope: not
a live/automated production system).

## 2. Read/Write Files from Disk
Operation: **Read File(s) From Disk**. File(s) Selector: `/data/raw/2026_Jadual-IHRM-Q1-2026P.xlsx`
(the repo's `data/` folder is mounted read-only into the n8n container at `/data` — see
`../../infra/docker-compose.yml`).

**Gotcha hit**: n8n blocks filesystem node access to arbitrary paths by default ("Access to the
file is not allowed"). Fixed by adding `N8N_RESTRICT_FILE_ACCESS_TO=/data` to the n8n service's
environment in `infra/docker-compose.yml`.

## 3. Extract from File
Operation: **Extract From XLSX**. Options: `Sheet Name` = `TABLE I`, `RAW Data` = on, `Header Row`
= off. This combination returns each spreadsheet row as `{ row: [...] }` — a plain positional
array of cell values, 0-indexed items matching 1-indexed Excel rows (`items[3].json.row` = Excel
row 4). That's what makes a faithful port of the Python parsing logic possible; the default
(`Header Row` on) instead tries to infer JSON keys from row 1, which doesn't work for this
sheet's merged multi-row header.

## 4. Code node — analytics_summary transform
Language: JavaScript. Ports the same logic validated in `scripts/prepare_analytics_summary.py`
(block-boundary detection so the sheet's second "Annual Change" block doesn't overwrite the index
values, "P"-suffix quarter normalisation, quarterly/annual % change calculation) — see
`ihrm-quarterly-report-consolidation-poc.json` for the exact code. Output verified identical to
the Python script's output for the same input file.

**Gotcha hit**: typing multi-line code into n8n's Monaco editor via the browser occasionally left
stray unmatched closing braces at the end of the script (auto-close artifacts) — always check the
full script end-to-end after typing, not just the visible portion.

## 5. HTTP Request node
- Method: POST
- URL: `http://host.docker.internal/v1/workflows/run` — **not** `localhost`, since n8n and Dify
  run as separate Docker Compose projects; `host.docker.internal` reaches the host machine where
  Dify's nginx listens on port 80.
- Headers: `Authorization: Bearer <DIFY_API_KEY>` (from the repo's gitignored `.env` — never
  commit the real value; the exported JSON in this folder has it redacted)
- Body (JSON mode): `{ "inputs": { "analytics_summary": {{ JSON.stringify($json.analytics_summary) }} }, "response_mode": "blocking", "user": "n8n-poc" }`

**Gotchas hit**:
- The JSON body field has its own **Fixed / Expression** toggle (next to the "JSON" label). In
  Fixed mode `{{ }}` is sent as literal text, not evaluated — Dify received the literal string
  `"{{ $json.analytics_summary }}"` and the LLM correctly said it saw no real data. Must switch
  to **Expression** mode for the templated JSON to actually substitute values.
- Interpolating the summary text directly as `"analytics_summary": "{{ $json.analytics_summary }}"`
  breaks JSON parsing because the text contains real newline characters, which aren't valid inside
  a raw JSON string literal. Fixed by using `{{ JSON.stringify($json.analytics_summary) }}`
  (without surrounding quotes in the template — `JSON.stringify` supplies them and escapes
  newlines correctly).

## 6. Verify
A successful run returns Dify's `report_narrative` in the HTTP Request node's response, e.g.:
`data.outputs.report_narrative`. Confirmed working: the returned narrative correctly cited every
figure from the input `analytics_summary` (national annual change, top/bottom states) with no
invented numbers.

## 7. Export
`ihrm-quarterly-report-consolidation-poc.json` in this folder — exported from the n8n UI, with the
Dify API key manually redacted (n8n, unlike Dify, **does** embed literal parameter values
including any hardcoded secrets in its export; check before committing). After importing, paste
the real key from the repo's `.env` (`DIFY_API_KEY`) into the HTTP Request node's Authorization
header — ideally move it into an n8n credential instead of a hardcoded header value as a follow-up
improvement.

## Next steps (not done, out of scope for M5)
- Extend the Code node (or add parallel branches + a Merge node) to also read `TABLE II` (average
  price) and the other 4 house categories, matching `scripts/prepare_analytics_summary.py`'s full
  coverage.
- Move the Dify API key into a proper n8n credential (e.g. "Header Auth") instead of a hardcoded
  header value, so exports never contain it even before manual redaction.
