# PDF Invoice Batch Lite

## Extract Invoice Dates, Vendors & Totals from PDFs to CSV Locally — Zero Cloud Uploads, Zero API Keys

Typing invoice details into a spreadsheet by hand is tedious, and uploading client invoices to an
online converter is a privacy risk. **PDF Invoice Batch Lite** is a small, free command-line tool
that reads a PDF invoice (or a folder of them) **on your own computer** and pulls out the
**Date, Vendor, Invoice #, Currency and Total Amount** into a clean table or CSV file.

- 🔒 **100% local & private** — no network calls, no API keys, no accounts; your PDFs never leave your computer
- 📦 **One lightweight dependency** — [`pypdf`](https://pypi.org/project/pypdf/), pure Python, no compiled libraries
- 🧾 **Key fields** — Date (normalized to `YYYY-MM-DD`), Vendor, Invoice #, Currency, Total Amount
- ⚠️ **Safe on bad files** — scanned image-only, encrypted or corrupt PDFs are flagged `CHECK` instead of crashing
- 📤 **CSV & JSON output** — `--out invoices.csv` (UTF-8 with BOM, opens cleanly in Excel) or `--json`
- 🧪 **3 sample invoices included** — try it immediately

> This is the free, open-source lite edition from **Jess Dev Tools**. The full toolkit with automatic
> invoice renaming, an Excel summary, table extraction and PDF merge/split/compress/watermark is linked at the bottom.

## Quick Start

```bash
git clone https://github.com/jessjcccc-cloud/pdf-invoice-batch-lite.git
cd pdf-invoice-batch-lite
pip install -r requirements.txt
python3 pdf_invoice_lite.py --input samples --out invoices.csv
```

On Windows use `python` instead of `python3` if needed. Tip: use a virtual environment
(`python3 -m venv .venv`) if your system Python does not allow global `pip install`.

### Usage

```bash
# One PDF
python3 pdf_invoice_lite.py --input samples/acme_cloud_invoice_nov.pdf

# A folder of PDFs -> CSV
python3 pdf_invoice_lite.py --input ./my_invoices --out invoices.csv

# Only the first 5 PDFs, JSON output
python3 pdf_invoice_lite.py --input ./my_invoices --limit 5 --json > invoices.json

# Ambiguous numeric dates like 03/04/2026 read as day/month
python3 pdf_invoice_lite.py --input ./eu_invoices --date-order dmy
```

| Option | Description |
| --- | --- |
| `--input`, `-i` | A PDF file or a folder of PDF files (required) |
| `--out`, `-o` | Write results to this CSV file |
| `--json` | Print JSON instead of the table |
| `--limit N` | Process at most N PDFs (default: all) |
| `--date-order` | `mdy` (default) or `dmy` for ambiguous numeric dates |

### Supported formats

- **Dates:** `2026-11-15`, `November 15, 2026`, `21 Nov 2026`, `11/15/2026`, `07.11.2026`. Labelled dates
  (*Invoice Date*, *Receipt Date*, *Date*) are preferred; *Due Date* / *Delivery Date* are ignored.
- **Invoice #:** *Invoice No*, *Invoice Number*, *Receipt #*, `INV-…`.
- **Vendor:** a *Vendor:* / *From:* / *Sold by:* label, otherwise the company name at the top of the page.
- **Currency:** ISO codes (`USD`, `EUR`, `GBP`, …), a `Currency:` field, or symbols `$`, `€`, `£`, `RM`.
- **Total:** prefers *Grand Total*, *Amount Due*, *Total Due*, *Balance Due*, *Invoice Total*, then *Total*;
  *Subtotal* is ignored. US (`1,244.99`) and European (`1.244,99`) number formats are supported.

## Example Output

Real output of `python3 pdf_invoice_lite.py --input samples --out invoices.csv`:

```text
================================================================================================================
  PDF INVOICE BATCH LITE v1.0.0  -  Invoice fields -> CSV (offline)
================================================================================================================
  Input: samples   |   PDFs found: 3   |   Processed: 3

  File                            Date        Vendor                        Invoice #       Cur  Total        Status
  --------------------------------------------------------------------------------------------------------------
  acme_cloud_invoice_nov.pdf      2026-11-15  ACME Cloud Services LLC       INV-2026-1042   USD      1244.99  OK    
  brightpath_design_invoice.pdf   2026-11-03  BrightPath Design Studio Ltd  BP-2026-078     GBP      3150.00  OK    
  pacific_supplies_receipt.pdf    2026-11-21  PACIFIC SUPPLIES SDN BHD      PS-88213        MYR       553.30  OK    

  OK: 3   CHECK: 0
  Sum of extracted totals: GBP 3,150.00, MYR 553.30, USD 1,244.99

CSV written: invoices.csv (3 rows)
```

`invoices.csv`:

```csv
file,date,vendor,invoice_no,currency,total,status,notes
acme_cloud_invoice_nov.pdf,2026-11-15,ACME Cloud Services LLC,INV-2026-1042,USD,1244.99,OK,
brightpath_design_invoice.pdf,2026-11-03,BrightPath Design Studio Ltd,BP-2026-078,GBP,3150.00,OK,
pacific_supplies_receipt.pdf,2026-11-21,PACIFIC SUPPLIES SDN BHD,PS-88213,MYR,553.30,OK,
```

> **Text-based PDFs only.** PDFs exported from accounting software, email or a browser contain a text
> layer and work well. Scanned image-only PDFs have no text layer and need OCR, which is not included;
> they are flagged `CHECK` with the note `no text layer (scanned image?)`. Rows missing a date, vendor
> or total are also flagged `CHECK`. Always review extracted data before using it for accounting.

## Free Lite vs. Full Version ($24)

| Feature | PDF Invoice Batch Lite (free) | PDF & Invoice Batch Automation Toolkit v1.0 ($24) |
| --- | --- | --- |
| Invoice field extraction | Date, Vendor, Invoice #, Currency, Total → terminal table / **CSV** / JSON | Same fields → **standardized renamed copies `YYYY-MM-DD_Vendor_Amount.pdf`** + master **`invoice_summary.xlsx`** with totals per currency and per vendor (originals untouched, `--dry-run` preview) |
| Tables & text from PDFs | — | **Batch extraction** of all tables and full text to styled **Excel (.xlsx)**, **CSV** and **Markdown (.md)**, plus an extraction index |
| PDF merge | — | Merge a folder (by name, by date, or custom order) |
| PDF split | — | Single pages, chunks of N pages, or ranges like `1-3,5,8-` |
| PDF compress | — | Compress streams and remove unused objects, with before/after size report |
| Watermark | — | Diagonal text watermark (text, opacity, angle, size, color) |
| Problem files | Flagged `CHECK` | Flagged `CHECK` in the summary, with the missing field noted |
| Ease of use | Command line | Command line **+ interactive numbered menu + one-click launchers** for Windows (`run_windows.bat`) and macOS/Linux (`run_mac_linux.sh`) |
| Samples | 3 sample invoices | 5 demo invoices/receipts (USD, GBP, EUR, MYR) + 2 multi-page reports + sample outputs |
| Price | Free (MIT) | $24 one-time |

## Tests

```bash
python3 -m unittest discover -s tests -v
```

The suite checks single-file and folder extraction, field accuracy on all 3 sample PDFs, date and
number formats, CSV output, `--json`, `--limit`, and graceful `CHECK` handling of blank, empty and
corrupt PDFs.

## Upgrade to the Full Toolkit

If you process invoices every month and want them **renamed automatically**, an **Excel summary with
per-currency totals**, **tables exported to Excel/CSV/Markdown**, or batch **merge, split, compress and
watermark**, the full toolkit does all of that locally:

**➡️ [PDF & Invoice Batch Automation Toolkit v1.0 — $24 on Shoppex](https://jess-dev-tools.myshoppex.io/product/pdf-invoice-batch-automation-toolkit-v1-0)**

- Instant download after checkout
- One-time $24 payment, no subscription
- Crypto checkout supported: **BTC / LTC / SOL / USDT — no KYC**

## Compare: Free Lite vs. Starter vs. Pro vs. Mega Bundle

| Tier | What You Get | Price (One-Time) | Link |
| --- | --- | --- | --- |
| **Free Lite (This Repo)** | Basic offline PDF text/field inspection CLI (MIT) | $0 | GitHub |
| **PDF Invoice Renamer Mini** | Auto-rename PDFs to `YYYY-MM-DD_Vendor_Amount.pdf` + CSV export | $7 | [Get on Shoppex](https://jess-dev-tools.myshoppex.io/product/pdf-invoice-renamer-csv-mini-extractor-v1-0-offline-python) |
| **PDF & Invoice Batch Automation Pro** | Batch rename, multi-currency Excel summary, table export, merge/split/watermark | $24 | [Get on Shoppex](https://jess-dev-tools.myshoppex.io/product/pdf-invoice-batch-automation-toolkit-v1-0) |
| **All-Access Complete Mega Bundle v2.0** | All offline Python suites + n8n 5-workflow pack + AI Coding + Shorts + 1099-DA/DAC8 (Value $397, Save 68%) | $129 | [Get on Shoppex](https://jess-dev-tools.myshoppex.io/product/all-access-complete-mega-bundle-v2-0-every-offline-tool-n8n-workflow-129-value-397-save-68) |

## License

[MIT](LICENSE) © 2026 Jess Dev Tools
