"""Tests for fail-closed Copilot title processing."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import config
import copilot_titles as copilot
import report


class CopilotTitleTests(unittest.TestCase):
    def setUp(self):
        self.items = [
            {"id": "p:1", "title": "Title", "journal": "Journal", "group": "A", "abstract": "Abstract"},
            {"id": "p:2", "title": "Other", "journal": "Journal", "group": "B", "abstract": ""},
        ]

    def test_validate_requires_exact_unique_ids_and_allowed_classes(self):
        valid = {"items": [
            {"id": "p:1", "titleTr": "Başlık", "interest": "dogrudan"},
            {"id": "p:2", "titleTr": "Diğer", "interest": "konu_disi"},
        ]}
        result = copilot.validate(json.dumps(valid), self.items)
        self.assertEqual(result["p:1"]["basis"], "abstract")
        self.assertEqual(result["p:2"]["basis"], "title")
        for bad in (
            {"items": valid["items"][:1]},
            {"items": [valid["items"][0], valid["items"][0]]},
            {"items": [valid["items"][0], {**valid["items"][1], "id": "p:3"}]},
            {"items": [valid["items"][0], {**valid["items"][1], "interest": "kardiyak"}]},
            {"items": [valid["items"][0], {**valid["items"][1], "interest": []}]},
        ):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                copilot.validate(json.dumps(bad), self.items)

    def test_partial_processing_preserves_missing_records_and_existing_cards(self):
        data = {
            "direct": [{"pmid": "existing"}], "indirect": [], "offTopic": [], "stats": {},
            "unclassified": [
                {"pmid": "1", "title": "Title", "journal": "Journal", "date": "", "url": "https://example.test/1"},
                {"pmid": "2", "title": "Other", "journal": "Journal", "date": "", "url": "https://example.test/2"},
            ],
        }
        copilot.apply_results([(Path("unused"), data)], {
            "p:1": {"titleTr": "Başlık", "interest": "dogrudan", "basis": "abstract"},
        })
        self.assertEqual(data["aiStatus"], "partial")
        self.assertEqual([x["pmid"] for x in data["unclassified"]], ["2"])
        self.assertEqual(data["stats"]["direct"], 2)
        self.assertEqual(data["direct"][0]["pmid"], "existing")
        self.assertIn("Özet temelinde", data["reviewedTitles"][0]["note"])

    def test_request_limits_tools_and_does_not_pass_other_secrets(self):
        response = json.dumps({"items": [
            {"id": "p:1", "titleTr": "Başlık", "interest": "dogrudan"},
        ]})
        fake = subprocess.CompletedProcess(args=[], returncode=0, stdout=response, stderr="")
        with patch.dict(os.environ, {"COPILOT_GITHUB_TOKEN": "test", "NCBI_API_KEY": "not-for-cli"}), \
                patch.object(copilot.subprocess, "run", return_value=fake) as run:
            result = copilot.request(self.items[:1])
        cmd = run.call_args.args[0]
        self.assertIn("--disable-builtin-mcps", cmd)
        self.assertIn("__toraks_no_tools__", cmd)
        self.assertNotIn("NCBI_API_KEY", run.call_args.kwargs["env"])
        self.assertEqual(result["p:1"]["interest"], "dogrudan")

    def test_failure_after_one_batch_saves_only_validated_progress(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            issues_dir = root / "issues"
            issues_dir.mkdir()
            raw = {
                "date": "2026-12-02", "periodLabel": "2 Aralık 2026",
                "windowStart": "2026-11-25", "windowEnd": "2026-12-02",
                "aiStatus": "unavailable", "direct": [], "indirect": [], "offTopic": [],
                "videoCase": [], "trials": [], "sources": {},
                "stats": {"scanned": 2, "external": 0, "trials": 0},
                "unclassified": [
                    {"pmid": str(i), "title": f"Title {i}", "journal": "Journal",
                     "date": "", "url": f"https://example.test/{i}"} for i in (1, 2)
                ],
            }
            issue_path = issues_dir / "2026-12-02.json"
            issue_path.write_text(json.dumps(raw), encoding="utf-8")
            index_path = root / "index.json"
            index_path.write_text('[{"date":"2026-12-02"}]', encoding="utf-8")
            memory_path = root / "state" / "copilot_titles.json"

            def prepare(batch):
                return [{"id": copilot.identity(row), "title": row["title"], "journal": row["journal"],
                         "group": "", "abstract": ""} for row in batch]

            def request(batch):
                if batch[0]["id"] == "p:2":
                    raise RuntimeError("unavailable")
                return {"p:1": {"titleTr": "Başlık", "interest": "dogrudan", "basis": "title"}}

            with patch.object(config, "INDEX", index_path), patch.object(config, "ISSUES", issues_dir), \
                    patch.object(config, "ensure_dirs"), patch.object(copilot, "MEMO", memory_path), \
                    patch.object(copilot, "BATCH_SIZE", 1), patch.object(copilot, "prepare", side_effect=prepare), \
                    patch.object(copilot, "request", side_effect=request), patch.object(report, "ROOT", root):
                copilot.main()
            result = json.loads(issue_path.read_text(encoding="utf-8"))
            self.assertEqual([x["pmid"] for x in result["unclassified"]], ["2"])
            self.assertEqual([x["pmid"] for x in result["reviewedTitles"]], ["1"])
            self.assertEqual(json.loads(index_path.read_text(encoding="utf-8"))[0]["unclassified"], 1)
            self.assertEqual(len(json.loads(memory_path.read_text(encoding="utf-8"))), 1)


if __name__ == "__main__":
    unittest.main()
