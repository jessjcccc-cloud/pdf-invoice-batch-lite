"""Tests for PDF Invoice Batch Lite. Run: python3 -m unittest discover -s tests -v"""
import csv
import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

import pdf_invoice_lite as pl  # noqa: E402
from pypdf import PdfWriter  # noqa: E402

SAMPLES = os.path.join(ROOT, "samples")
SCRIPT = os.path.join(ROOT, "pdf_invoice_lite.py")

EXPECTED = {
    "acme_cloud_invoice_nov.pdf": dict(date="2026-11-15", vendor="ACME Cloud Services LLC",
                                       invoice_no="INV-2026-1042", currency="USD", total="1244.99"),
    "brightpath_design_invoice.pdf": dict(date="2026-11-03", vendor="BrightPath Design Studio Ltd",
                                          invoice_no="BP-2026-078", currency="GBP", total="3150.00"),
    "pacific_supplies_receipt.pdf": dict(date="2026-11-21", vendor="PACIFIC SUPPLIES SDN BHD",
                                         invoice_no="PS-88213", currency="MYR", total="553.30"),
}


class TempMixin:
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = self._tmp.name

    def tearDown(self):
        self._tmp.cleanup()

    def blank_pdf(self, name="scan.pdf"):
        path = os.path.join(self.tmp, name)
        w = PdfWriter()
        w.add_blank_page(width=300, height=300)
        with open(path, "wb") as fh:
            w.write(fh)
        return path

    def run_cli(self, *args):
        return subprocess.run([sys.executable, SCRIPT, *args], capture_output=True, text=True, cwd=ROOT)


class TestSamples(unittest.TestCase):
    def test_three_samples_exist(self):
        pdfs = [f for f in os.listdir(SAMPLES) if f.endswith(".pdf")]
        self.assertEqual(sorted(pdfs), sorted(EXPECTED))

    def test_field_accuracy_each_sample(self):
        for name, exp in EXPECTED.items():
            with self.subTest(name=name):
                rec = pl.process_pdf(os.path.join(SAMPLES, name))
                for k, v in exp.items():
                    self.assertEqual(rec[k], v, "%s: %s" % (name, k))
                self.assertEqual(rec["status"], "OK")

    def test_single_file_collection(self):
        files = pl.collect_pdfs(os.path.join(SAMPLES, "acme_cloud_invoice_nov.pdf"))
        self.assertEqual(len(files), 1)

    def test_folder_collection_sorted(self):
        files = [os.path.basename(f) for f in pl.collect_pdfs(SAMPLES)]
        self.assertEqual(files, sorted(EXPECTED))


class TestParsing(unittest.TestCase):
    def test_date_formats(self):
        cases = {"2026-11-15": "2026-11-15", "November 15, 2026": "2026-11-15", "Nov 15 2026": "2026-11-15",
                 "21 Nov 2026": "2026-11-21", "3 November 2026": "2026-11-03", "1st Dec 2026": "2026-12-01",
                 "11/15/2026": "2026-11-15", "25/12/2026": "2026-12-25", "07.11.2026": "2026-11-07"}
        for raw, exp in cases.items():
            self.assertEqual(pl.parse_date_token(raw), exp, raw)
        self.assertEqual(pl.parse_date_token("03/04/2026", "dmy"), "2026-04-03")
        self.assertEqual(pl.parse_date_token("03/04/2026", "mdy"), "2026-03-04")
        self.assertEqual(pl.parse_date_token("31/31/2026"), "")

    def test_due_date_ignored(self):
        text = "Due Date: December 15, 2026\nInvoice Date: November 15, 2026\n"
        self.assertEqual(pl.find_date(text), "2026-11-15")

    def test_numbers(self):
        self.assertEqual(str(pl.parse_number("1,244.99")), "1244.99")
        self.assertEqual(str(pl.parse_number("1.244,99")), "1244.99")
        self.assertEqual(str(pl.parse_number("12,50")), "12.50")
        self.assertEqual(str(pl.parse_number("553.30")), "553.30")

    def test_total_prefers_grand_total_over_subtotal(self):
        text = "Subtotal 100.00\nTax 8.00\nGrand Total 108.00\n"
        self.assertEqual(str(pl.find_total(text)), "108.00")
        self.assertIsNone(pl.find_total("Subtotal 100.00\n"))

    def test_currency(self):
        self.assertEqual(pl.find_currency("Currency: GBP\nTotal $5"), "GBP")
        self.assertEqual(pl.find_currency("Total RM 12.00"), "MYR")
        self.assertEqual(pl.find_currency("Total \u20ac 12.00"), "EUR")
        self.assertEqual(pl.find_currency("Total 12.00"), "")

    def test_vendor_label(self):
        self.assertEqual(pl.find_vendor("INVOICE\nVendor: Globex Corporation\n"), "Globex Corporation")


class TestProblemFiles(TempMixin, unittest.TestCase):
    def test_blank_pdf_flagged_check(self):
        rec = pl.process_pdf(self.blank_pdf())
        self.assertEqual(rec["status"], "CHECK")
        self.assertIn("no text layer", rec["notes"])

    def test_corrupt_pdf_flagged_check(self):
        path = os.path.join(self.tmp, "broken.pdf")
        with open(path, "wb") as fh:
            fh.write(b"this is not a pdf")
        rec = pl.process_pdf(path)
        self.assertEqual(rec["status"], "CHECK")
        self.assertIn("unreadable", rec["notes"])

    def test_empty_file_flagged_check(self):
        path = os.path.join(self.tmp, "empty.pdf")
        open(path, "wb").close()
        self.assertEqual(pl.process_pdf(path)["status"], "CHECK")

    def test_missing_input_raises(self):
        with self.assertRaises(pl.LiteError):
            pl.collect_pdfs(os.path.join(self.tmp, "nope"))


class TestCli(TempMixin, unittest.TestCase):
    def test_folder_table(self):
        p = self.run_cli("--input", "samples")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("PDFs found: 3", p.stdout)
        self.assertIn("OK: 3   CHECK: 0", p.stdout)
        self.assertIn("INV-2026-1042", p.stdout)

    def test_single_file_json(self):
        p = self.run_cli("--input", "samples/pacific_supplies_receipt.pdf", "--json")
        self.assertEqual(p.returncode, 0, p.stderr)
        data = json.loads(p.stdout)
        self.assertEqual(data["processed"], 1)
        self.assertEqual(data["results"][0]["total"], "553.30")

    def test_csv_output(self):
        out = os.path.join(self.tmp, "invoices.csv")
        p = self.run_cli("--input", "samples", "--out", out)
        self.assertEqual(p.returncode, 0, p.stderr)
        with open(out, encoding="utf-8-sig", newline="") as fh:
            rows = list(csv.DictReader(fh))
        self.assertEqual(len(rows), 3)
        self.assertEqual(list(rows[0].keys()), pl.FIELDS)
        for r in rows:
            for k, v in EXPECTED[r["file"]].items():
                self.assertEqual(r[k], v)

    def test_limit(self):
        p = self.run_cli("--input", "samples", "--limit", "2", "--json")
        data = json.loads(p.stdout)
        self.assertEqual(data["pdfs_found"], 3)
        self.assertEqual(data["processed"], 2)

    def test_folder_with_problem_pdf_does_not_crash(self):
        self.blank_pdf("scan_001.pdf")
        p = self.run_cli("--input", self.tmp)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("CHECK", p.stdout)
        self.assertIn("no text layer", p.stdout)

    def test_empty_folder(self):
        p = self.run_cli("--input", self.tmp)
        self.assertEqual(p.returncode, 0)
        self.assertIn("No PDF files found", p.stdout)

    def test_missing_input_exit_code(self):
        p = self.run_cli("--input", os.path.join(self.tmp, "missing"))
        self.assertEqual(p.returncode, 2)
        self.assertIn("Input not found", p.stderr)

    def test_help(self):
        self.assertEqual(self.run_cli("--help").returncode, 0)


if __name__ == "__main__":
    unittest.main()
