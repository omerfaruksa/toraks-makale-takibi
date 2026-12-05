"""Kural katmanı birim testleri: python3 -m unittest discover -s pipeline/tests"""
from __future__ import annotations

import shutil
import sys
import tempfile
import unittest
import json
import io
import traceback
import urllib.error
import urllib.parse
from datetime import date
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import config  # noqa: E402
import cards  # noqa: E402
import fetch  # noqa: E402
import issue  # noqa: E402
import journals  # noqa: E402
import memo_seed  # noqa: E402
import net  # noqa: E402
import report  # noqa: E402
import rolling
import rules  # noqa: E402
import run  # noqa: E402
import scan_state  # noqa: E402
import taxonomy  # noqa: E402
import trials_state  # noqa: E402


class TestHostLimit(unittest.TestCase):
    def test_requests_are_spaced_using_a_monotonic_clock(self):
        clock = [10.0]
        sleeps = []

        def sleep(seconds):
            sleeps.append(seconds)
            clock[0] += seconds

        limiter = net.HostLimit(0.5, 3)
        with patch.object(net.time, "monotonic", side_effect=lambda: clock[0]), \
                patch.object(net.time, "sleep", side_effect=sleep):
            limiter.wait()
            limiter.wait()
            limiter.wait()
        self.assertEqual(sleeps, [0.5, 0.5])

    def test_retries_observe_the_same_host_limit(self):
        limiter = net.HostLimit(0.5, 3)
        with patch.dict(net.HOST_LIMITS, {"eutils.ncbi.nlm.nih.gov": limiter}), \
                patch.object(limiter, "wait") as wait, \
                patch.object(net.time, "sleep"), \
                patch.object(net.urllib.request, "urlopen", side_effect=OSError("test")):
            with self.assertRaises(RuntimeError):
                net.get("https://eutils.ncbi.nlm.nih.gov/example", ttl=0, tries=3)
        self.assertEqual(wait.call_count, 3)

    def test_ncbi_key_is_sent_only_to_ncbi(self):
        requests = []

        def response(request, timeout):
            requests.append(request.full_url)
            return io.BytesIO(b"ok")

        with patch.dict("os.environ", {"NCBI_API_KEY": "test-key"}, clear=False), \
                patch.object(net.urllib.request, "urlopen", side_effect=response):
            net.get("https://eutils.ncbi.nlm.nih.gov/example", {"db": "pubmed"}, ttl=0)
            net.get("https://api.crossref.org/example", ttl=0)
            net.get("https://eutils.ncbi.nlm.nih.gov.evil.example/example", ttl=0)
            net.get("http://eutils.ncbi.nlm.nih.gov/example", ttl=0)
        self.assertEqual(urllib.parse.parse_qs(urllib.parse.urlsplit(requests[0]).query)["api_key"], ["test-key"])
        for request in requests[1:]:
            self.assertNotIn("test-key", request)

    def test_ncbi_request_without_key_remains_unchanged(self):
        requests = []

        def response(request, timeout):
            requests.append(request.full_url)
            return io.BytesIO(b"ok")

        with patch.dict("os.environ", {"NCBI_API_KEY": ""}, clear=False), \
                patch.object(net.urllib.request, "urlopen", side_effect=response):
            net.get("https://eutils.ncbi.nlm.nih.gov/example", {"db": "pubmed"}, ttl=0)
        self.assertEqual(requests, ["https://eutils.ncbi.nlm.nih.gov/example?db=pubmed"])

    def test_ncbi_key_is_not_exposed_in_failure_or_traceback(self):
        key = "test+secret"

        def fail(request, timeout):
            raise urllib.error.HTTPError(request.full_url, 403, "forbidden", None, io.BytesIO())

        with patch.dict("os.environ", {"NCBI_API_KEY": key}, clear=False), \
                patch.object(net.urllib.request, "urlopen", side_effect=fail):
            with self.assertRaises(RuntimeError) as error:
                net.get("https://eutils.ncbi.nlm.nih.gov/example", ttl=0, tries=1)
        output = "".join(traceback.format_exception(error.exception))
        self.assertIn("HTTP 403", output)
        self.assertNotIn(key, output)
        self.assertNotIn(urllib.parse.quote_plus(key), output)


class TestIncompleteSources(unittest.TestCase):
    def test_incomplete_pubmed_search_fails(self):
        response = json.dumps({"esearchresult": {"count": "2", "idlist": ["1"]}})
        empty = json.dumps({"esearchresult": {"count": "2", "idlist": []}})
        with patch.object(net, "get", side_effect=[response, empty]):
            with self.assertRaisesRegex(RuntimeError, "PubMed sorgusu eksik"):
                net.esearch("example")

    def test_explicit_preview_can_return_only_first_page(self):
        response = json.dumps({"esearchresult": {"count": "100", "idlist": ["1"]}})
        with patch.object(net, "get", return_value=response) as get:
            self.assertEqual(net.esearch("example", retmax=1, complete=False), ["1"])
        self.assertEqual(get.call_count, 1)

    def test_malformed_pubmed_xml_fails(self):
        with patch.object(net, "get", return_value="<broken"):
            with self.assertRaisesRegex(RuntimeError, "geçersiz XML"):
                net.efetch(["1"])

    def test_crossref_error_is_reported_instead_of_empty_success(self):
        row = {"journal": "Test", "source": "crossref", "issn": "1234-5678"}
        with tempfile.TemporaryDirectory() as directory:
            with patch.object(fetch, "WORK", Path(directory)), \
                    patch.object(journals, "source_map", return_value={"test": row}), \
                    patch.object(net, "get", side_effect=RuntimeError("network failure")):
                report = fetch.external("2026-11-01", "2026-11-02")["report"]
        self.assertIn("network failure", report[0]["error"])

    def test_truncated_crossref_result_is_reported(self):
        row = {"journal": "Test", "source": "crossref", "issn": "1234-5678"}
        response = json.dumps({"message": {"total-results": 101, "items": [{}] * 100}})
        with tempfile.TemporaryDirectory() as directory:
            with patch.object(fetch, "WORK", Path(directory)), \
                    patch.object(journals, "source_map", return_value={"test": row}), \
                    patch.object(net, "get", return_value=response):
                report = fetch.external("2026-11-01", "2026-11-02")["report"]
        self.assertIn("Crossref sonuçları eksik", report[0]["error"])

    def test_crossref_reads_all_pages_and_uses_matching_publication_date(self):
        requests = []
        row = {"journal": "Test", "issn": "1234-5678"}

        def response(_url, params, **kwargs):
            requests.append(dict(params))
            count = 100 if params["offset"] == 0 else 1
            items = [{"DOI": f"10.1234/{params['offset'] + i}", "title": ["Test title"],
                      "published-online": {"date-parts": [[2026, 11, 2]]},
                      "published": {"date-parts": [[2025, 1, 1]]}} for i in range(count)]
            return json.dumps({"message": {"total-results": 101, "items": items}})

        with patch.object(net, "get", side_effect=response):
            records = fetch._crossref(row, "2026-11-01", "2026-11-02")
        self.assertEqual(len(records), 101)
        self.assertEqual([r["offset"] for r in requests], [0, 100, 0, 100])
        self.assertEqual(records[0]["date"], "2026-11-02")

    def test_metadata_only_crossref_source_does_not_request_or_use_abstract(self):
        requests = []
        row = {"journal": "Test", "issn": "1234-5678", "metadata_only": "true"}

        def response(_url, params, **kwargs):
            requests.append(params)
            return json.dumps({"message": {"total-results": 1, "items": [{
                "DOI": "10.1234/test", "title": ["Test title"], "abstract": "not for use"
            }]}})

        with patch.object(net, "get", side_effect=response):
            records = fetch._crossref(row, "2026-11-01", "2026-11-02")
        self.assertTrue(all("abstract" not in request["select"] for request in requests))
        self.assertEqual(records[0]["abstract"], "")

    def test_model_corrections_survive_number_verification(self):
        rows = [{"id": "1", "card": {"sample": "312 hasta"}, "mismatches": ["tasarım düzeltildi"]}]
        records = {"1": {"abstract": "210 patients"}}
        cards.verify(rows, records)
        cards.verify(rows, records)
        self.assertEqual(rows[0]["mismatches"], ["tasarım düzeltildi", "özette yok: sample:312"])


class TestDates(unittest.TestCase):
    def test_window_is_seven_days(self):
        start, end = config.window(date(2026, 11, 22), 7)
        self.assertEqual((start, end), ("2026-11-15", "2026-11-22"))

    def test_issue_date_is_run_day(self):
        self.assertEqual(config.issue_date_for("weekly", date(2026, 11, 22)), date(2026, 11, 22))

    def test_period_label(self):
        self.assertEqual(config.period_label("2026-11-15", "2026-11-22"), "15–22 Kasım 2026")
        self.assertEqual(config.period_label("2026-10-30", "2026-11-22"), "30 Ekim – 22 Kasım 2026")

    def test_iso_or_empty(self):
        self.assertEqual(rules.iso_or_empty("2026-11-22T10:00:00"), "2026-11-22")
        self.assertEqual(rules.iso_or_empty("22.11.2026"), "")
        self.assertEqual(rules.iso_or_empty("2026-11"), "2026-11")

    def test_partial_publication_dates_are_not_dropped_if_they_overlap_the_window(self):
        rows = [{"id": "month", "date": "2026-12"}, {"id": "year", "date": "2026"},
                {"id": "old", "date": "2026-11"}]
        kept = rolling.merge([], rows, "id", lambda row: row["date"], "2026-12-03")
        self.assertEqual({row["id"] for row in kept}, {"month", "year"})


class TestScanState(unittest.TestCase):
    def test_initial_scan_and_missed_days_are_recovered(self):
        today = date(2026, 11, 10)
        self.assertEqual(scan_state.scan_start(None, today, "2026-11-03"), "2026-11-03")
        self.assertEqual(scan_state.scan_start({"scannedOn": "2026-11-08"}, today, "2026-11-03"),
                         "2026-11-07")
        self.assertEqual(scan_state.scan_start({"scannedOn": "2026-10-01"}, today, "2026-11-03"),
                         "2026-11-03")
        with self.assertRaises(ValueError):
            scan_state.scan_start({"scannedOn": "2026-11-11"}, today, "2026-11-03")

    def test_snapshot_restores_both_sources_and_rejects_failed_scan(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            pubmed = {"records": [{"pmid": "1"}]}
            external = {"records": [{"id": "doi:1"}], "report": []}
            with patch.object(config, "CONTENT", root / "content"), \
                    patch.object(config, "WORK", root / "work"):
                scan_state.save(date(2026, 11, 1), pubmed, external)
                state = scan_state.load()
                scan_state.restore(state)
                self.assertEqual(json.loads((config.WORK / "pubmed.json").read_text(encoding="utf-8")), pubmed)
                self.assertEqual(json.loads((config.WORK / "external.json").read_text(encoding="utf-8")), external)
                with self.assertRaises(RuntimeError):
                    scan_state.save(date(2026, 11, 2), pubmed,
                                    {"records": [], "report": [{"journal": "Test", "error": "failed"}]})
                self.assertEqual(scan_state.load(), state)

    def test_pipeline_uses_saved_snapshot_and_backfills_gap(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            pubmed = {"records": [{"pmid": "1"}]}
            external = {"records": [], "report": []}
            with patch.object(config, "CONTENT", root / "content"), \
                    patch.object(config, "WORK", root / "work"), \
                    patch.object(config, "ensure_dirs"), \
                    patch.object(run.memo_seed, "restore", return_value=[]), \
                    patch.object(run.memo_seed, "persist", return_value=[]), \
                    patch.object(fetch, "pubmed", return_value=pubmed) as scan, \
                    patch.object(fetch, "author_meta"), \
                    patch.object(fetch, "external", return_value=external):
                scan_state.save(date(2026, 11, 5), pubmed, external)
                self.assertEqual(run.main(["--date", "2026-11-08", "--stages", "scan",
                                           "--persistent-scan"]), 0)
                scan.assert_called_once_with("2026-11-04", "2026-11-08",
                                             keep_start="2026-11-01", merge_previous=True)
                self.assertEqual(scan_state.load()["scannedOn"], "2026-11-08")


class TestRawIssue(unittest.TestCase):
    def test_raw_records_are_unclassified_and_duplicate_dois_are_removed(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            pubmed = {"records": [{"pmid": "123", "title": "Original title", "doi": "10.1/test",
                                    "journal": "Test", "entry_date": "2026-11-01"}]}
            external = {"records": [
                {"title": "Duplicate", "journal": "Test", "doi": "10.1/TEST"},
                {"title": "Other", "journal": "Other", "doi": "10.2/test",
                 "url": "https://doi.org/10.2/test", "source": "crossref"}], "report": []}
            (root / "pubmed.json").write_text(json.dumps(pubmed), encoding="utf-8")
            (root / "external.json").write_text(json.dumps(external), encoding="utf-8")
            with patch.object(issue, "WORK", root), \
                    patch.object(issue, "coverage_table", return_value=[]), \
                    patch.object(issue.trials_state, "load", return_value=None):
                result = issue.build("2026-11-02", "2026-10-26", "2026-11-02", raw=True)
            self.assertEqual(result["aiStatus"], "unavailable")
            self.assertEqual([item["title"] for item in result["unclassified"]],
                             ["Original title", "Other"])
            self.assertEqual(result["direct"], [])
            self.assertEqual(result["external"], [])
            self.assertEqual(result["stats"]["external"], 1)

    def test_failed_or_missing_sources_block_raw_issue(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with patch.object(issue, "WORK", root):
                with self.assertRaisesRegex(RuntimeError, "kaynak taraması eksik"):
                    issue.build("2026-11-02", "2026-10-26", "2026-11-02", raw=True)
                (root / "pubmed.json").write_text('{"records":[]}', encoding="utf-8")
                (root / "external.json").write_text(
                    '{"records":[],"report":[{"error":"offline"}]}', encoding="utf-8")
                with self.assertRaisesRegex(RuntimeError, "kaynak taraması eksik"):
                    issue.build("2026-11-02", "2026-10-26", "2026-11-02", raw=True)


class TestTrialFilter(unittest.TestCase):
    def test_thoracic_trials_kept(self):
        for title in ("Cryoablation Versus Standard Nerve Block for Pain Control After Lung Surgery",
                      "INSPiRE - INtercostal Single Port Robot Evaluation",
                      "Thoracic Epidural Analgesia Versus Erector Spinae Plane Block After Median Sternotomy"):
            self.assertTrue(fetch.trial_relevant({"title": title}), title)

    def test_other_specialties_dropped(self):
        for title in ("PECS II Block Versus Intravenous Lidocaine for Analgesia in Breast Surgery",
                      "Discoid Excision Versus Segmental Resection for Rectal Endometriosis",
                      "Hypofractionated vs Standard Radiotherapy in Breast Cancer"):
            self.assertFalse(fetch.trial_relevant({"title": title}), title)

    def test_trial_scan_reads_all_pages(self):
        def response(_url, params):
            number = 2 if params.get("pageToken") else 1
            study = {"protocolSection": {
                "identificationModule": {"nctId": f"NCT0000000{number}", "briefTitle": "Thoracic surgery"},
                "statusModule": {"studyFirstPostDateStruct": {"date": "2026-11-01"}},
            }}
            payload = {"studies": [study]}
            if number == 1:
                payload["nextPageToken"] = "page-two"
            return json.dumps(payload)

        with tempfile.TemporaryDirectory() as directory:
            with patch.object(fetch, "WORK", Path(directory)), \
                    patch.object(net, "get", side_effect=response):
                result = fetch.trials("2026-11-01", "2026-11-15")
        self.assertEqual({row["nct"] for row in result}, {"NCT00000001", "NCT00000002"})

    def test_trial_scan_includes_updates_and_sorts_by_last_update(self):
        requested = []

        def response(_url, params):
            requested.append(params["filter.advanced"])
            studies = []
            if "LastUpdatePostDate" in params["filter.advanced"]:
                studies = [{"protocolSection": {
                    "identificationModule": {"nctId": "NCT00000001", "briefTitle": "Thoracic surgery"},
                    "statusModule": {"studyFirstPostDateStruct": {"date": "2020-01-01"},
                                     "lastUpdatePostDateStruct": {"date": "2026-11-14"}},
                }}]
            return json.dumps({"studies": studies})

        with tempfile.TemporaryDirectory() as directory:
            with patch.object(fetch, "WORK", Path(directory)), \
                    patch.object(net, "get", side_effect=response):
                result = fetch.trials("2026-11-01", "2026-11-15", keep_start="2026-11-01")
            with patch.object(issue, "WORK", Path(directory)):
                shown = issue.build_trials(result)
        self.assertEqual(len(requested), 3)
        self.assertEqual(result[0]["trigger"], "updated")
        self.assertEqual(shown[0]["date"], "2026-11-14")
        self.assertIn("son güncelleme 2026-11-14", shown[0]["dates"])


class TestTrialState(unittest.TestCase):
    def test_scan_is_due_after_fourteen_days(self):
        state = {"scannedOn": "2026-11-01", "records": []}
        self.assertTrue(trials_state.due(None, date(2026, 11, 1)))
        self.assertFalse(trials_state.due(state, date(2026, 11, 14)))
        self.assertTrue(trials_state.due(state, date(2026, 11, 15)))

    def test_long_interruption_is_backfilled_from_last_scan(self):
        self.assertEqual(trials_state.scan_start(None, date(2026, 11, 15)), "2026-11-01")
        self.assertEqual(trials_state.scan_start({"scannedOn": "2026-10-01"}, date(2026, 11, 15)),
                         "2026-10-01")
        self.assertEqual(trials_state.scan_start({"scannedOn": "2026-11-10"}, date(2026, 11, 15)),
                         "2026-11-01")

    def test_last_successful_scan_survives_a_new_runner(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            records = [{"nct": "NCT00000001", "title": "Thoracic surgery"}]
            with patch.object(config, "CONTENT", root / "content"), \
                    patch.object(config, "WORK", root / "work"):
                trials_state.save(date(2026, 11, 1), records)
                state = trials_state.load()
                trials_state.restore(state)
                restored = json.loads((config.WORK / "trials_raw.json").read_text(encoding="utf-8"))
                self.assertEqual(restored, records)
                self.assertEqual(state["scannedOn"], "2026-11-01")

    def test_invalid_snapshot_is_not_treated_as_an_empty_scan(self):
        with tempfile.TemporaryDirectory() as directory:
            with patch.object(config, "CONTENT", Path(directory)):
                path = trials_state.state_path()
                path.parent.mkdir(parents=True)
                path.write_text('{"scannedOn":"2026-11-01","records":{}}', encoding="utf-8")
                with self.assertRaises(ValueError):
                    trials_state.load()

    def test_article_scan_does_not_run_clinical_trials(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with patch.object(config, "CONTENT", root / "content"), \
                    patch.object(config, "WORK", root / "work"), \
                    patch.object(config, "ensure_dirs"), \
                    patch.object(run.memo_seed, "restore", return_value=[]), \
                    patch.object(run.memo_seed, "persist", return_value=[]), \
                    patch.object(fetch, "pubmed", return_value={"records": []}), \
                    patch.object(fetch, "author_meta"), \
                    patch.object(fetch, "external", return_value={"records": []}), \
                    patch.object(fetch, "trials") as trials:
                self.assertEqual(run.main(["--date", "2026-11-01", "--stages", "scan"]), 0)
                trials.assert_not_called()

    def test_failed_trial_scan_keeps_the_last_successful_state(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with patch.object(config, "CONTENT", root / "content"), \
                    patch.object(config, "WORK", root / "work"), \
                    patch.object(config, "ensure_dirs"), \
                    patch.object(run.memo_seed, "restore", return_value=[]), \
                    patch.object(fetch, "trials", side_effect=RuntimeError("network failure")):
                trials_state.save(date(2026, 11, 1), [{"nct": "NCT00000001"}])
                with self.assertRaises(RuntimeError):
                    run.main(["--date", "2026-11-15", "--stages", "scan_trials"])
                self.assertEqual(trials_state.load(), {
                    "scannedOn": "2026-11-01", "records": [{"nct": "NCT00000001"}]
                })


class TestNumbers(unittest.TestCase):
    def test_turkish_decimal_accepted(self):
        card = {"mainResult": "Risk 0,45 idi (p = 0,02)."}
        self.assertEqual(rules.numbers_missing(card, "risk was 0.45 (p = .02)"), [])

    def test_invented_number_flagged(self):
        card = {"sample": "Toplam 312 hasta."}
        self.assertEqual(rules.numbers_missing(card, "A total of 210 patients were included."),
                         ["sample:312"])

    def test_unspecified_is_ignored(self):
        card = {"followUp": "belirtilmemiş", "dataPeriod": "belirtilmemiş"}
        self.assertEqual(rules.numbers_missing(card, "no follow-up reported"), [])

    def test_ci_marker_is_not_a_source_number(self):
        card = {"mainResult": "OR 9,04; %95 GA 1,2-3,4; p < 0,001."}
        self.assertEqual(rules.numbers_missing(card, "OR 9.04 (1.2 to 3.4), p < 0.001"), [])

    def test_spelled_out_number_accepted(self):
        card = {"sample": "13 çalışmada 55 çocuk."}
        self.assertEqual(rules.numbers_missing(card, "Thirteen studies comprising 55 children"), [])

    def test_spelled_hundreds_accepted(self):
        card = {"sample": "453 olgu değerlendirildi."}
        abstract = "Four hundred fifty-three cases were assessed."
        self.assertEqual(rules.numbers_missing(card, abstract), [])
        self.assertEqual(rules.numbers_missing(card, "Four hundred and fifty-three cases."), [])


class TestScope(unittest.TestCase):
    def test_multicentre(self):
        self.assertEqual(rules.scope_of({"summary": "Çok merkezli bir çalışma."}), "cok_merkezli")

    def test_single_centre(self):
        self.assertEqual(rules.scope_of({"designLabel": "Tek merkezli retrospektif kohort."}),
                         "tek_merkezli")

    def test_unknown(self):
        self.assertEqual(rules.scope_of({"summary": "Kohort çalışması."}), "")


class TestJournals(unittest.TestCase):
    def test_issn_mapping_and_group(self):
        record = {"issns": ["0003-4975"], "journal": "Ann Thorac Surg"}
        self.assertEqual(journals.name_of(record), "Annals of Thoracic Surgery")
        self.assertEqual(journals.group_of(record), "A")

    def test_unlisted_journal(self):
        record = {"issns": ["9999-9999"], "journal": "Bilinmeyen Dergi"}
        self.assertEqual(journals.name_of(record), "Bilinmeyen Dergi")
        self.assertEqual(journals.group_of(record), "")

    def test_every_group_has_rule(self):
        for row in journals.rows():
            self.assertTrue(journals.group_rule(row["group"]))


class TestTaxonomy(unittest.TestCase):
    """Beş eksenli taksonomi kuralları."""
    def test_video_in_title_is_not_video_article(self):
        rec = {"title": "Single-level versus two-level block after video-assisted thoracoscopic resection",
               "pubtypes": ["Randomized Controlled Trial"]}
        self.assertEqual(taxonomy.pub_type(rec, {"design": "rct"}), "rct")
    def test_editorial_moves_to_indirect(self):
        rec = {"title": "Comment on lung cancer surgery", "pubtypes": ["Editorial"]}
        tax = taxonomy.describe(rec, {"interest": "dogrudan", "cardiac": False})
        self.assertEqual(tax["interest"], "dolayli")
    def test_case_label_sets_type(self):
        rec = {"title": "Rare thoracic tumour", "pubtypes": []}
        self.assertEqual(taxonomy.pub_type(rec, {"design": "other"}, "Olgu sunumu"), "olgu")
    def test_areas_limited_when_tagged(self):
        rec = {"title": "Thymectomy in myasthenia with pleural effusion", "abstract": ""}
        codes = taxonomy.areas(rec, {"tags": ["Mediasten"]})
        self.assertEqual(codes[0], "mediasten")
        self.assertLessEqual(len(codes), 2)
if __name__ == "__main__":
    unittest.main()


class TestListCheck(unittest.TestCase):
    """Sayı montajındaki dağıtım değişmezleri."""

    def _lists(self, **overrides):
        base = {key: [] for key in ("direct", "indirect", "videoCase", "offTopic", "cardiac", "unavailable")}
        base.update(overrides)
        return base

    def test_balanced_split_passes(self):
        records = [{"pmid": "1"}, {"pmid": "2"}]
        cls = {"1": {"interest": "dogrudan"}, "2": {"interest": "dolayli"}}
        lists = self._lists(direct=[{"pmid": "1"}], indirect=[{"pmid": "2"}])
        self.assertEqual(issue.check_lists(lists, records, cls), [])

    def test_missing_record_is_reported(self):
        records = [{"pmid": "1"}, {"pmid": "2"}]
        cls = {"1": {"interest": "dogrudan"}, "2": {"interest": "dolayli"}}
        lists = self._lists(direct=[{"pmid": "1"}])
        problems = issue.check_lists(lists, records, cls)
        self.assertTrue(problems)
        self.assertIn("liste toplamı 1", problems[0])

    def test_duplicate_record_is_reported(self):
        records = [{"pmid": "1"}]
        cls = {"1": {"interest": "dogrudan"}}
        lists = self._lists(direct=[{"pmid": "1"}], offTopic=[{"pmid": "1"}])
        problems = issue.check_lists(lists, records, cls)
        self.assertTrue(any("hem" in p for p in problems))


class TestMemoSeed(unittest.TestCase):
    """Belleğin depoya yazılıp .work boşken geri gelmesi."""

    def test_persist_and_restore(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp) / "work"
            seed = Path(tmp) / "seed"
            original = (memo_seed.WORK, memo_seed.SEED)
            memo_seed.WORK, memo_seed.SEED = work, seed
            try:
                work.mkdir()
                (work / "cls_memo.json").write_text('{"1": {}}', encoding="utf-8")
                self.assertEqual(memo_seed.persist(), ["cls_memo.json"])
                shutil.rmtree(work)
                work.mkdir()
                self.assertEqual(memo_seed.restore(), ["cls_memo.json"])
                self.assertTrue((work / "cls_memo.json").exists())
                # İkinci çağrı mevcut dosyayı ezmez.
                self.assertEqual(memo_seed.restore(), [])
            finally:
                memo_seed.WORK, memo_seed.SEED = original


class TestRolling(unittest.TestCase):
    def test_old_records_inside_window_kept(self):
        old = [{"pmid": "1", "entry_date": "2026-11-20"}, {"pmid": "2", "entry_date": "2026-11-10"}]
        new = [{"pmid": "3", "entry_date": "2026-11-23"}]
        merged = rolling.merge(old, new, "pmid", lambda r: r["entry_date"], "2026-11-16")
        self.assertEqual([r["pmid"] for r in merged], ["1", "3"])

    def test_new_record_wins_on_same_key(self):
        old = [{"pmid": "1", "entry_date": "2026-11-20", "title": "eski"}]
        new = [{"pmid": "1", "entry_date": "2026-11-20", "title": "yeni"}]
        merged = rolling.merge(old, new, "pmid", lambda r: r["entry_date"], "2026-11-16")
        self.assertEqual(merged[0]["title"], "yeni")

    def test_month_only_date_kept_when_the_month_overlaps_the_window(self):
        self.assertEqual(rolling.norm_date("2026-11"), "2026-11-01")
        self.assertEqual(rolling.norm_date("2026"), "2026-01-01")
        old = [{"id": "x", "date": "2026-11"}]
        merged = rolling.merge(old, [], "id", lambda r: r["date"], "2026-11-16")
        self.assertEqual(merged, old)

class NumberBoundaryTests(unittest.TestCase):
    def test_substring_of_larger_number_is_not_evidence(self):
        card = {"sample": "15 hasta"}
        self.assertEqual(rules.numbers_missing(card, "Toplam 1500 hasta alındı."), ["sample:15"])

    def test_exact_number_and_decimal_match(self):
        card = {"sample": "15 hasta", "mainResult": "HR 0,45"}
        self.assertEqual(rules.numbers_missing(card, "n=15; HR 0.45 (95% CI 0.30-0.67)."), [])


class IssueDateTests(unittest.TestCase):
    def test_default_issue_date_uses_istanbul_calendar(self):
        from datetime import datetime
        from zoneinfo import ZoneInfo
        self.assertEqual(config.issue_date_for(), datetime.now(ZoneInfo("Europe/Istanbul")).date())


class NodeBinaryTests(unittest.TestCase):
    def setUp(self):
        import os
        self.env = {k: os.environ.get(k) for k in ("LLM_PROVIDER", "LLM_NODE")}

    def tearDown(self):
        import os
        for k, v in self.env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v

    def test_external_provider_uses_plain_node(self):
        import os
        import llm
        os.environ.pop("LLM_NODE", None)
        os.environ["LLM_PROVIDER"] = "gemini"
        self.assertEqual(llm.node_binary(), shutil.which("node") or "node")

    def test_explicit_node_wins(self):
        import os
        import llm
        os.environ["LLM_NODE"] = "/opt/node"
        self.assertEqual(llm.node_binary(), "/opt/node")


class TaxonomyCoverageTests(unittest.TestCase):
    """Her doğrudan kayıt en az bir alan etiketi almalı; perioperatif konular kapsanmalı."""

    def _rec(self, title, abstract=""):
        return {"title": title, "abstract": abstract, "pubtypes": []}

    def test_analjezi_calishmasi_perioperatif(self):
        rec = self._rec("Erector spinae plane block versus paravertebral block after thoracic surgery")
        self.assertEqual(taxonomy.areas(rec, {})[0], "perioperatif")

    def test_hidatik_kist_benign(self):
        rec = self._rec("Preservation of the lung in surgery for pulmonary hydatid cyst")
        self.assertEqual(taxonomy.areas(rec, {})[0], "benign_akciger")

    def test_metastazektomi_akciger_kanseri(self):
        rec = self._rec("Lung metastasectomy for recurrent cervical cancer")
        self.assertEqual(taxonomy.areas(rec, {})[0], "akciger_kanseri")

    def test_eslesmeyen_kayit_genel_torasik_alir(self):
        rec = self._rec("A rare operative nuance in thoracic practice")
        tax = taxonomy.describe(rec, {"interest": "dogrudan"})
        self.assertEqual(tax["areas"], ["genel_torasik"])
        self.assertTrue(tax["tags"])


class NumberMatchTests(unittest.TestCase):
    """Sayı karşılaştırması küme üzerinden yapılmalı; virgül ondalık sanılmamalı."""

    def test_virgulden_sonra_gelen_sayi_bulunur(self):
        card = {"sample": "Eşleştirilmiş kohortta 57 hasta yer aldı."}
        abstract = "In the matched cohort, 57 patients with clinical N3 disease were included."
        self.assertEqual(rules.numbers_missing(card, abstract), [])

    def test_binlik_ayirici_eslesir(self):
        card = {"sample": "Toplam 1500 hasta."}
        abstract = "A total of 1,500 patients were included."
        self.assertEqual(rules.numbers_missing(card, abstract), [])

    def test_ondalik_virgul_ile_nokta_eslesir(self):
        card = {"mainResult": "Oran %67,2 bulundu."}
        abstract = "The rate was 67.2% in the matched cohort."
        self.assertEqual(rules.numbers_missing(card, abstract), [])

    def test_olmayan_sayi_yine_isaretlenir(self):
        card = {"sample": "Toplam 57 hasta."}
        abstract = "A total of 175 patients were included."
        self.assertEqual(rules.numbers_missing(card, abstract), ["sample:57"])


class EfetchChunkTests(unittest.TestCase):
    """Tek istekte yüzlerce PMID göndermek 414 veriyordu; efetch parçalamalı."""

    def test_parcalara_boler_ve_birlestirir(self):
        calls = []
        original = net.get

        def fake_get(url, params=None, **kwargs):
            calls.append(len(params["id"].split(",")))
            ids = params["id"].split(",")
            body = "".join(f"<PubmedArticle><PMID>{i}</PMID></PubmedArticle>" for i in ids)
            return f"<PubmedArticleSet>{body}</PubmedArticleSet>"

        net.get = fake_get
        try:
            root = net.efetch([str(1000 + i) for i in range(450)])
        finally:
            net.get = original
        self.assertEqual(calls, [200, 200, 50])
        self.assertEqual(len(list(root)), 450)



class AnimalScopeTests(unittest.TestCase):
    """Hayvan hastası olgular insan göğüs cerrahisi akışına girmemeli."""

    def test_evcil_ve_egzotik_turler(self):
        self.assertTrue(rules.is_animal_case("A case of diaphragmatic hernia in a cat"))
        self.assertTrue(rules.is_animal_case(
            "Rektal prolapsusla başvuran Hint misk kedisinde (Viverricula indica) gizli diyafragma hernisi"))
        self.assertTrue(rules.is_animal_case("Pulmonary hydatid cyst in a sheep"))

    def test_insan_hastaliklari_elenmez(self):
        self.assertFalse(rules.is_animal_case("Bird fancier's lung in a 42-year-old man"))
        self.assertFalse(rules.is_animal_case("Lung cancer resection in a 60-year-old woman"))

    def test_veteriner_dergi(self):
        self.assertTrue(rules.is_veterinary("Veterinary research communications"))
        self.assertTrue(rules.is_veterinary("Journal of Zoo and Wildlife Medicine"))
        self.assertFalse(rules.is_veterinary("Journal of Thoracic and Cardiovascular Surgery"))


class TriageScopeTests(unittest.TestCase):
    """İşçi önceki koşunun satırlarını da döndürür; sınıflandırma bugünkü kümeye sınırlı kalmalı."""

    def test_eski_kayitlar_sonuca_girmez(self):
        import classify
        rows = [
            {"id": "1", "interest": "dogrudan", "error": None},
            {"id": "2", "interest": "konu_disi", "error": None},
            {"id": "999", "interest": "dogrudan", "error": None},
            {"id": "3", "interest": None, "error": "zaman aşımı"},
        ]
        original = classify.llm.run_worker_reliable
        classify.llm.run_worker_reliable = lambda *a, **k: rows
        try:
            out = classify._triage([{"id": "1"}, {"id": "2"}, {"id": "3"}], "x.jsonl", "m", "test")
        finally:
            classify.llm.run_worker_reliable = original
        self.assertEqual(sorted(out), ["1", "2"])
