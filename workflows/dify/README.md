# Dify workflow (M4) — narrative generation

Build this once the Dify UI is reachable (see `../../infra/README.md`). Three nodes, matching the
thesis-demonstrated PoC:

```
User Input (analytics_summary) -> LLM (Ollama, llama3.2:3b) -> Output (report_narrative)
```

## 1. Create the app
Workflow app, name: `IHRM Report Narrative Generator`.

## 2. Model provider
Settings -> Model Provider -> Ollama:
- Base URL: `http://host.docker.internal:11434`
- Model name: `llama3.2:3b`
- Model type: Chat / Completion (whichever Dify's Ollama provider exposes)

## 3. User Input node
One input variable:
- Name: `analytics_summary`
- Type: Paragraph / long text

## 4. LLM node
Model: the Ollama `llama3.2:3b` provider configured above.

**System prompt:**
```
You are assisting with NAPIC/IHRM (Malaysian House Price Index) data analytics report
consolidation. Use only the analytics summary provided in the user message. Do not invent
figures or state anything not supported by the summary. Write in a formal reporting style
suitable for a quarterly analytics report. Highlight the national annual and quarterly change,
and notable state-level movements (highest and lowest annual change). If information needed to
answer is missing from the summary, state that it requires further validation rather than
guessing.
```

**User prompt:**
```
{{analytics_summary}}

Generate a short, formal report paragraph summarising the above.
```

## 5. Output node
Returns the LLM node's output as `report_narrative`.

## 6. Manual test
Paste the contents of a generated `data/prepared/*_analytics_summary.txt` file (see
`../../scripts/prepare_analytics_summary.py`) into the `analytics_summary` input and run. Compare
the output against the human validation checklist in `../../evaluation/`.

## 7. Export
Once working, export the workflow DSL from the Dify UI and commit it into this folder (filename
e.g. `ihrm-report-narrative-generator.yml`). **Before committing, check the export for the app's
API key / secrets and strip them** — Dify sometimes includes connection details in exports.

## 8. API key
After creating the app, Dify issues a per-app API key under its "Publish"/API access panel. Put
it in a local `.env` (gitignored, see repo root `.gitignore`) as `DIFY_API_KEY=...` for the n8n
HTTP Request node (M5) to use. **Never commit this key.** (A previous demo's key was left in
plaintext in a project document outside this repo — that key is considered burned; this is a
fresh instance with a fresh key.)
