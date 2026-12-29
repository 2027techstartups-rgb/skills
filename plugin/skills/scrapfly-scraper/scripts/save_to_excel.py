"""Save Scrapfly research results (CSV) into the target-agencies Excel workbook.

Usage: python -I save_to_excel.py <results.csv> ["<out.xlsx>"]
Default out: "target agencies.xlsx" in the current working folder

If the workbook already has a 'Target Agencies' sheet, its rows are kept and merged:
a CSV row with the same Full name + Agency replaces the old row; new rows are added.
"""
import csv, re, sys
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

import os
from openpyxl import load_workbook
src = sys.argv[1]
out = os.path.abspath(sys.argv[2] if len(sys.argv) > 2 else "target agencies.xlsx")
rows = list(csv.reader(open(src, encoding="utf-8")))
header, new = rows[0], rows[1:]
merged = {}
if os.path.exists(out):
    old = load_workbook(out)
    if "Target Agencies" in old.sheetnames:
        ows = old["Target Agencies"]
        oh = [c.value for c in ows[1]]
        for r in ows.iter_rows(min_row=2, values_only=True):
            d = dict(zip(oh, r))
            row = ["" if d.get(h) is None else str(d.get(h)) for h in header]
            merged[(row[0].lower(), row[2].lower())] = row
added = sum(1 for r in new if (r[0].lower(), r[2].lower()) not in merged)
for r in new:
    merged[(r[0].lower(), r[2].lower())] = r
data = list(merged.values())
order = {"High": 0, "Medium": 1, "Low": 2, "Not confirmed": 3}
ci = header.index("Confidence")
data.sort(key=lambda r: (order.get(r[ci], 9), r[header.index("Country")]))

F = "Arial"
wb = Workbook(); ws = wb.active; ws.title = "Target Agencies"
ws.append(header)
for r in data: ws.append(r)
thin = Side(style="thin", color="D0D0D0")
fills = {"High": "E2F0D9", "Medium": "FFF2CC", "Low": "FCE4D6", "Not confirmed": "EDEDED"}
widths = {"Full name": 24, "Job title": 26, "Agency": 20, "Country": 22, "Website": 28,
          "LinkedIn profile": 30, "Agency LinkedIn": 30, "Type": 18, "Verification": 55,
          "Source": 45, "Confidence": 14, "Date checked": 13}
for c, h in enumerate(header, 1):
    cell = ws.cell(1, c); cell.font = Font(name=F, bold=True, color="FFFFFF")
    cell.fill = PatternFill("solid", fgColor="1F4E78")
    cell.alignment = Alignment(vertical="center", wrap_text=True)
    ws.column_dimensions[get_column_letter(c)].width = widths.get(h, 18)
link_cols = {header.index(h) + 1 for h in ("Website", "LinkedIn profile", "Agency LinkedIn", "Source")}
for r in range(2, ws.max_row + 1):
    conf = ws.cell(r, ci + 1).value
    for c in range(1, len(header) + 1):
        cell = ws.cell(r, c)
        cell.font = Font(name=F, size=10)
        cell.alignment = Alignment(vertical="top", wrap_text=True)
        cell.border = Border(top=thin, bottom=thin, left=thin, right=thin)
        if c in link_cols and isinstance(cell.value, str):
            m = re.search(r"https?://[^\s;,)]+", cell.value)
            if m:
                cell.hyperlink = m.group(0)
                cell.font = Font(name=F, size=10, color="0563C1", underline="single")
    ws.cell(r, ci + 1).fill = PatternFill("solid", fgColor=fills.get(conf, "FFFFFF"))
ws.freeze_panes = "B2"
ws.auto_filter.ref = ws.dimensions
ws.row_dimensions[1].height = 30

n = wb.create_sheet("Notes")
notes = [
    ("About this file", ""),
    ("What", "Founders, C-suite and directors of B2B agencies that run LinkedIn outreach for clients (LeadForge target audience)."),
    ("Countries", "India, US, UK"),
    ("Method", "Scrapfly page scraping (no anti-bot bypass, no LinkedIn) plus web search; UK directors checked on Companies House where reachable."),
    ("Date checked", data[0][header.index("Date checked")] if data else ""),
    ("", ""),
    ("Confidence", "Meaning"),
    ("High", "Agency's own site or Companies House, or two independent sources agree"),
    ("Medium", "One credible source"),
    ("Low", "Weak, incomplete (e.g. first name only) or conflicting sources"),
    ("Not confirmed", "Agency fits, but no leader could be confirmed"),
    ("", ""),
    ("Rules", "No guessed names, titles or URLs ('Not found' instead). No private contact details. LinkedIn URLs only where a public page listed them."),
]
for row in notes: n.append(row)
for r in range(1, n.max_row + 1):
    for c in (1, 2):
        cell = n.cell(r, c); cell.font = Font(name=F, size=10, bold=(c == 1 or r in (1, 7)))
        cell.alignment = Alignment(vertical="top", wrap_text=True)
    if n.cell(r, 1).value in fills: n.cell(r, 1).fill = PatternFill("solid", fgColor=fills[n.cell(r, 1).value])
n.column_dimensions["A"].width = 16; n.column_dimensions["B"].width = 100
try:
    wb.save(out)
except PermissionError:
    sys.exit(f"Cannot write {out}: close it in Excel and run again")
print(f"Saved {len(data)} rows ({added} new, {len(new) - added} updated) to {out}")
