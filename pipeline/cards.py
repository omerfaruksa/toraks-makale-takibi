"""Çalışma kartı üretimi ve sayı doğrulaması.

Kartı model yazar, sayılar burada kaynak özetle karşılaştırılır. Model doğrulaması
artık her kartta değil, yalnız gerekli görülen kartlarda çalışır: sayı uyuşmazlığı,
çevrilmemiş başlık, boş alan veya rastgele denetim örneği. Temiz kartlar için
deterministik denetim tek başına yeterli sayılır (Dalga 2).
"""
from __future__ import annotations

import hashlib
import json
import os
import random

import journals
import llm
import memo
import rules
from config import MODEL_DEEP, WORK

# Kart doğrulaması: "all" her yeni kartı doğrular (varsayılan), "selective" yalnız
# kusurlu kartları ve denetim örneğini doğrular. Ölçüm: doğrulama 8 kartın 8'inde
# alan değiştiriyor, deterministik denetim bunların hiçbirini yakalamıyor.
VERIFY_MODE = os.environ.get("CARD_VERIFY", "all").strip().lower()
AUDIT = float(os.environ.get("CARD_VERIFY_AUDIT", "0.1"))
REQUIRED = ("titleTr", "designLabel", "summary", "sample", "comparison", "outcomes",
            "mainResult", "followUp", "dataPeriod")


def targets(records: list[dict], cls: dict) -> list[dict]:
    out = []
    for rec in records:
        hit = cls.get(rec["pmid"]) or {}
        if hit.get("interest") != "dogrudan" or hit.get("cardiac"):
            continue
        if not rules.clean(rec.get("abstract")):
            continue
        out.append({
            "id": rec["pmid"],
            "payload": {
                "dergi": journals.name_of(rec),
                "baslik": rules.clean(rec.get("title")),
                "ozet": rules.clean(rec.get("abstract"))[:2600],
                "yayin_turleri": rec.get("pubtypes") or [],
                "tasarim_ipucu": hit.get("design"),
                "konu_etiketleri": hit.get("tags") or [],
            },
        })
    return out


def verify(rows: list[dict], records: dict[str, dict], quiet: bool = False) -> list[dict]:
    """Sayı karşılaştırması: özette bulunmayan sayılar `numberMismatches` alanına yazılır."""
    checked = flagged = untranslated = 0
    for row in rows:
        if row.get("error") or not row.get("card"):
            continue
        rec = records.get(row["id"])
        if not rec:
            continue
        card = row["card"]
        # Kural: Türkçe başlık zorunlu. Model başlığı çevirmeden bırakırsa görünür olsun.
        same_title = (str(card.get("titleTr") or "").strip().lower()
                      == str(card.get("titleOrig") or "").strip().lower())
        row["titleUntranslated"] = bool(card.get("titleTr")) and same_title
        if row["titleUntranslated"]:
            untranslated += 1
        missing = rules.numbers_missing(row["card"], rec.get("abstract") or "")
        row["numberMismatches"] = missing
        row["mismatches"] = list(dict.fromkeys(row.get("mismatches") or []))
        checked += 1
        if missing:
            flagged += 1
            for mismatch in missing:
                message = f"özette yok: {mismatch}"
                if message not in row["mismatches"]:
                    row["mismatches"].append(message)
    if not quiet:
        print(f"  sayı denetimi: {checked} kart, {flagged} uyarı")
        if untranslated:
            print(f"  çeviri denetimi: {untranslated} kart başlığı çevrilmemiş")
    return rows


def needs_verify(row: dict) -> bool:
    """Model doğrulaması gerekip gerekmediği: sayı, çeviri veya boş alan kusuru."""
    if row.get("error") or not row.get("card"):
        return False
    if row.get("numberMismatches") or row.get("titleUntranslated"):
        return True
    card = row["card"]
    return any(not str(card.get(field) or "").strip() for field in REQUIRED)


def audit_sample(rows: list[dict]) -> list[dict]:
    """Temiz kartlardan rastgele denetim örneği: doğrulamanın sessizce bozulmadığını gösterir."""
    clean = [row for row in rows if row.get("card") and not needs_verify(row)]
    if not clean or AUDIT <= 0:
        return []
    return random.sample(clean, max(1, round(len(clean) * AUDIT)))


def model_verify(rows: list[dict], records: dict[str, dict]) -> list[dict]:
    """Seçilen kartları modelle doğrular, düzeltilmiş kartları yerine yazar."""
    if VERIFY_MODE != "selective":
        selected = list(rows)
        audit = []
    else:
        selected = [row for row in rows if needs_verify(row)]
        audit = audit_sample(rows)
    audit_ids = {row["id"] for row in audit}
    selected += [row for row in audit if row["id"] not in {r["id"] for r in selected}]
    if not selected:
        print("  model doğrulaması: gerekli kart yok")
        return rows
    # İşçi, çıktı dosyasındaki tamamlanmış kimlikleri atlar. Aynı PMID için yeni bir
    # taslak üretildiğinde eski doğrulama satırı kullanılmasın diye kimlik taslağın
    # parmak iziyle ayrılır.
    items, keyed = [], {}
    for row in selected:
        if row["id"] not in records:
            continue
        fingerprint = hashlib.sha1(
            json.dumps(row["card"], sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:10]
        key = f"{row['id']}:{fingerprint}"
        keyed[key] = row["id"]
        items.append({
            "id": key,
            "payload": {
                "ozet": rules.clean(records[row["id"]].get("abstract"))[:2600],
                "kart": row["card"],
            },
        })
    print(f"  model doğrulaması: {len(items)} kart ({len(selected) - len(audit)} kusurlu, "
          f"{len(audit)} denetim örneği)")
    results = llm.run_worker_reliable("verify", items, "verify.jsonl", MODEL_DEEP, "doğrulama")
    by_id = {keyed[res["id"]]: res for res in results
             if res["id"] in keyed and not res.get("error") and res.get("card")}
    for row in rows:
        hit = by_id.get(row["id"])
        if not hit:
            continue
        row["card"] = hit["card"]
        merged = list(row.get("mismatches") or [])
        for item in hit.get("mismatches") or []:
            if item not in merged:
                merged.append(item)
        row["mismatches"] = merged
    return rows


MEMO = "cards_memo.json"


def run(records: list[dict], cls: dict) -> dict[str, dict]:
    WORK.mkdir(parents=True, exist_ok=True)
    memory = memo.load(MEMO)
    items = targets(records, cls)
    # Günlük kadansta aynı kart yedi kez yazılmasın: önceki kartlar yeniden kullanılır.
    todo, cached = memo.partition(items, memory)
    if cached:
        print(f"  bellekten: {len(cached)}/{len(items)} kart")
    fresh = llm.run_worker_reliable("cards", todo, "cards.jsonl", MODEL_DEEP,
                                 "kart") if todo else []
    # Pencere dışına çıkan kayıtların kartları dosyada kalmasın: işçi dosyayı
    # baştan okuduğu için eski satırlar denetim sayısını şişiriyordu.
    keep = {item["id"] for item in items}
    fresh = [row for row in fresh if (row.get("id") or row.get("pmid")) in keep]
    by_pmid = {r["pmid"]: r for r in records}
    rows = verify(list(cached.values()) + fresh, by_pmid)
    # Yeni kartlar seçmeli doğrulanır; bellekten gelen kartlar zaten doğrulanmıştır.
    if fresh:
        fresh = model_verify(fresh, by_pmid)
        rows = list(cached.values()) + fresh
        verify(rows, by_pmid, quiet=True)
    (WORK / "cards.jsonl").write_text(
        "\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8")
    cards = {r["id"]: r for r in rows if not r.get("error") and r.get("card")}
    payloads = {item["id"]: item["payload"] for item in items}
    memory.update({memo.key(pmid, payloads[pmid]): row
                   for pmid, row in cards.items() if pmid in payloads})
    memo.save(MEMO, memory)
    print(f"  kart: {len(cards)}/{len(items)}")
    return cards
