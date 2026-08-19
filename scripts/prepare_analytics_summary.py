"""
Parse a raw NAPIC "Jadual-IHRM" quarterly workbook into a tidy analytics_summary
(the structured input the Dify workflow's User Input node consumes).

Usage:
    python scripts/prepare_analytics_summary.py data/raw/2025_Jadual-IHRM-Q4-2025P.xlsx

This is the reference implementation referred to by CLAUDE.md / infra/README.md — the same
transform logic gets ported into n8n's Code node for the automated M5 pipeline. Kept here as a
standalone, testable script so the extraction logic can be validated against known reference
figures before it's embedded in a workflow node.

Sheet mapping (confirmed by inspecting the raw workbook's sheet titles):
    TABLE I / II    -> All House        (index / average price, by state)
    TABLE IV / V    -> Terraced         (index / average price, by state)
    TABLE IX / X    -> High-Rise        (index / average price, by state / region)
    TABLE XI / XII  -> Semi-Detached    (index / average price, by state)
    TABLE XIII/XIV  -> Detached         (index / average price, by state)
    CHANGE          -> national All House time series (used for the Overview section)

Each of TABLE I/IV/IX/XI/XIII and TABLE II/V/X/XII/XIV shares the same wide layout: a merged
year header row, a quarter header row (Q1..Q4 repeating), and one row per state/region with one
value per year-quarter column. This script unpivots that layout into tidy rows.
"""

import json
import sys
from pathlib import Path

import openpyxl

CATEGORY_SHEETS = {
    "All House": ("TABLE I", "TABLE II"),
    "Terraced": ("TABLE IV", "TABLE V"),
    "High-Rise": ("TABLE IX", "TABLE X"),
    "Semi-Detached": ("TABLE XI", "TABLE XII"),
    "Detached": ("TABLE XIII", "TABLE XIV"),
}

QUARTER_ORDER = {"Q1": 1, "Q2": 2, "Q3": 3, "Q4": 4}

REQUIRED_SHEETS = {sheet for pair in CATEGORY_SHEETS.values() for sheet in pair} | {"CHANGE"}


def validate_workbook_schema(file):
    """Return the required sheet names missing from the workbook (empty list = OK).

    file may be a path or a file-like object (e.g. a BytesIO of an uploaded file) — callers
    reading from an upload should validate before persisting anything to disk, and should
    seek(0) the stream afterwards if they intend to pass it to parse_workbook() next.
    """
    wb = openpyxl.load_workbook(file, read_only=True)
    missing = sorted(REQUIRED_SHEETS - set(wb.sheetnames))
    wb.close()
    return missing


def _clean(value):
    if isinstance(value, str):
        return value.strip()
    return value


def _as_number(value):
    """Some of the most recent (preliminary) quarters in these workbooks store their
    figures as text rather than a numeric cell — e.g. index values as "234.2" instead
    of the number 234.2, or average prices as "492,746" with a thousands separator.
    Coerce both instead of silently dropping the latest data."""
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        try:
            return float(value.strip().replace(",", ""))
        except ValueError:
            return None
    return None


def _find_header_row(ws, search_rows=10):
    """Most sheets have the "State" / year header on row 4, but at least one (TABLE XI)
    has it shifted down one row. Locate it by content instead of assuming a fixed row
    number, since a hardcoded row 4 silently produces zero index_value records on a
    sheet where the real header is elsewhere (year_by_idx ends up all-None)."""
    for row in ws.iter_rows(min_row=1, max_row=search_rows):
        first = _clean(row[0].value) if len(row) else None
        if isinstance(first, str) and first.strip().lower().startswith("state"):
            return row[0].row
    raise ValueError(f"Could not locate the 'State' header row in sheet '{ws.title}'")


def parse_wide_state_table(ws, value_field):
    """Unpivot one TABLE-style sheet (year/quarter columns x state rows) into tidy dicts.

    Cells are addressed by position (enumerate), not cell.column: openpyxl's read-only
    mode returns lightweight EmptyCell placeholders for blank cells that don't expose a
    usable .column attribute.
    """
    header_row_num = _find_header_row(ws)
    year_row = [c.value for c in next(ws.iter_rows(min_row=header_row_num, max_row=header_row_num))]
    quarter_row = [c.value for c in next(ws.iter_rows(min_row=header_row_num + 1, max_row=header_row_num + 1))]

    year_by_idx = {}
    current_year = None
    for idx, v in enumerate(year_row):
        if idx < 1:
            continue
        v = _clean(v)
        if v is not None:
            current_year = int(v)
        year_by_idx[idx] = current_year

    quarter_by_idx = {}
    max_idx = 1
    for idx, v in enumerate(quarter_row):
        v = _clean(v)
        # The latest quarter in a "P" (preliminary) release is labelled e.g. "Q4P";
        # normalise it to "Q4" so it isn't silently dropped.
        if isinstance(v, str) and v.endswith("P") and v[:-1] in QUARTER_ORDER:
            v = v[:-1]
        if idx >= 1 and v in QUARTER_ORDER:
            quarter_by_idx[idx] = v
            max_idx = max(max_idx, idx)

    records = []
    started = False
    for row in ws.iter_rows(min_row=header_row_num + 2, max_row=ws.max_row):
        values = [c.value for c in row]
        if not values:
            continue
        state = _clean(values[0])
        # Data rows have a numeric value in the first data column; subheader/title
        # rows (e.g. "All House Price Index...") only populate column A.
        probe = values[1] if len(values) > 1 else None
        is_data_row = bool(state) and _as_number(probe) is not None
        if is_data_row:
            started = True
        elif started:
            # Sheets in this workbook stack a second block below the index/price
            # grid (e.g. "Annual House Price Change (% Change Over 12 Months)")
            # that repeats the same state names under the same header columns.
            # Stop at the first blank row after the grid so that block is never
            # mistaken for more rows of the grid we actually want.
            break
        else:
            continue
        for idx in range(1, min(max_idx + 1, len(values))):
            year = year_by_idx.get(idx)
            quarter = quarter_by_idx.get(idx)
            v = _as_number(values[idx])
            if year is None or quarter is None or v is None:
                continue
            records.append(
                {
                    "year": year,
                    "quarter": quarter,
                    "state": state,
                    value_field: round(float(v), 2),
                }
            )
    return records


def build_category_records(wb, category, index_sheet, price_sheet):
    index_records = parse_wide_state_table(wb[index_sheet], "index_value")
    price_records = parse_wide_state_table(wb[price_sheet], "average_price")

    by_key = {}
    for rec in index_records:
        key = (rec["year"], rec["quarter"], rec["state"])
        by_key[key] = {**rec}
    for rec in price_records:
        key = (rec["year"], rec["quarter"], rec["state"])
        by_key.setdefault(key, {"year": rec["year"], "quarter": rec["quarter"], "state": rec["state"]})
        by_key[key]["average_price"] = rec["average_price"]

    merged = list(by_key.values())
    for rec in merged:
        rec["house_category"] = category
    return merged


def add_changes(records):
    """Compute quarter-on-quarter and year-on-year % change per (state, house_category)."""
    by_series = {}
    for rec in records:
        key = (rec["state"], rec["house_category"])
        by_series.setdefault(key, []).append(rec)

    for series in by_series.values():
        series.sort(key=lambda r: (r["year"], QUARTER_ORDER[r["quarter"]]))
        for i, rec in enumerate(series):
            rec["quarterly_change"] = None
            rec["annual_change"] = None
            if "index_value" not in rec:
                continue
            if i >= 1 and "index_value" in series[i - 1]:
                prev = series[i - 1]["index_value"]
                if prev:
                    rec["quarterly_change"] = round((rec["index_value"] - prev) / prev * 100, 2)
            if i >= 4 and "index_value" in series[i - 4]:
                prev_year = series[i - 4]["index_value"]
                if prev_year:
                    rec["annual_change"] = round((rec["index_value"] - prev_year) / prev_year * 100, 2)
            rec["remarks"] = ""
    return records


def parse_workbook(path):
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    all_records = []
    for category, (index_sheet, price_sheet) in CATEGORY_SHEETS.items():
        recs = build_category_records(wb, category, index_sheet, price_sheet)
        all_records.extend(recs)
    add_changes(all_records)
    return all_records


def latest_quarter_summary_text(records, category="All House"):
    """Build the flat text block pasted into Dify's analytics_summary input variable."""
    subset = [r for r in records if r["house_category"] == category and r.get("annual_change") is not None]
    if not subset:
        return "No records with a computed annual change were found."
    latest_year = max(r["year"] for r in subset)
    latest_records = [r for r in subset if r["year"] == latest_year]
    latest_quarter = max(latest_records, key=lambda r: QUARTER_ORDER[r["quarter"]])["quarter"]
    latest_records = [r for r in latest_records if r["quarter"] == latest_quarter]

    national = next((r for r in latest_records if r["state"] == "Malaysia"), None)
    states = sorted(
        (r for r in latest_records if r["state"] != "Malaysia"),
        key=lambda r: r["annual_change"],
        reverse=True,
    )

    def _price(r):
        p = r.get("average_price")
        return f"RM{p:,.0f}" if p is not None else "not available"

    lines = [
        f"NAPIC Malaysian House Price Index (MHPI) - {category} - {latest_year} {latest_quarter}",
        "",
    ]
    if national:
        lines.append(
            f"National (All House) MHPI annual change: {national['annual_change']}% "
            f"(index {national['index_value']}, average price {_price(national)})"
        )
    lines.append("")
    lines.append("Annual change by state (highest to lowest):")
    for r in states:
        lines.append(
            f"- {r['state']}: annual change {r['annual_change']}%, "
            f"quarterly change {r['quarterly_change']}%, "
            f"index {r['index_value']}, average price {_price(r)}"
        )
    return "\n".join(lines)


def main():
    if len(sys.argv) != 2:
        print("Usage: python scripts/prepare_analytics_summary.py <path-to-jadual-ihrm.xlsx>")
        sys.exit(1)

    src = Path(sys.argv[1])
    records = parse_workbook(src)

    out_dir = Path(__file__).resolve().parent.parent / "data" / "prepared"
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = src.stem

    json_path = out_dir / f"{stem}_analytics_summary.json"
    json_path.write_text(json.dumps(records, indent=2), encoding="utf-8")

    text_path = out_dir / f"{stem}_analytics_summary.txt"
    text_path.write_text(latest_quarter_summary_text(records), encoding="utf-8")

    print(f"Wrote {len(records)} tidy records -> {json_path}")
    print(f"Wrote Dify-ready summary text -> {text_path}")
    print()
    print(text_path.read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()
