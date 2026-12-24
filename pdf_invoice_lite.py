#!/usr/bin/env python3
"""PDF Invoice Batch Lite - offline invoice key-field extraction to CSV.

Reads one PDF or a folder of PDFs locally with pypdf, extracts
Date, Vendor, Invoice #, Currency and Total Amount with simple regex
heuristics, and prints a table (optionally writes CSV / JSON).

Text-based PDFs only. Image-only (scanned) or unreadable PDFs are flagged
CHECK instead of crashing.

Copyright (c) 2026 Jess Dev Tools. MIT License.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import logging
import os
import re
import sys
from decimal import Decimal, InvalidOperation

__version__ = "1.0.0"

FIELDS = ["file", "date", "vendor", "invoice_no", "currency", "total", "status", "notes"]

MONTHS = {m: i for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], start=1)}
MONTH_RE = r"(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)"

SYMBOL_CURRENCY = {"$": "USD", "\u20ac": "EUR", "\u00a3": "GBP", "RM": "MYR", "\u00a5": "JPY"}
ISO_CODES = ["USD", "EUR", "GBP", "MYR", "AUD", "CAD", "SGD", "HKD", "CNY", "JPY", "NZD", "CHF", "INR"]

DATE_LABELS = r"(?:invoice\s+date|receipt\s+date|issue\s+date|date\s+of\s+issue|date)"
SKIP_DATE_LABELS = r"(?:due|delivery|payment|ship|service)\s+date"

NUMBER = r"\d{1,3}(?:[.,\s]\d{3})+(?:[.,]\d{1,2})?|\d+(?:[.,]\d{1,2})?"
TOTAL_LABELS = [
    r"grand\s+total", r"amount\s+due", r"total\s+due", r"balance\s+due", r"invoice\s+total",
    r"total\s+amount", r"amount\s+payable", r"total\s*\(?[A-Z]{3}\)?", r"total",
]


class LiteError(Exception):
    pass


# ------------------------------------------------------------------ text
def extract_text(path):
    """Return (text, error). error is a short reason when the PDF cannot be read."""
    try:
        from pypdf import PdfReader
    except ImportError:
        raise LiteError("pypdf is not installed. Run: pip install -r requirements.txt")
    logging.getLogger("pypdf").setLevel(logging.CRITICAL)  # keep parser warnings off the console
    try:
        reader = PdfReader(path)
        if reader.is_encrypted:
            try:
                reader.decrypt("")
            except Exception:
                return "", "encrypted PDF"
        parts = []
        for page in reader.pages:
            parts.append(page.extract_text() or "")
        text = "\n".join(parts)
    except Exception as exc:  # corrupt / not a PDF
        return "", "unreadable PDF (%s)" % type(exc).__name__
    if len(text.strip()) < 10:
        return text, "no text layer (scanned image?)"
    return text, ""


# ------------------------------------------------------------------ dates
def _month(name):
    return MONTHS[name[:3].lower()]


def _iso(y, m, d):
    try:
        return dt.date(int(y), int(m), int(d)).isoformat()
    except ValueError:
        return ""


def parse_date_token(token, date_order="mdy"):
    token = token.strip()
    m = re.match(r"^(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})$", token)
    if m:
        return _iso(m.group(1), m.group(2), m.group(3))
    m = re.match(r"^" + MONTH_RE + r"\.?\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(\d{4})$", token, re.I)
    if m:
        return _iso(m.group(3), _month(m.group(1)), m.group(2))
    m = re.match(r"^(\d{1,2})(?:st|nd|rd|th)?\s+" + MONTH_RE + r"\.?,?\s+(\d{4})$", token, re.I)
    if m:
        return _iso(m.group(3), _month(m.group(2)), m.group(1))
    m = re.match(r"^(\d{1,2})([/.\-])(\d{1,2})\2(\d{4})$", token)
    if m:
        a, sep, b, y = int(m.group(1)), m.group(2), int(m.group(3)), m.group(4)
        order = "dmy" if sep == "." else date_order
        if a > 12:
            order = "dmy"
        elif b > 12:
            order = "mdy"
        return _iso(y, b, a) if order == "dmy" else _iso(y, a, b)
    return ""


DATE_TOKEN = (r"(?:\d{4}[-/.]\d{1,2}[-/.]\d{1,2}|" + MONTH_RE + r"\.?\s+\d{1,2}(?:st|nd|rd|th)?,?\s+\d{4}|"
              r"\d{1,2}(?:st|nd|rd|th)?\s+" + MONTH_RE + r"\.?,?\s+\d{4}|\d{1,2}[/.\-]\d{1,2}[/.\-]\d{4})")


def find_date(text, date_order="mdy"):
    lines = text.splitlines()
    # labelled dates first, ignoring due/delivery dates
    for line in lines:
        if re.search(SKIP_DATE_LABELS, line, re.I):
            line = re.sub(SKIP_DATE_LABELS + r"\s*:?\s*" + DATE_TOKEN, " ", line, flags=re.I)
        m = re.search(r"\b" + DATE_LABELS + r"\s*:?\s*(" + DATE_TOKEN + r")", line, re.I)
        if m:
            d = parse_date_token(m.group(1), date_order)
            if d:
                return d
    for m in re.finditer(DATE_TOKEN, text, re.I):
        d = parse_date_token(m.group(0), date_order)
        if d:
            return d
    return ""


# ------------------------------------------------------------------ other fields
def find_invoice_no(text):
    patterns = [
        r"\b(?:invoice|receipt|bill)\s*(?:no\.?|number|num\.?|#|id)\s*:?\s*#?\s*([A-Za-z0-9][A-Za-z0-9\-/_.]*\d[A-Za-z0-9\-/_.]*)",
        r"\binvoice\s*#\s*:?\s*([A-Za-z0-9][A-Za-z0-9\-/_.]*)",
        r"\b(INV[\-/]?\d[A-Za-z0-9\-/]*)\b",
    ]
    for p in patterns:
        m = re.search(p, text, re.I)
        if m:
            return m.group(1).strip(" .:-")
    return ""


VENDOR_LABEL = re.compile(r"^\s*(?:vendor|from|sold\s+by|supplier|billed\s+by|merchant)\s*:\s*(.+)$", re.I)
SKIP_VENDOR_LINE = re.compile(r"^(invoice|receipt|tax invoice|bill|statement|page\b|date\b)", re.I)


def find_vendor(text):
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    for ln in lines:
        m = VENDOR_LABEL.match(ln)
        if m:
            return m.group(1).strip()
    for ln in lines[:6]:
        if SKIP_VENDOR_LINE.match(ln):
            continue
        if re.search(r"\d{3,}", ln) or "@" in ln:
            continue
        if len(ln) < 3:
            continue
        # drop trailing document title on the same line, e.g. "ACME Ltd   INVOICE"
        ln = re.split(r"\s{2,}(?=INVOICE|RECEIPT)", ln)[0]
        return ln
    return ""


def find_currency(text):
    m = re.search(r"\bcurrency\s*:?\s*([A-Z]{3})\b", text, re.I)
    if m and m.group(1).upper() in ISO_CODES:
        return m.group(1).upper()
    for code in ISO_CODES:
        if re.search(r"\b" + code + r"\b", text):
            return code
    for sym, code in SYMBOL_CURRENCY.items():
        if sym == "RM":
            if re.search(r"\bRM\s*\d", text):
                return code
        elif sym in text:
            return code
    return ""


def parse_number(raw):
    s = raw.strip().replace(" ", "")
    if "," in s and "." in s:
        if s.rfind(",") > s.rfind("."):  # European 1.234,56
            s = s.replace(".", "").replace(",", ".")
        else:
            s = s.replace(",", "")
    elif "," in s:
        parts = s.split(",")
        if len(parts[-1]) == 2 and len(parts) == 2 and len(parts[0]) <= 3:
            s = s.replace(",", ".")  # 12,50
        else:
            s = s.replace(",", "")
    try:
        return Decimal(s)
    except InvalidOperation:
        return None


def find_total(text):
    lines = text.splitlines()
    for label in TOTAL_LABELS:
        for line in reversed(lines):
            if re.search(r"sub\s*-?\s*total", line, re.I) and label == r"total":
                continue
            m = re.search(r"(?<![a-z])" + label + r"\b[^\d\n]*?(" + NUMBER + r")(?![\d])", line, re.I)
            if m:
                val = parse_number(m.group(1))
                if val is not None:
                    return val
    return None


# ------------------------------------------------------------------ pipeline
def process_pdf(path, date_order="mdy"):
    text, err = extract_text(path)
    rec = {"file": os.path.basename(path), "date": "", "vendor": "", "invoice_no": "",
           "currency": "", "total": "", "status": "OK", "notes": ""}
    if err:
        rec["status"] = "CHECK"
        rec["notes"] = err
        return rec
    rec["date"] = find_date(text, date_order)
    rec["vendor"] = find_vendor(text)
    rec["invoice_no"] = find_invoice_no(text)
    rec["currency"] = find_currency(text)
    total = find_total(text)
    rec["total"] = "" if total is None else format(total.quantize(Decimal("0.01")), "f")
    missing = [name for name, key in (("date", "date"), ("vendor", "vendor"), ("total", "total")) if not rec[key]]
    if missing:
        rec["status"] = "CHECK"
        rec["notes"] = "missing: " + ", ".join(missing)
    return rec


def collect_pdfs(input_path):
    if os.path.isfile(input_path):
        return [input_path]
    if os.path.isdir(input_path):
        files = [os.path.join(input_path, f) for f in os.listdir(input_path) if f.lower().endswith(".pdf")]
        return sorted(files, key=lambda p: os.path.basename(p).lower())
    raise LiteError("Input not found: %s" % input_path)


def write_csv(path, records):
    with open(path, "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS)
        w.writeheader()
        for r in records:
            w.writerow({k: r.get(k, "") for k in FIELDS})


def render(records, input_path, total_found):
    cols = [("File", "file", 30), ("Date", "date", 10), ("Vendor", "vendor", 28),
            ("Invoice #", "invoice_no", 14), ("Cur", "currency", 3), ("Total", "total", 11), ("Status", "status", 6)]
    line = "=" * 112
    out = [line, "  PDF INVOICE BATCH LITE v%s  -  Invoice fields -> CSV (offline)" % __version__, line,
           "  Input: %s   |   PDFs found: %d   |   Processed: %d" % (input_path, total_found, len(records)), ""]
    out.append("  " + "  ".join(("%-*s" % (w, h)) for h, _, w in cols))
    out.append("  " + "-" * 110)
    for r in records:
        cells = []
        for h, k, w in cols:
            v = str(r.get(k, ""))
            if len(v) > w:
                v = v[: w - 1] + "~"
            cells.append(("%*s" % (w, v)) if k == "total" else ("%-*s" % (w, v)))
        out.append("  " + "  ".join(cells))
        if r["status"] == "CHECK" and r.get("notes"):
            out.append("  " + " " * 32 + "-> " + r["notes"])
    ok = sum(1 for r in records if r["status"] == "OK")
    out.append("")
    out.append("  OK: %d   CHECK: %d" % (ok, len(records) - ok))
    totals = {}
    for r in records:
        if r["total"]:
            cur = r["currency"] or "?"
            totals[cur] = totals.get(cur, Decimal("0")) + Decimal(r["total"])
    if totals:
        out.append("  Sum of extracted totals: " + ", ".join(
            "%s %s" % (c, format(v, ",.2f")) for c, v in sorted(totals.items())))
    return "\n".join(out)


def build_parser():
    p = argparse.ArgumentParser(prog="pdf_invoice_lite.py",
                                description="Extract Date, Vendor, Invoice #, Currency and Total from invoice PDFs locally.")
    p.add_argument("--input", "-i", required=True, help="a PDF file or a folder containing PDF files")
    p.add_argument("--out", "-o", help="write results to this CSV file")
    p.add_argument("--json", action="store_true", help="print JSON instead of the table")
    p.add_argument("--limit", type=int, default=0, help="process at most N PDFs (0 = all)")
    p.add_argument("--date-order", choices=["mdy", "dmy"], default="mdy",
                   help="how to read ambiguous numeric dates like 03/04/2026 (default mdy)")
    p.add_argument("--version", action="version", version="%(prog)s " + __version__)
    return p


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        pdfs = collect_pdfs(args.input)
        if args.limit and args.limit > 0:
            selected = pdfs[: args.limit]
        else:
            selected = pdfs
        records = [process_pdf(p, args.date_order) for p in selected]
        if args.out:
            write_csv(args.out, records)
    except LiteError as exc:
        print("Error: %s" % exc, file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps({"input": args.input, "pdfs_found": len(pdfs), "processed": len(records),
                          "results": records}, indent=2, ensure_ascii=False))
    else:
        if not records:
            print("No PDF files found in %s" % args.input)
        else:
            print(render(records, args.input, len(pdfs)))
        if args.out:
            print("\nCSV written: %s (%d rows)" % (args.out, len(records)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
