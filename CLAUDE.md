# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project

This repo is the working directory for a Master's research project (MRTB2015-MP1/MP2):
**"Agentic AI for Autonomous Data Analytics Report Consolidation"**, using NAPIC's Malaysian
House Price Index (MHPI) quarterly reporting as the case study. `Project_Context.md` is the
source of truth for scope and architecture, and should be read before implementation work. The
full thesis draft (chapters 1–5, with 4–5 still preliminary) lives outside this repo at
`..\MP1(MRTB2015) - NURAZLINDA-MRT241033.docx` and contains the detailed rationale — consult it
for anything not covered here rather than guessing. The build plan and its rationale (including
what prior PoC assets existed vs. had to be rebuilt) is recorded at
`C:\Users\lynda\.claude\plans\streamed-marinating-harbor.md`.

## Repo layout

- `data/raw/` — versioned NAPIC source files, full 2021 Q1–2026 Q1 backfill (`Jadual-IHRM-*.xlsx` =
  the data source, primary structured pipeline input; `Laporan-IHRM-*.pdf` = the outcome report
  NAPIC itself publishes — reference-only, not parsed by the pipeline, but the target format/style
  the generated `report_narrative` is meant to match), each with a `.meta.json` sidecar (source
  URL, timestamps, quarter, version). Since each
  Jadual-IHRM workbook is self-contained (carries its full historical series up to its own
  quarter), the pipeline itself only needs the latest file — the full backfill exists for
  historical trend charts / cross-checking, not because every file is required at runtime.
- `data/prepared/` — generated `analytics_summary` output (`.json` = tidy records, `.txt` = the
  flattened text block pasted into Dify).
- `scripts/prepare_analytics_summary.py` — reference implementation of the raw-workbook →
  `analytics_summary` transform (run it directly; see Commands below). This is the source of
  truth the n8n Code node's logic should mirror.
- `infra/` — `docker-compose.yml` (n8n) + `README.md` (full local environment setup: Ollama,
  n8n, Dify).
- `workflows/n8n/`, `workflows/dify/` — build instructions (exact node sequence, prompts) and,
  once built, exported workflow files.
- `evaluation/` — human validation checklist results per pipeline run.

**Research objectives (do not lose sight of these when implementing):**
1. Identify relevant Agentic AI capabilities for fragmented analytics reporting.
2. Propose key Agentic AI mechanisms for autonomous data analytics report consolidation.
3. Evaluate the viability of an Agentic AI solution for generating analytics reports (via the PoC).

This is a **feasibility-level PoC, not a production system**. It must not connect to live NAPIC
systems, must not use confidential/personal data, and must not auto-publish generated output.
Every generated report is a **draft requiring human validation** before acceptance.

## Two architecture views — planned vs. thesis-demonstrated

`Project_Context.md` describes the **target/aspirational architecture**: a multi-agent pipeline
(Planning → Analytics → Narrative → Consolidation → Validation agents) with RAG over historical
reports, running on Qwen3:8B (preferred) or Llama 3.2:3B (baseline).

The thesis (Chapter 3–4) documents what has actually been **built and demonstrated** so far, which
is simpler:

```
Excel analytics input (quarterly MHPI indicators)
    ↓
n8n orchestration (local, Docker-hosted)
    ↓ Read/Write Files from Disk → Extract from File → Code (JavaScript) → HTTP Request
Structured `analytics_summary` variable
    ↓
Dify workflow: User Input node → LLM node → Output node
    ↓ (LLM node backed by Ollama, model = llama3.2:3b)
`report_narrative` (draft paragraph/section)
    ↓
Human validation (completeness / accuracy / consistency / traceability checklist)
```

When doing implementation work, treat the thesis-demonstrated flow as the current baseline and
`Project_Context.md`'s multi-agent/RAG design as the direction to extend toward — don't assume the
multi-agent split or RAG layer already exists unless you find evidence of it in this repo. Note
the LLM choice discrepancy too: the thesis PoC used `llama3.2:3b` throughout, while
`Project_Context.md` prefers `qwen3:8b`; confirm which is intended before hardcoding a model name.

## Key constraints (from the research design — violating these undermines the study)

- **RAG is never authoritative for current-quarter numbers.** It may only inform report structure,
  terminology, and writing style. Current-quarter figures must always come from the structured
  `analytics_summary` derived from source Excel/NAPIC data.
- **Prompts must forbid invented figures and unsupported claims.** The system prompt style used in
  the PoC: formal reporting tone, use only the provided analytics summary, no unsupported claims.
- **Every fetched NAPIC source file must be versioned locally** with: source URL, download
  timestamp, reporting quarter, filename, and version/reference — this is what gives the pipeline
  traceability.
- **Traceability chain must stay intact end-to-end**: Excel/source input → extracted rows →
  `analytics_summary` → generated narrative. Any new processing step should preserve the ability to
  trace a report sentence back to its source figure.
- **Redact secrets before anything is committed or submitted** — API keys, credentials, local file
  paths with personal info must not appear in workflow exports, screenshots, or docs.
- Output must follow NAPIC's existing MHPI report structure: Overview; All House Price Index by
  State; House Price Index by Type; Terraced/High-Rise/Semi-Detached/Detached House Price Index.
  Goal is analytical/narrative equivalence, not pixel-perfect PDF reproduction.

## Commands

```
# Regenerate analytics_summary from a raw NAPIC workbook
python scripts/prepare_analytics_summary.py data/raw/2026_Jadual-IHRM-Q1-2026P.xlsx

# Generate the full draft report (CLI) — needs Ollama running + the Dify/n8n Docker stack up
python scripts/generate_full_report.py data/raw/2026_Jadual-IHRM-Q1-2026P.xlsx

# Local upload/generate/preview/PDF-export app — same requirements as above
pip install -r requirements.txt
streamlit run scripts/app.py

# Bring up n8n locally (Dify is self-hosted separately — see infra/README.md)
docker compose -f infra/docker-compose.yml up -d
```

`pip install -r requirements.txt` covers everything the scripts and the Streamlit app need
(`openpyxl`, `streamlit`, `reportlab`, `svglib`).

## Local app (`scripts/app.py`)

A Streamlit app that gives a researcher a self-service loop over the CLI pipeline: upload a
Jadual-IHRM workbook, validate it against the expected sheet schema, auto-detect its year/quarter,
click Generate to run the same `analytics_summary` → Dify → Ollama pipeline as the CLI (with live
per-section progress), preview the result, and export a PDF styled after NAPIC's own Laporan-IHRM
layout (header bars, bar/trend combo charts, inset data tables — analytical equivalence, not
pixel-perfect reproduction; no government crest or ministry logo is reproduced anywhere, and every
PDF page carries a visible DRAFT disclaimer).

This app is local-only and researcher-facing — it depends on Ollama/Dify/n8n running on this
machine, so it cannot be reached by an external reviewer via a link. NAPIC-reviewer-facing
validation happens separately, through a published Claude Artifact (comments-enabled, free, no
hosting) that gets refreshed with each new quarter's content on request.

## Data schema

The structured analytics input (Excel, and by extension `analytics_summary`) uses these fields:
`year, quarter, state, house_category, index_value, average_price, quarterly_change,
annual_change, remarks`.

### Raw workbook → schema mapping (confirmed by direct inspection, not guessed)

Each `Jadual-IHRM-*.xlsx` is a ~53-sheet official statistics workbook. It's self-contained — one
file carries the full historical quarterly series up to that release, not just one quarter — so
the pipeline only needs the latest file, not a full backfill of every quarterly release. Relevant
sheets:

| `house_category` | index sheet | avg-price sheet |
|---|---|---|
| All House | `TABLE I` | `TABLE II` |
| Terraced | `TABLE IV` | `TABLE V` |
| High-Rise | `TABLE IX` | `TABLE X` |
| Semi-Detached | `TABLE XI` | `TABLE XII` |
| Detached | `TABLE XIII` | `TABLE XIV` |

The national (all-state) time series used for the Overview section is on the `CHANGE` sheet.

**Parsing gotchas already hit and fixed in `prepare_analytics_summary.py` — don't reintroduce
these if reimplementing the transform elsewhere (e.g. the n8n Code node):**
- Each of those sheets stacks **two blocks** vertically: the index/price grid (rows ~9–23) and a
  second "Annual House Price Change (% Change Over 12 Months)" block (rows ~28–42) that **repeats
  the same state names** under the same year/quarter columns. A naive row-scan that doesn't stop
  at the blank separator row will silently overwrite correct index values with the second block's
  (much smaller-magnitude) change values.
- The latest quarter's label is suffixed, e.g. `"Q4P"` (P = preliminary), not `"Q4"` — normalize
  by stripping a trailing `P` before matching against `Q1`–`Q4`, or the newest quarter silently
  gets dropped.
- Year headers are merged cells: only the first column of each 4-quarter block carries the year
  value; forward-fill it across the other three.
- `quarterly_change`/`annual_change` are computed here from consecutive/year-over-year index
  values; this was cross-checked against NAPIC's own precomputed "Annual Change" block (the
  second block mentioned above) for the same file and matches exactly, so the computed values are
  reliable *for that same file's data*. Note that a chart/table figure quoted in an older document
  from a different data pull (e.g. a differently-timed download of a "P" preliminary release) may
  not match — NAPIC revises preliminary figures between releases, so don't treat a mismatch
  against an old screenshot as a bug without checking which release it came from.
- The **most recent 2-3 quarters' index values are sometimes stored as text strings** (cell value
  `"234.2"` instead of the number `234.2`), while the average-price columns for the same quarters
  are normal numbers. A naive `isinstance(v, (int, float))` check silently drops those quarters'
  index values (average price still comes through fine, which is a telltale sign this is
  happening — a record with `average_price` but no `index_value` for the latest 1-3 quarters).
  Coerce numeric-looking strings with `float()` rather than filtering on type alone.

## Terminology (use these exact names — they're referenced throughout the thesis and any n8n/Dify configs)

- `analytics_summary` — the structured summary n8n prepares from the raw Excel input; this is what
  gets sent to Dify, never the raw spreadsheet.
- `report_narrative` — the draft narrative text Dify/Ollama returns.
- **Consolidation** (in this study's vocabulary) = organising, interpreting, writing, checking, and
  validating separate analytical outputs into one report — not data extraction or indicator
  calculation, which are explicitly out of scope for the PoC.

## Evaluation criteria to keep in mind

Any change to the pipeline should be assessable against: time efficiency, completeness, accuracy,
consistency, traceability, and human validation outcome (accept / correction required / reject).
