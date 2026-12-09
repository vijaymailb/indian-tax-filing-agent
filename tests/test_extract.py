import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from itrhelper import extract
from itrhelper.aggregate import aggregate

FAKE_PAN = "ABCDE1234F"
FAKE_AADHAAR = "1234 5678 9012"


class FakeClient:
    def __init__(self, payload):
        self.payload = payload
        self.calls = []
        self.messages = SimpleNamespace(create=self._create)

    def _create(self, **kw):
        self.calls.append(kw)
        return SimpleNamespace(content=[SimpleNamespace(type="tool_use", input=self.payload)])


def write(d, name, rec):
    (Path(d) / name).write_text(json.dumps(rec))


class ExtractTests(unittest.TestCase):
    def test_redact(self):
        r = extract.redact({"a": f"PAN {FAKE_PAN}, Aadhaar {FAKE_AADHAAR}, acct 001234567890123", "n": 5})
        s = json.dumps(r)
        for secret in (FAKE_PAN, FAKE_AADHAAR, "001234567890123"):
            self.assertNotIn(secret, s)
        self.assertEqual(r["n"], 5)

    def test_validate(self):
        w = extract.validate({"doc_type": "form16", "confidence": 0.5, "fields": {"gross_salary": 100, "tds": 500}})
        self.assertTrue(any("Low confidence" in x for x in w))
        self.assertTrue(any("TDS larger" in x for x in w))
        w = extract.validate({"doc_type": "interest_certificate", "confidence": 0.9,
                              "fields": {"account_type": "nre", "interest": 1000, "tds": 0}})
        self.assertTrue(any("NRE/FCNR" in x for x in w))

    def test_extract_file_redacts(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "form16.pdf"
            f.write_bytes(b"%PDF fake")
            client = FakeClient({"doc_type": "form16", "confidence": 0.95, "financial_year": "2025-26",
                                 "fields": {"employer": f"Acme {FAKE_PAN}", "gross_salary": 1500000, "tds": 100000}})
            rec = extract.extract_file(f, client=client)
            self.assertEqual(client.calls[0]["tool_choice"]["name"], "record_document")
            self.assertNotIn(FAKE_PAN, json.dumps(rec))

    def test_inbox_resume_unsupported_and_failures(self):
        with tempfile.TemporaryDirectory() as d:
            inbox, out = Path(d) / "inbox", Path(d) / "out"
            inbox.mkdir()
            (inbox / "a.pdf").write_bytes(b"%PDF")
            (inbox / "scan.heic").write_bytes(b"x")
            client = FakeClient({"doc_type": "other", "confidence": 0.9, "fields": {}})
            r1 = extract.extract_inbox(inbox, out, client=client)
            self.assertEqual((len(r1["extracted"]), r1["unsupported"]), (1, ["scan.heic"]))
            r2 = extract.extract_inbox(inbox, out, client=client)
            self.assertEqual(r2["already_done"], ["a.pdf"])
            self.assertEqual(len(client.calls), 1)

            def boom(**kw):
                raise RuntimeError("API down")
            r3 = extract.extract_inbox(inbox, out, client=SimpleNamespace(messages=SimpleNamespace(create=boom)), force=True)
            self.assertEqual(len(r3["failed"]), 1)
            self.assertIn("API down", extract.format_report(r3))

    def test_missing_inbox(self):
        with self.assertRaises(ValueError):
            extract.extract_inbox("/nonexistent", "/tmp/out", client=FakeClient({}))


class AggregateTests(unittest.TestCase):
    def test_rollup_and_reconciliation(self):
        with tempfile.TemporaryDirectory() as d:
            write(d, "f16.json", {"doc_type": "form16", "financial_year": "2025-26", "fields": {
                "gross_salary": 1500000, "exempt_allowances": 200000, "tds": 100000, "regime_opted": "new",
                "deductions_chapter_via": {"80C": 150000, "80D": 25000}}})
            write(d, "nro.json", {"doc_type": "interest_certificate", "fields": {"account_type": "nro", "interest": 300000, "tds": 93600}})
            write(d, "nre.json", {"doc_type": "interest_certificate", "fields": {"account_type": "nre", "interest": 120000, "tds": 0}})
            write(d, "cg.json", {"doc_type": "capital_gains_statement", "fields": {"stcg_111a": 10000, "ltcg_112a": 90000}})
            write(d, "26as.json", {"doc_type": "form26as", "fields": {"tds_total": 190000}})
            write(d, "old.json", {"doc_type": "form16", "financial_year": "2024-25", "fields": {"gross_salary": 999, "tds": 1}})
            s = aggregate(d, fy="2025-26")
            self.assertEqual(s["salary"]["gross"], 1500000)
            self.assertEqual(s["salary"]["employers"], 1)  # 2024-25 Form 16 filtered out
            self.assertEqual(s["interest"]["nro"], 300000)
            self.assertEqual(s["interest"]["nre_fcnr_exempt"], 120000)
            self.assertEqual(s["deductions"]["80c"], 150000)
            self.assertEqual(s["capital_gains"]["ltcg_112a"], 90000)
            self.assertTrue(any("26AS" in w for n in s["needs_review"] for w in n["warnings"]))  # 190,000 vs 193,600


if __name__ == "__main__":
    unittest.main()
