"""Verimlilik dalgaları birim testleri: seçmeli kart doğrulaması ve ikinci geçiş kapsamı."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import cards  # noqa: E402
import classify  # noqa: E402


def card(**over):
    base = {
        "titleTr": "Test başlığı", "designLabel": "Retrospektif kohort",
        "summary": "Özet.", "sample": "120 hasta.", "comparison": "karşılaştırma yok",
        "outcomes": "Sağkalım.", "mainResult": "HR 0,72 (%95 GA 0,55-0,94), p=0,01",
        "followUp": "36 ay", "dataPeriod": "2015-2020",
    }
    base.update(over)
    return base


class NeedsVerifyTests(unittest.TestCase):
    def test_temiz_kart_dogrulama_istemez(self):
        row = {"id": "1", "card": card(), "numberMismatches": [], "titleUntranslated": False}
        self.assertFalse(cards.needs_verify(row))

    def test_sayi_uyusmazligi_dogrulama_ister(self):
        row = {"id": "1", "card": card(), "numberMismatches": ["0,72"], "titleUntranslated": False}
        self.assertTrue(cards.needs_verify(row))

    def test_cevrilmemis_baslik_dogrulama_ister(self):
        row = {"id": "1", "card": card(), "numberMismatches": [], "titleUntranslated": True}
        self.assertTrue(cards.needs_verify(row))

    def test_bos_alan_dogrulama_ister(self):
        row = {"id": "1", "card": card(sample="  "), "numberMismatches": [], "titleUntranslated": False}
        self.assertTrue(cards.needs_verify(row))

    def test_hatali_satir_dogrulama_istemez(self):
        self.assertFalse(cards.needs_verify({"id": "1", "error": "kota"}))
        self.assertFalse(cards.needs_verify({"id": "1"}))


class AuditTests(unittest.TestCase):
    def test_denetim_yalnizca_temiz_kartlardan_secer(self):
        temiz = [{"id": str(i), "card": card(), "numberMismatches": [], "titleUntranslated": False}
                 for i in range(20)]
        kusurlu = {"id": "x", "card": card(), "numberMismatches": ["1"], "titleUntranslated": False}
        eski = cards.AUDIT
        cards.AUDIT = 0.5
        try:
            secilen = cards.audit_sample(temiz + [kusurlu])
        finally:
            cards.AUDIT = eski
        self.assertTrue(secilen)
        self.assertNotIn("x", {row["id"] for row in secilen})
        self.assertLessEqual(len(secilen), 20)

    def test_denetim_kapaliysa_bos_doner(self):
        eski = cards.AUDIT
        cards.AUDIT = 0
        try:
            self.assertEqual(cards.audit_sample([{"id": "1", "card": card()}]), [])
        finally:
            cards.AUDIT = eski


class Pass2ScopeTests(unittest.TestCase):
    def setUp(self):
        self.records = [
            {"pmid": "1", "title": "VATS lobektomi", "abstract": "cerrahi seri"},
            {"pmid": "2", "title": "Adjuvan immunoterapi", "abstract": "sağkalım"},
            {"pmid": "3", "title": "Akciğer kanserinde tarama", "abstract": "düşük doz BT"},
        ]
        self.first = {"1": {"interest": "dogrudan"}, "2": {"interest": "dolayli"},
                      "3": {"interest": "konu_disi"}}
        self.payloads = {p: {"baslik": ""} for p in ("1", "2", "3")}

    def test_kapsam_all_dolayliyi_icerir(self):
        out = classify._candidates(self.records, self.first, self.payloads, scope="all")
        self.assertEqual({item["id"] for item in out}, {"1", "2"})

    def test_kapsam_direct_dolayliyi_atlar(self):
        out = classify._candidates(self.records, self.first, self.payloads, scope="direct")
        self.assertEqual({item["id"] for item in out}, {"1"})

    def test_cerrahi_anahtar_sozcuklu_konu_disi_her_kapsamda_gelir(self):
        kayitlar = [{"pmid": "4", "title": "Complications after lobectomy", "abstract": "thoracotomy series"}]
        first = {"4": {"interest": "konu_disi"}}
        payloads = {"4": {"baslik": ""}}
        for scope in ("all", "direct"):
            out = classify._candidates(kayitlar, first, payloads, scope=scope)
            self.assertEqual([item["id"] for item in out], ["4"])


if __name__ == "__main__":
    unittest.main()
