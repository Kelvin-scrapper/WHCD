"""
WHCD scraper — Westpac Hedged Capital and Deposits

Source: Westpac Investor Centre presentations page
URL: https://www.westpac.com.au/about-westpac/investor-centre/events-and-presentations/presentations-agm/

Finds "Results Presentation" PDFs, extracts 4 values from the
"STRUCTURAL HEDGING" page via pdfplumber:
  - Group Capital hedge: amount ($bn) and term (years)
  - Domestic deposit hedge: amount ($bn) and term (years)

Period mapping from filename:
  1H[YY] (Interim) → ["{Y-1}-Q4", "{Y}-Q1"]
  FY[YY] or 2H[YY] (Full Year) → ["{Y}-Q2", "{Y}-Q3"]

Usage:
  cd WHCD
  python scraper.py
"""

import os
import re
import requests
import pdfplumber
from bs4 import BeautifulSoup

PAGE_URL = "https://www.westpac.com.au/about-westpac/investor-centre/events-and-presentations/presentations-agm/"
BASE_URL = "https://www.westpac.com.au"


def _determine_periods(filename: str) -> list:
    """Map PDF filename to quarterly period strings."""
    m = re.search(r"(1H|FY|2H)(\d{2})", filename, re.IGNORECASE)
    if not m:
        return []
    report_type = m.group(1).upper()
    year = 2000 + int(m.group(2))
    if report_type == "1H":
        return [f"{year - 1}-Q4", f"{year}-Q1"]
    else:
        return [f"{year}-Q2", f"{year}-Q3"]


def _parse_structural_hedges(text: str) -> dict | None:
    """
    Extract cap_am, dep_am, cap_term, dep_term from structural hedges page text.
    Uses the 2nd $Xbn value (current half average) from each hedge row.
    """
    normalized = " ".join(text.split())

    cap_m = re.search(
        r"Group Capital hedge\s+\$([\d.]+)bn\s+\$([\d.]+)bn\s+\$([\d.]+)bn\s+(\d+)\s*years",
        normalized,
        re.IGNORECASE,
    )
    dep_m = re.search(
        r"Domestic deposit hedge\s+\$([\d.]+)bn\s+\$([\d.]+)bn\s+\$([\d.]+)bn\s+(\d+)\s*years",
        normalized,
        re.IGNORECASE,
    )

    if not cap_m or not dep_m:
        return None

    return {
        "cap_am": float(cap_m.group(2)),
        "dep_am": float(dep_m.group(2)),
        "cap_term": float(cap_m.group(4)),
        "dep_term": float(dep_m.group(4)),
    }


def _extract_from_pdf(pdf_path: str) -> dict | None:
    """Find the structural hedges page and extract the 4 values."""
    with pdfplumber.open(pdf_path) as pdf:
        for page in pdf.pages:
            text = page.extract_text() or ""
            if "structural hed" in text.lower():
                values = _parse_structural_hedges(text)
                if values:
                    return values
    return None


def fetch_rates(downloads_dir: str = "downloads") -> dict:
    """
    Fetch Westpac structural hedge data from investor page.

    Returns:
        {"records": [{"date": "YYYY-QX", "cap_am": float, "dep_am": float,
                      "cap_term": float, "dep_term": float}, ...]}
    """
    os.makedirs(downloads_dir, exist_ok=True)
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}

    r = requests.get(PAGE_URL, headers=headers, timeout=30)
    r.raise_for_status()
    soup = BeautifulSoup(r.text, "html.parser")

    presentation_links = []
    for a in soup.find_all("a", href=True):
        href = a["href"]
        text = a.get_text(strip=True)
        if (
            "presentation" in text.lower()
            and "pdf" in href.lower()
            and "results" in text.lower()
            and "financial" in text.lower()
        ):
            if href.startswith("/"):
                href = BASE_URL + href
            presentation_links.append((text, href))

    print(f"[scraper] Found {len(presentation_links)} presentation PDF(s)")

    records = []

    for link_text, pdf_url in presentation_links:
        filename = os.path.basename(pdf_url)
        periods = _determine_periods(filename)
        if not periods:
            print(f"[scraper] Cannot determine periods from: {filename}")
            continue

        pdf_path = os.path.join(downloads_dir, filename)

        if not os.path.exists(pdf_path):
            print(f"[scraper] Downloading {filename}...")
            resp = requests.get(pdf_url, headers=headers, timeout=120)
            resp.raise_for_status()
            with open(pdf_path, "wb") as f:
                f.write(resp.content)
        else:
            print(f"[scraper] Using cached {filename}")

        print(f"[scraper] Extracting from {filename}...")
        values = _extract_from_pdf(pdf_path)
        if not values:
            print(f"[scraper] WARNING: Could not extract values from {filename}")
            continue

        for period in periods:
            records.append(
                {
                    "date": period,
                    "cap_am": values["cap_am"],
                    "dep_am": values["dep_am"],
                    "cap_term": values["cap_term"],
                    "dep_term": values["dep_term"],
                }
            )
            print(
                f"[scraper]   {period}: cap=${values['cap_am']}bn/{values['cap_term']}yr "
                f"dep=${values['dep_am']}bn/{values['dep_term']}yr"
            )

    return {"records": records}


if __name__ == "__main__":
    result = fetch_rates()
    for rec in result["records"]:
        print(rec)
