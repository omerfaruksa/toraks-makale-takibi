"""Tests for daily catch-up and archive preservation."""
from __future__ import annotations

import sys
import subprocess
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import automate
import config
import report
import scan_state


class DailyAutomationTests(unittest.TestCase):
    def test_missing_dates_preserve_latest_issue_and_include_today(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            issues = root / "issues"
            issues.mkdir()
            (issues / "2026-12-01.json").write_text("{}", encoding="utf-8")
            index = root / "index.json"
            index.write_text('[{"date":"2026-12-01"}]', encoding="utf-8")
            with patch.object(config, "INDEX", index), patch.object(config, "ISSUES", issues), \
                    patch.object(scan_state, "load", return_value=None):
                dates = automate.missing_dates(date(2026, 12, 5))
            self.assertEqual([d.isoformat() for d in dates],
                             ["2026-12-02", "2026-12-03", "2026-12-04", "2026-12-05"])

    def test_mismatched_state_prevents_data_loss(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            issues = root / "issues"
            issues.mkdir()
            (issues / "2026-12-03.json").write_text("{}", encoding="utf-8")
            index = root / "index.json"
            index.write_text('[{"date":"2026-12-03"}]', encoding="utf-8")
            with patch.object(config, "INDEX", index), patch.object(config, "ISSUES", issues), \
                    patch.object(scan_state, "load", return_value={"scannedOn": "2026-12-02"}):
                with self.assertRaisesRegex(ValueError, "uyuşmuyor"):
                    automate.missing_dates(date(2026, 12, 5))

    def test_existing_unindexed_issue_is_not_overwritten(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            issues = root / "issues"
            issues.mkdir()
            for name in ("2026-12-01.json", "2026-12-02.json"):
                (issues / name).write_text("{}", encoding="utf-8")
            index = root / "index.json"
            index.write_text('[{"date":"2026-12-01"}]', encoding="utf-8")
            with patch.object(config, "INDEX", index), patch.object(config, "ISSUES", issues), \
                    patch.object(scan_state, "load", return_value=None):
                with self.assertRaisesRegex(ValueError, "üzerine yazılmadı"):
                    automate.missing_dates(date(2026, 12, 5))

    def test_raw_state_does_not_store_abstracts(self):
        with tempfile.TemporaryDirectory() as directory:
            with patch.object(config, "CONTENT", Path(directory)):
                scan_state.save(date(2026, 12, 2),
                                {"records": [{"pmid": "1", "abstract": "private text"}]},
                                {"records": [{"id": "x", "abstract": "private text"}], "report": []},
                                omit_abstracts=True)
                state = scan_state.load()
                self.assertNotIn("abstract", state["pubmed"]["records"][0])
                self.assertNotIn("abstract", state["external"]["records"][0])

    def test_failed_scan_does_not_continue_to_the_next_day(self):
        days = [date(2026, 12, 2), date(2026, 12, 3)]
        error = subprocess.CalledProcessError(1, "run.py")
        with patch.object(automate, "missing_dates", return_value=days), \
                patch.object(automate.subprocess, "run", side_effect=error) as run:
            with self.assertRaises(subprocess.CalledProcessError):
                automate.main()
        self.assertEqual(run.call_count, 1)
        self.assertIn("--raw", run.call_args.args[0])

    def test_raw_report_does_not_claim_records_are_classified(self):
        rendered = report.render({
            "date": "2026-12-02", "periodLabel": "2 Aralık 2026",
            "windowStart": "2026-11-25", "windowEnd": "2026-12-02",
            "aiStatus": "unavailable", "unclassified": [{"title": "test"}],
            "stats": {"scanned": 1, "external": 0, "trials": 0},
            "trials": [], "sources": {},
        })
        self.assertIn("Sınıflandırılmamış kayıt: **1**", rendered)
        self.assertNotIn("Bu sayıda konu dışı kayıt yok", rendered)

    def test_partial_report_keeps_unclassified_warning_and_evaluated_studies(self):
        rendered = report.render({
            "date": "2026-12-02", "periodLabel": "2 Aralık 2026",
            "windowStart": "2026-11-25", "windowEnd": "2026-12-02",
            "aiStatus": "partial", "unclassified": [{"title": "test"}],
            "direct": [{"id": "1", "titleTr": "Türkçe başlık", "titleOrig": "Title",
                        "journal": "Journal", "entryDate": "2026-12-01", "pmid": "1",
                        "doi": "", "url": "https://example.test", "access": "abstract",
                        "design": "cohort"}],
            "stats": {"scanned": 2, "external": 0, "trials": 0, "direct": 1},
            "trials": [], "sources": {},
        })
        self.assertIn("Sınıflandırılmamış kayıt: **1**", rendered)
        self.assertIn("Türkçe başlık", rendered)
        self.assertNotIn("Bu sayıda konu dışı kayıt yok", rendered)


if __name__ == "__main__":
    unittest.main()
