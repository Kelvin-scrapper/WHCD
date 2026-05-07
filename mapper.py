"""
WHCD mapper — Westpac Hedged Capital and Deposits

Raw source: Westpac Results Presentation PDFs (semi-annual).
Append model: load existing xlsx, deduplicate by YYYY-QX period, sort ascending.

Output format: AfricaAI 2-header-row, quarterly-append model.
  Row 0: timeseries CODEs
  Row 1: timeseries descriptions
  Row 2+: YYYY-QX | cap_am | dep_am | cap_term | dep_term

Column order:
  [0] date                    (YYYY-QX)
  [1] WHCD.CAPAM.Q            — Capital amount hedge ($bn)
  [2] WHCD.DEPAM.Q            — Deposit amount hedge ($bn)
  [3] WHCD.CAPTERM.Q          — Capital years hedge (years)
  [4] WHCD.DEPTERM.Q          — Deposit years hedge (years)
"""

import sys

import openpyxl
import pandas as pd

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

COLUMN_HEADERS = {
    "codes": [
        None,
        "WHCD.CAPAM.Q",
        "WHCD.DEPAM.Q",
        "WHCD.CAPTERM.Q",
        "WHCD.DEPTERM.Q",
    ],
    "descriptions": [
        None,
        "Capital amount hedge",
        "Deposit amount hedge",
        "Capital years hedge",
        "Deposit years hedge",
    ],
}

_UNITS = {
    "WHCD.CAPAM.Q": "Billions of AUD",
    "WHCD.DEPAM.Q": "Billions of AUD",
    "WHCD.CAPTERM.Q": "Years",
    "WHCD.DEPTERM.Q": "Years",
}


def _load_existing(existing_path: str) -> list:
    """Load data rows (row 2+) from an existing xlsx."""
    wb = openpyxl.load_workbook(existing_path)
    ws = wb.active
    rows = []
    for row in ws.iter_rows(min_row=3, values_only=True):
        if row[0] is not None:
            rows.append(list(row[:5]))
    return rows


def map_to_output(scraped: dict, existing_path: str = None) -> pd.DataFrame:
    """
    Merge scraped records into existing history and return a sorted DataFrame
    in AfricaAI 2-header-row format.

    scraped: {"records": [{"date": "YYYY-QX", "cap_am", "dep_am",
                           "cap_term", "dep_term"}, ...]}
    """
    rows = []

    if existing_path:
        rows = _load_existing(existing_path)
        print(f"[mapper] Loaded {len(rows)} existing rows")

    existing_dates = {str(r[0]) for r in rows}
    new_count = 0

    if scraped and scraped.get("records"):
        for rec in scraped["records"]:
            d = rec["date"]
            if d not in existing_dates:
                rows.append(
                    [
                        d,
                        rec.get("cap_am"),
                        rec.get("dep_am"),
                        rec.get("cap_term"),
                        rec.get("dep_term"),
                    ]
                )
                existing_dates.add(d)
                new_count += 1

    if new_count:
        rows.sort(key=lambda r: str(r[0]))
        print(f"[mapper] Appended {new_count} new row(s)")
    else:
        print("[mapper] No new rows to append")

    out_rows = [COLUMN_HEADERS["codes"], COLUMN_HEADERS["descriptions"]] + rows
    return pd.DataFrame(out_rows)


def build_metadata_rows() -> list:
    meta = []
    for code, desc in zip(COLUMN_HEADERS["codes"][1:], COLUMN_HEADERS["descriptions"][1:]):
        meta.append(
            {
                "CODE": code,
                "DESCRIPTION": desc,
                "FREQUENCY": "Q",
                "UNIT": _UNITS.get(code, ""),
                "SOURCE": "Westpac Banking Corporation",
                "SOURCE_URL": "https://www.westpac.com.au/about-westpac/investor-centre/events-and-presentations/presentations-agm/",
                "NEXT_RELEASE_DATE": "",
            }
        )
    return meta
