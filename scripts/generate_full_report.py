"""
Generate the full 7-section NAPIC MHPI draft report (Overview; All House Price Index by
State; House Price Index by Type; Terraced/High-Rise/Semi-Detached/Detached House Price
Index) by calling the published Dify workflow once per section.

This extends the M4/M5 PoC (which only exercised the "All House" section) to cover the
full report structure described in Project_Context.md, using the same reference data
transform (prepare_analytics_summary.py) and the same Dify app.

Usage:
    python scripts/generate_full_report.py data/raw/2026_Jadual-IHRM-Q1-2026P.xlsx

Requires DIFY_API_KEY / DIFY_API_BASE_URL in a local .env (see infra/README.md).
"""

import json
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from generate_report_charts import CHART_SLUGS, TREND_SLUGS, write_charts
from prepare_analytics_summary import QUARTER_ORDER, latest_quarter_summary_text, parse_workbook

TYPE_CATEGORIES = ["Terraced", "High-Rise", "Semi-Detached", "Detached"]
ALL_CATEGORIES = ["All House"] + TYPE_CATEGORIES

SECTION_TITLES = {
    "overview": "Overview",
    "All House": "All House Price Index by State",
    "by_type": "House Price Index by Type",
    "Terraced": "Terraced House Price Index",
    "High-Rise": "High-Rise Unit Price Index",
    "Semi-Detached": "Semi-Detached House Price Index",
    "Detached": "Detached House Price Index",
}


def load_env(repo_root):
    env = {}
    env_path = repo_root / ".env"
    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        env[k.strip()] = v.strip()
    return env


def call_dify(base_url, api_key, analytics_summary, user="report-generator"):
    body = json.dumps(
        {
            "inputs": {"analytics_summary": analytics_summary},
            "response_mode": "blocking",
            "user": user,
        }
    ).encode("utf-8")
    req = urllib.request.Request(
        base_url.rstrip("/") + "/workflows/run",
        data=body,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=120) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    return data["data"]["outputs"]["report_narrative"]


def latest_year_quarter(records, category):
    subset = [r for r in records if r["house_category"] == category and r.get("annual_change") is not None]
    latest_year = max(r["year"] for r in subset)
    latest_records = [r for r in subset if r["year"] == latest_year]
    latest_quarter = max(latest_records, key=lambda r: QUARTER_ORDER[r["quarter"]])["quarter"]
    return latest_year, latest_quarter


def national_row(records, category):
    year, quarter = latest_year_quarter(records, category)
    return next(
        (
            r
            for r in records
            if r["house_category"] == category
            and r["state"] == "Malaysia"
            and r["year"] == year
            and r["quarter"] == quarter
            and r.get("annual_change") is not None
        ),
        None,
    )


def overview_summary_text(records):
    year, quarter = latest_year_quarter(records, "All House")
    lines = [
        f"NAPIC Malaysian House Price Index (MHPI) - National Overview - {year} {quarter}",
        "",
        "National annual change by house category:",
    ]
    for cat in ALL_CATEGORIES:
        row = national_row(records, cat)
        if row:
            lines.append(
                f"- {cat}: annual change {row['annual_change']}%, "
                f"quarterly change {row['quarterly_change']}%, index {row['index_value']}"
            )
    return "\n".join(lines)


def by_type_summary_text(records):
    year, quarter = latest_year_quarter(records, "All House")
    lines = [
        f"NAPIC Malaysian House Price Index (MHPI) - House Price Index by Type - {year} {quarter}",
        "",
        "National annual change by house type (excludes the All House aggregate, covered separately):",
    ]
    for cat in TYPE_CATEGORIES:
        row = national_row(records, cat)
        if row:
            lines.append(
                f"- {cat}: annual change {row['annual_change']}%, "
                f"quarterly change {row['quarterly_change']}%, index {row['index_value']}"
            )
    return "\n".join(lines)


def main():
    if len(sys.argv) != 2:
        print("Usage: python scripts/generate_full_report.py <path-to-jadual-ihrm.xlsx>")
        sys.exit(1)

    src = Path(sys.argv[1])
    repo_root = Path(__file__).resolve().parent.parent
    env = load_env(repo_root)
    base_url = env["DIFY_API_BASE_URL"]
    api_key = env["DIFY_API_KEY"]

    print(f"Parsing {src.name} ...")
    records = parse_workbook(src)

    out_dir = repo_root / "reports"
    out_dir.mkdir(parents=True, exist_ok=True)
    chart_paths = write_charts(records, out_dir / "charts")

    sections = {}

    print("Generating: Overview ...")
    sections["overview"] = call_dify(base_url, api_key, overview_summary_text(records))

    print("Generating: All House Price Index by State ...")
    sections["All House"] = call_dify(base_url, api_key, latest_quarter_summary_text(records, "All House"))

    print("Generating: House Price Index by Type ...")
    sections["by_type"] = call_dify(base_url, api_key, by_type_summary_text(records))

    for cat in TYPE_CATEGORIES:
        print(f"Generating: {SECTION_TITLES[cat]} ...")
        sections[cat] = call_dify(base_url, api_key, latest_quarter_summary_text(records, cat))

    year, quarter = latest_year_quarter(records, "All House")
    report_lines = [
        f"# NAPIC Malaysian House Price Index (MHPI) — Draft Quarterly Report ({year} {quarter})",
        "",
        "> **DRAFT — requires human validation before acceptance.** Generated by the Agentic AI PoC "
        "pipeline (Excel -> n8n/Python analytics_summary -> Dify -> Ollama llama3.2:3b). Every "
        "figure below is traceable to `data/raw/" + src.name + "`; see `evaluation/` for the "
        "validation checklist to apply before this draft is used for anything beyond demonstration.",
        "",
    ]
    # Overview gets the All House trend (the section's headline series); each type section
    # gets its own trend. "by_type" and "All House by State" only get the ranking bar chart,
    # matching where NAPIC's own Laporan places its trend vs. comparison charts.
    trend_category_for_section = {"overview": "All House"}
    trend_category_for_section.update({cat: cat for cat in TYPE_CATEGORIES})

    order = ["overview", "All House", "by_type"] + TYPE_CATEGORIES
    for key in order:
        report_lines.append(f"## {SECTION_TITLES[key]}")
        report_lines.append("")
        if key in chart_paths:
            report_lines.append(f"![Annual change chart — {SECTION_TITLES[key]}](charts/{CHART_SLUGS[key]}.svg)")
            report_lines.append("")
        trend_cat = trend_category_for_section.get(key)
        if trend_cat and f"trend:{trend_cat}" in chart_paths:
            report_lines.append(
                f"![Index point and annual change trend — {trend_cat}](charts/{TREND_SLUGS[trend_cat]}.svg)"
            )
            report_lines.append("")
        report_lines.append(sections[key])
        report_lines.append("")

    out_path = out_dir / f"{year}_{quarter}_MHPI_Draft_Report.md"
    out_path.write_text("\n".join(report_lines), encoding="utf-8")

    print()
    print(f"Wrote full draft report -> {out_path}")


if __name__ == "__main__":
    main()
