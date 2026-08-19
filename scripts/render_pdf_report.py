"""
Render a generate_report() result as a PDF styled after NAPIC's own Laporan-IHRM layout:
colored section header bars, a bar/trend combo chart per section, and small inset data
tables (a baseline year, and the latest two years' Index + Average Price) next to each
category's trend chart.

Per CLAUDE.md, the goal is analytical/narrative equivalence, not pixel-perfect reproduction —
this does not attempt to clone NAPIC's exact page design. No government crest or ministry
logo is reproduced anywhere; every page carries a visible DRAFT disclaimer, since this is
AI-generated research output, not an official NAPIC publication.

Usage (standalone — runs the full Dify pipeline itself):
    python scripts/render_pdf_report.py data/raw/2026_Jadual-IHRM-Q1-2026P.xlsx

Normally called from scripts/app.py with an already-computed generate_report() result instead,
so the Dify calls aren't repeated.
"""

import sys
from datetime import datetime
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from svglib.svglib import svg2rlg

sys.path.insert(0, str(Path(__file__).resolve().parent))
from prepare_analytics_summary import QUARTER_ORDER

ACCENT = colors.HexColor("#1F3B73")
INK = colors.HexColor("#1B2430")
INK_SOFT = colors.HexColor("#55606A")
BORDER = colors.HexColor("#D9DDD1")
DRAFT_GOLD = colors.HexColor("#8C6A22")
TABLE_HEAD = colors.HexColor("#DCEAE0")
TABLE_LABEL = colors.HexColor("#EEF0EC")

PAGE_SIZE = A4
MARGIN = 2.0 * cm
CONTENT_WIDTH = PAGE_SIZE[0] - 2 * MARGIN


def _styles():
    ss = getSampleStyleSheet()
    return {
        "body": ParagraphStyle(
            "MHPIBody", parent=ss["BodyText"], fontName="Helvetica", fontSize=10, leading=14, textColor=INK
        ),
        "title": ParagraphStyle(
            "MHPITitle", parent=ss["Title"], fontName="Helvetica-Bold", fontSize=20, textColor=INK, spaceAfter=6
        ),
        "meta": ParagraphStyle(
            "MHPIMeta", parent=ss["Normal"], fontName="Helvetica", fontSize=9, textColor=INK_SOFT, spaceAfter=4
        ),
        "draft": ParagraphStyle(
            "MHPIDraft",
            parent=ss["Normal"],
            fontName="Helvetica-Oblique",
            fontSize=9,
            textColor=DRAFT_GOLD,
            spaceAfter=16,
        ),
    }


def _narrative_paragraph(text, style):
    return Paragraph(escape(text).replace("\n\n", "<br/><br/>"), style)


def _svg_flowable(svg_path, max_width):
    drawing = svg2rlg(str(svg_path))
    scale = max_width / drawing.width
    drawing.width *= scale
    drawing.height *= scale
    drawing.scale(scale, scale)
    return drawing


def _section_header_bar(title):
    t = Table([[title]], colWidths=[CONTENT_WIDTH])
    t.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), ACCENT),
                ("TEXTCOLOR", (0, 0), (-1, -1), colors.white),
                ("FONTNAME", (0, 0), (-1, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 12),
                ("LEFTPADDING", (0, 0), (-1, -1), 10),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    return t


def _national_series(records, category):
    """Malaysia-level rows for one category, oldest first."""
    return sorted(
        (
            r
            for r in records
            if r["house_category"] == category and r["state"] == "Malaysia" and r.get("index_value") is not None
        ),
        key=lambda r: (r["year"], QUARTER_ORDER[r["quarter"]]),
    )


def _small_table(data):
    t = Table(data, colWidths=[3.0 * cm] * len(data[0]))
    t.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), TABLE_LABEL),
                ("BACKGROUND", (1, 0), (-1, 0), TABLE_HEAD),
                ("GRID", (0, 0), (-1, -1), 0.5, BORDER),
                ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("TEXTCOLOR", (0, 0), (-1, -1), INK),
                ("ALIGN", (1, 0), (-1, -1), "CENTER"),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    return t


def _price_cell(row):
    price = row.get("average_price")
    return f"RM {price:,.0f}" if price is not None else "n/a"


def _baseline_table(records, category):
    """Earliest year on record for this category, matching NAPIC's 'Year 2010' baseline box."""
    series = _national_series(records, category)
    if not series:
        return None
    first = series[0]
    return _small_table(
        [
            ["Year", str(first["year"])],
            ["Index", f"{first['index_value']:.1f}"],
            ["Avg. price", _price_cell(first)],
        ]
    )


def _latest_two_years_table(records, category):
    """Latest 2 distinct years (last available quarter each), matching NAPIC's inset box."""
    series = _national_series(records, category)
    if not series:
        return None
    by_year = {}
    for r in series:
        by_year[r["year"]] = r  # series is oldest-first, so this lands on each year's latest quarter
    years = sorted(by_year)[-2:]
    if not years:
        return None
    return _small_table(
        [
            ["Year"] + [str(y) for y in years],
            ["Index"] + [f"{by_year[y]['index_value']:.1f}" for y in years],
            ["Avg. price"] + [_price_cell(by_year[y]) for y in years],
        ]
    )


def _cover_flowables(styles, year, quarter, src_name, generated_at):
    return [
        Spacer(1, 2 * cm),
        Paragraph("NAPIC Malaysian House Price Index (MHPI)", styles["title"]),
        Paragraph(f"Draft Quarterly Report &mdash; {year} {quarter}", styles["meta"]),
        Spacer(1, 0.4 * cm),
        Paragraph(
            "DRAFT &mdash; AI-generated, requires human validation before acceptance. "
            "Not an official NAPIC publication.",
            styles["draft"],
        ),
        Paragraph(f"Source workbook: {escape(src_name)}", styles["meta"]),
        Paragraph(f"Generated: {generated_at}", styles["meta"]),
        Paragraph(
            "Pipeline: analytics_summary (n8n/Python) &rarr; Dify workflow &rarr; Ollama llama3.2:3b.",
            styles["meta"],
        ),
        PageBreak(),
    ]


def _footer(canvas, doc):
    canvas.saveState()
    canvas.setFont("Helvetica-Oblique", 7.5)
    canvas.setFillColor(INK_SOFT)
    canvas.drawString(MARGIN, 1.2 * cm, "DRAFT — AI-generated, not an official NAPIC publication")
    canvas.drawRightString(PAGE_SIZE[0] - MARGIN, 1.2 * cm, f"Page {doc.page}")
    canvas.restoreState()


def render_pdf_report(result, out_dir, lang="en"):
    """Build <out_dir>/{year}_{quarter}_MHPI_Draft_Report.pdf from a generate_report() result.

    lang is accepted but only "en" is implemented today — kept so a later bilingual BM+EN
    layout is an addition, not a signature change.
    """
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{result['year']}_{result['quarter']}_MHPI_Draft_Report.pdf"

    styles = _styles()
    story = _cover_flowables(
        styles, result["year"], result["quarter"], result["src_name"], datetime.now().strftime("%Y-%m-%d %H:%M")
    )

    records = result["records"]
    chart_paths = result["chart_paths"]
    section_titles = result["section_titles"]
    trend_category_for_section = result["trend_category_for_section"]
    order = result["order"]

    for i, key in enumerate(order):
        story.append(_section_header_bar(section_titles[key]))
        story.append(Spacer(1, 0.3 * cm))

        if key in chart_paths:
            story.append(_svg_flowable(chart_paths[key], CONTENT_WIDTH))
            story.append(Spacer(1, 0.3 * cm))

        trend_cat = trend_category_for_section.get(key)
        if trend_cat and f"trend:{trend_cat}" in chart_paths:
            story.append(_svg_flowable(chart_paths[f"trend:{trend_cat}"], CONTENT_WIDTH))
            story.append(Spacer(1, 0.3 * cm))

            baseline = _baseline_table(records, trend_cat)
            latest2 = _latest_two_years_table(records, trend_cat)
            if baseline and latest2:
                combo = Table([[baseline, latest2]], colWidths=[CONTENT_WIDTH / 2] * 2)
                combo.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP")]))
                story.append(combo)
                story.append(Spacer(1, 0.3 * cm))

        story.append(_narrative_paragraph(result["sections"][key], styles["body"]))
        if i < len(order) - 1:
            story.append(PageBreak())

    doc = SimpleDocTemplate(
        str(out_path),
        pagesize=PAGE_SIZE,
        leftMargin=MARGIN,
        rightMargin=MARGIN,
        topMargin=MARGIN,
        bottomMargin=MARGIN,
        title=f"NAPIC MHPI Draft Report {result['year']} {result['quarter']}",
    )
    doc.build(story, onFirstPage=_footer, onLaterPages=_footer)
    return out_path


def main():
    if len(sys.argv) != 2:
        print("Usage: python scripts/render_pdf_report.py <path-to-jadual-ihrm.xlsx>")
        sys.exit(1)

    from generate_full_report import check_dify_reachable, generate_report, load_env

    src = Path(sys.argv[1])
    repo_root = Path(__file__).resolve().parent.parent
    env = load_env(repo_root)
    base_url, api_key = env["DIFY_API_BASE_URL"], env["DIFY_API_KEY"]

    reachable, message = check_dify_reachable(base_url)
    if not reachable:
        print(message)
        sys.exit(1)

    print(f"Parsing {src.name} ...")
    result = generate_report(
        src, repo_root, base_url, api_key, progress_cb=lambda label: print(f"Generating: {label} ...")
    )
    out_path = render_pdf_report(result, repo_root / "reports")
    print()
    print(f"Wrote PDF -> {out_path}")


if __name__ == "__main__":
    main()
