"""
Streamlit app: upload a NAPIC "Jadual-IHRM" workbook, generate the draft MHPI report through
the existing Dify/Ollama pipeline, preview it, and export a PDF.

Usage:
    streamlit run scripts/app.py

Requires the same local stack as the CLI pipeline: Ollama running natively, and the n8n/Dify
Docker stack up (see infra/README.md). This app is the researcher-facing local tool only —
NAPIC-reviewer-facing validation happens separately, via a published Claude Artifact (see
CLAUDE.md); nothing here is reachable by an outside reviewer, since it all depends on services
running on this machine.
"""

import io
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent))
from generate_full_report import check_dify_reachable, generate_report, load_env, render_markdown
from generate_report_charts import latest_year_quarter
from prepare_analytics_summary import parse_workbook, validate_workbook_schema
from render_pdf_report import render_pdf_report

REPO_ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = REPO_ROOT / "data" / "raw"
REPORTS_DIR = REPO_ROOT / "reports"

st.set_page_config(page_title="IHRM Report Generator", page_icon="🏠", layout="wide")

st.title("IHRM Report Generator")
st.caption(
    "Upload a Jadual-IHRM quarterly workbook, generate the draft MHPI report through the local "
    "Dify/Ollama pipeline, preview it, and export a PDF. Draft output only — see CLAUDE.md for "
    "the human-validation requirement before anything here is treated as final."
)


def _persist_upload(dest_path, meta_path, raw_bytes, year, quarter, canonical_name):
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    dest_path.write_bytes(raw_bytes)
    meta_path.write_text(
        json.dumps(
            {
                "source": "manual upload via Streamlit app",
                "uploaded_at": datetime.now(timezone.utc).isoformat(),
                "quarter": f"{year} {quarter}",
                "filename": canonical_name,
            },
            indent=2,
        ),
        encoding="utf-8",
    )


# ---------------------------------------------------------------------------
# 1. Upload + validate
# ---------------------------------------------------------------------------

uploaded = st.file_uploader("Jadual-IHRM workbook (.xlsx)", type="xlsx")

if uploaded is None:
    st.info("Upload a Jadual-IHRM quarterly workbook to begin.")
    st.stop()

raw_bytes = uploaded.getvalue()
buf = io.BytesIO(raw_bytes)

missing = validate_workbook_schema(buf)
if missing:
    st.error("This doesn't look like a Jadual-IHRM workbook — missing required sheet(s): " + ", ".join(missing))
    st.stop()

buf.seek(0)
try:
    records = parse_workbook(buf)
except ValueError as exc:
    st.error(f"Could not parse this workbook: {exc}")
    st.stop()

year, quarter = latest_year_quarter(records, "All House")
st.success(f"Detected: {year} {quarter}")

# ---------------------------------------------------------------------------
# 2. Persist only once valid — canonical name, not whatever the upload was called
# ---------------------------------------------------------------------------

canonical_name = f"{year}_Jadual-IHRM-{quarter}-{year}P.xlsx"
dest_path = RAW_DIR / canonical_name
meta_path = RAW_DIR / f"{canonical_name}.meta.json"

if st.session_state.get("last_canonical_name") != canonical_name:
    # A different quarter than the last run in this session — drop any stale preview/PDF so
    # they can't be mistaken for output from the file now loaded.
    st.session_state["report_result"] = None
    st.session_state.pop("pdf_path", None)
    st.session_state["last_canonical_name"] = canonical_name

if dest_path.exists():
    st.info(f"`{canonical_name}` already exists in data/raw/ — generation below will use the existing file.")
    if st.button("Overwrite with this upload"):
        _persist_upload(dest_path, meta_path, raw_bytes, year, quarter, canonical_name)
        st.success("Overwritten.")
else:
    _persist_upload(dest_path, meta_path, raw_bytes, year, quarter, canonical_name)
    st.success(f"Saved to data/raw/{canonical_name} with a .meta.json sidecar.")

# ---------------------------------------------------------------------------
# 3. Generate Report
# ---------------------------------------------------------------------------

st.divider()
st.subheader(f"Generate report — {year} {quarter}")
st.caption(f"Source: data/raw/{canonical_name}")

if "report_result" not in st.session_state:
    st.session_state["report_result"] = None

if st.button("Generate Report", type="primary"):
    try:
        env = load_env(REPO_ROOT)
    except FileNotFoundError:
        st.error("No `.env` file found in the repo root — see infra/README.md for DIFY_API_KEY / DIFY_API_BASE_URL setup.")
        st.stop()

    base_url = env.get("DIFY_API_BASE_URL")
    api_key = env.get("DIFY_API_KEY")
    if not base_url or not api_key:
        st.error("`.env` is missing DIFY_API_BASE_URL or DIFY_API_KEY.")
        st.stop()

    reachable, message = check_dify_reachable(base_url)
    if not reachable:
        st.error(message)
        st.stop()

    status_box = st.status("Generating report...", expanded=True)

    def _progress(label):
        status_box.write(f"Generating: {label} ...")

    try:
        result = generate_report(dest_path, REPO_ROOT, base_url, api_key, progress_cb=_progress)
    except Exception as exc:  # network/timeout/Dify errors surfaced as-is, not swallowed
        status_box.update(label="Failed", state="error")
        st.error(f"Report generation failed: {exc}")
        st.stop()

    status_box.update(label="Done", state="complete")

    # Keep the .md in parity with the CLI's output, and drop any PDF from a previous run.
    md_path = REPORTS_DIR / f"{result['year']}_{result['quarter']}_MHPI_Draft_Report.md"
    md_path.write_text(render_markdown(result), encoding="utf-8")
    st.session_state["pdf_path"] = None
    st.session_state["report_result"] = result

result = st.session_state["report_result"]

# ---------------------------------------------------------------------------
# 4. Preview + export
# ---------------------------------------------------------------------------

if result:
    st.divider()
    st.subheader("Preview")

    for key in result["order"]:
        st.markdown(f"#### {result['section_titles'][key]}")

        if key in result["chart_paths"]:
            st.markdown(result["chart_paths"][key].read_text(encoding="utf-8"), unsafe_allow_html=True)

        trend_cat = result["trend_category_for_section"].get(key)
        trend_key = f"trend:{trend_cat}" if trend_cat else None
        if trend_key and trend_key in result["chart_paths"]:
            st.markdown(result["chart_paths"][trend_key].read_text(encoding="utf-8"), unsafe_allow_html=True)

        st.write(result["sections"][key])

    st.divider()
    st.subheader("Export")

    col1, col2 = st.columns(2)

    with col1:
        st.download_button(
            "Download Markdown",
            render_markdown(result),
            file_name=f"{result['year']}_{result['quarter']}_MHPI_Draft_Report.md",
        )

    with col2:
        if st.button("Export PDF"):
            pdf_path = render_pdf_report(result, REPORTS_DIR)
            st.session_state["pdf_path"] = str(pdf_path)
            st.success(f"Wrote {pdf_path}")

        pdf_path = st.session_state.get("pdf_path")
        if pdf_path and Path(pdf_path).exists():
            st.download_button(
                "Download PDF",
                Path(pdf_path).read_bytes(),
                file_name=Path(pdf_path).name,
                mime="application/pdf",
            )
