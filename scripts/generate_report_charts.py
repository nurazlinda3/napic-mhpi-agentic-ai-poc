"""
Render SVG bar charts (national category comparison + per-category state-level annual
change) from a parsed workbook, for embedding in the generated MHPI markdown report.

Dependency-free by design (no matplotlib) — charts are hand-built SVG using the same visual
language as the report's HTML/artifact presentation (green = positive annual change, red =
negative annual change). generate_full_report.py imports write_charts()/CHART_SLUGS from here
so the full pipeline embeds these automatically; this script can also be run standalone to
(re)generate chart files without calling Dify.

Usage:
    python scripts/generate_report_charts.py data/raw/2026_Jadual-IHRM-Q1-2026P.xlsx
"""

import sys
from html import escape
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from prepare_analytics_summary import QUARTER_ORDER, parse_workbook

ALL_CATEGORIES = ["All House", "Terraced", "High-Rise", "Semi-Detached", "Detached"]
TYPE_CATEGORIES = ["Terraced", "High-Rise", "Semi-Detached", "Detached"]

# Maps the same section keys generate_full_report.py uses to a filesystem-safe chart slug.
CHART_SLUGS = {
    "overview": "overview",
    "by_type": "by_type",
    "All House": "all_house",
    "Terraced": "terraced",
    "High-Rise": "high_rise",
    "Semi-Detached": "semi_detached",
    "Detached": "detached",
}

# National index-point + annual-change trend chart per category, in the style of NAPIC's own
# Laporan IHRM "Chart 1" (index bars + annual-change line, plotted over time) — see
# evaluation/2026-q1-full-report.md for the source comparison that motivated adding these.
TREND_SLUGS = {
    "All House": "trend_all_house",
    "Terraced": "trend_terraced",
    "High-Rise": "trend_high_rise",
    "Semi-Detached": "trend_semi_detached",
    "Detached": "trend_detached",
}
TREND_QUARTERS = 12

UP = "#2f7d5a"
DOWN = "#b4472f"
INK = "#1b2430"
INK_SOFT = "#52596b"
LINE = "#dee1e8"
TREND_BAR = "#c9a869"
TREND_LINE = "#1b2430"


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


def latest_state_items(records, category):
    year, quarter = latest_year_quarter(records, category)
    subset = [
        r
        for r in records
        if r["house_category"] == category
        and r["year"] == year
        and r["quarter"] == quarter
        and r["state"] != "Malaysia"
        and r.get("annual_change") is not None
    ]
    subset.sort(key=lambda r: r["annual_change"], reverse=True)
    return [{"label": r["state"], "annual_change": r["annual_change"]} for r in subset]


def national_trend_series(records, category, n=TREND_QUARTERS):
    """Last n quarters of the national (Malaysia) series for one category, oldest first."""
    subset = [
        r
        for r in records
        if r["house_category"] == category
        and r["state"] == "Malaysia"
        and r.get("index_value") is not None
        and r.get("annual_change") is not None
    ]
    subset.sort(key=lambda r: (r["year"], QUARTER_ORDER[r["quarter"]]))
    subset = subset[-n:]
    return [
        {
            "label": f"{r['quarter']} {str(r['year'])[2:]}",
            "index_value": r["index_value"],
            "annual_change": r["annual_change"],
        }
        for r in subset
    ]


def build_chart_items(records):
    items = {}
    overview = [
        {"label": cat, "annual_change": national_row(records, cat)["annual_change"]}
        for cat in ALL_CATEGORIES
        if national_row(records, cat)
    ]
    items["overview"] = sorted(overview, key=lambda d: d["annual_change"], reverse=True)

    by_type = [
        {"label": cat, "annual_change": national_row(records, cat)["annual_change"]}
        for cat in TYPE_CATEGORIES
        if national_row(records, cat)
    ]
    items["by_type"] = sorted(by_type, key=lambda d: d["annual_change"], reverse=True)

    for cat in ALL_CATEGORIES:
        items[cat] = latest_state_items(records, cat)
    return items


def render_bar_chart_svg(items, width=680, row_h=24, gap=6, label_width=150):
    """Horizontal diverging bar chart, zero-centered, one row per item."""
    max_abs = max((abs(d["annual_change"]) for d in items), default=1) or 1
    chart_width = max(width - label_width - 70, 120)
    bar_max = chart_width / 2
    zero_x = label_width + bar_max
    total_h = len(items) * (row_h + gap) - gap

    rows = []
    for j, d in enumerate(items):
        val = d["annual_change"]
        bar_len = (abs(val) / max_abs) * bar_max
        is_up = val >= 0
        x = zero_x if is_up else zero_x - bar_len
        y = j * (row_h + gap)
        color = UP if is_up else DOWN
        value_x = zero_x + bar_len + 6 if is_up else zero_x - bar_len - 6
        anchor = "start" if is_up else "end"
        rows.append(
            f'<text x="{label_width - 10}" y="{y + row_h / 2 + 4:.1f}" text-anchor="end" '
            f'font-size="12" font-family="Segoe UI, Arial, sans-serif" fill="{INK_SOFT}">'
            f'{escape(str(d["label"]))}</text>'
        )
        rows.append(
            f'<rect x="{x:.1f}" y="{y}" width="{max(bar_len, 1):.1f}" height="{row_h - 6}" '
            f'rx="2" fill="{color}"></rect>'
        )
        rows.append(
            f'<text x="{value_x:.1f}" y="{y + row_h / 2 + 4:.1f}" text-anchor="{anchor}" '
            f'font-size="12" font-family="Segoe UI, Arial, sans-serif" fill="{INK}">{val:+.2f}%</text>'
        )

    body = "".join(rows)
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {total_h}" '
        f'width="{width}" height="{total_h}">'
        f'<rect x="0" y="0" width="{width}" height="{total_h}" fill="#ffffff"/>'
        f'<line x1="{zero_x}" y1="0" x2="{zero_x}" y2="{total_h}" stroke="{LINE}" stroke-width="1"/>'
        f"{body}</svg>"
    )


def render_trend_chart_svg(points, width=680, height=260):
    """Combo chart: index-point bars (left axis) + annual-change line (right axis) over
    time, matching NAPIC's own "Chart 1: Index Point and Annual Change" layout."""
    margin_left, margin_right = 46, 46
    margin_top, margin_bottom = 20, 34
    plot_w = width - margin_left - margin_right
    plot_h = height - margin_top - margin_bottom
    n = len(points)
    slot_w = plot_w / n
    bar_w = slot_w * 0.55

    index_max = max(p["index_value"] for p in points) * 1.2
    changes = [p["annual_change"] for p in points]
    change_max = max(max(changes), 0) * 1.4 or 1
    change_min = min(min(changes), 0) * 1.4

    def bar_x(i):
        return margin_left + i * slot_w + (slot_w - bar_w) / 2

    def index_y(v):
        return margin_top + plot_h - (v / index_max) * plot_h

    def change_y(v):
        span = change_max - change_min
        return margin_top + plot_h - ((v - change_min) / span) * plot_h

    parts = [f'<rect x="0" y="0" width="{width}" height="{height}" fill="#ffffff"/>']

    zero_y = change_y(0)
    parts.append(
        f'<line x1="{margin_left}" y1="{zero_y:.1f}" x2="{width - margin_right}" y2="{zero_y:.1f}" '
        f'stroke="{LINE}" stroke-width="1" stroke-dasharray="3,3"/>'
    )
    parts.append(
        f'<line x1="{margin_left}" y1="{margin_top}" x2="{margin_left}" y2="{height - margin_bottom}" stroke="{LINE}"/>'
    )
    parts.append(
        f'<line x1="{margin_left}" y1="{height - margin_bottom}" x2="{width - margin_right}" '
        f'y2="{height - margin_bottom}" stroke="{LINE}"/>'
    )

    line_points = []
    for i, p in enumerate(points):
        bx = bar_x(i)
        bh = plot_h - (index_y(p["index_value"]) - margin_top)
        by = index_y(p["index_value"])
        parts.append(f'<rect x="{bx:.1f}" y="{by:.1f}" width="{bar_w:.1f}" height="{bh:.1f}" fill="{TREND_BAR}"/>')
        cx = bx + bar_w / 2
        cy = change_y(p["annual_change"])
        line_points.append((cx, cy))
        if i == 0 or i == n - 1:
            # Place the endpoint index-value label wherever it lands farthest from this
            # point's change-line marker, so the two never collide regardless of sign.
            baseline_y = height - margin_bottom
            if abs(cy - by) > abs(cy - baseline_y):
                parts.append(
                    f'<text x="{cx:.1f}" y="{by - 6:.1f}" text-anchor="middle" font-size="9" '
                    f'font-family="Segoe UI, Arial, sans-serif" fill="{INK}">{p["index_value"]:.1f}</text>'
                )
            else:
                parts.append(
                    f'<text x="{cx:.1f}" y="{baseline_y - 8:.1f}" text-anchor="middle" font-size="9" '
                    f'font-family="Segoe UI, Arial, sans-serif" fill="#ffffff">{p["index_value"]:.1f}</text>'
                )
        label_dy = -10 if p["annual_change"] >= 0 else 15
        parts.append(
            f'<text x="{cx:.1f}" y="{cy + label_dy:.1f}" text-anchor="middle" font-size="9" '
            f'font-family="Segoe UI, Arial, sans-serif" fill="{TREND_LINE}">{p["annual_change"]:+.1f}%</text>'
        )
        parts.append(
            f'<text x="{cx:.1f}" y="{height - margin_bottom + 14:.1f}" text-anchor="middle" font-size="9" '
            f'font-family="Segoe UI, Arial, sans-serif" fill="{INK_SOFT}">{escape(p["label"])}</text>'
        )

    poly = " ".join(f"{x:.1f},{y:.1f}" for x, y in line_points)
    parts.append(f'<polyline points="{poly}" fill="none" stroke="{TREND_LINE}" stroke-width="2"/>')
    for x, y in line_points:
        parts.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="2.5" fill="{TREND_LINE}"/>')

    body = "".join(parts)
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}">{body}</svg>'


def write_charts(records, out_dir):
    """Render every chart to <out_dir>/<slug>.svg. Returns {section_key: Path}."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    items_by_key = build_chart_items(records)
    written = {}
    for key, slug in CHART_SLUGS.items():
        items = items_by_key.get(key)
        if not items:
            continue
        svg = render_bar_chart_svg(items)
        path = out_dir / f"{slug}.svg"
        path.write_text(svg, encoding="utf-8")
        written[key] = path

    for cat, slug in TREND_SLUGS.items():
        points = national_trend_series(records, cat)
        if not points:
            continue
        svg = render_trend_chart_svg(points)
        path = out_dir / f"{slug}.svg"
        path.write_text(svg, encoding="utf-8")
        written[f"trend:{cat}"] = path

    return written


def main():
    if len(sys.argv) != 2:
        print("Usage: python scripts/generate_report_charts.py <path-to-jadual-ihrm.xlsx>")
        sys.exit(1)

    src = Path(sys.argv[1])
    repo_root = Path(__file__).resolve().parent.parent
    records = parse_workbook(src)
    out_dir = repo_root / "reports" / "charts"
    written = write_charts(records, out_dir)
    for key, path in written.items():
        print(f"Wrote {key} -> {path}")


if __name__ == "__main__":
    main()
