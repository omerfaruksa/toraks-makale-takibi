"""Sınıflandırma: iki geçişli LLM + deterministik kural katmanı.

Eski hattaki prep.py + triage.mjs + prep2.py + recheck.mjs + merge_cls.py beş
adımının yerini alır. Model yalnızca "ne görüyorsun" sorusunu yanıtlar; grup
kuralları burada, kodda uygulanır (A grubunda konu dışı kalmaz, D grubu başlık).
"""
from __future__ import annotations

import json
import os

import journals
import llm
import memo
import rules
from config import MODEL_DEEP, MODEL_FAST, WORK


def _payload(rec: dict) -> dict:
    group = journals.group_of(rec)
    return {
        "dergi": journals.name_of(rec),
        "grup": group or "liste_disi",
        "grup_kurali": journals.group_rule(group),
        "yayin_turleri": rec.get("pubtypes") or [],
        "dil": rec.get("language") or "",
        "baslik": rules.clean(rec.get("title")),
        "ozet": rules.clean(rec.get("abstract"))[:2400] or "(özet yok)",
    }


MEMO = "cls_memo.json"


def _triage(items: list[dict], out_name: str, model: str, label: str,
            batch: int = 8) -> dict[str, dict]:
    # Toplu triyaj: sistem istemi her kayıtta yeniden gönderilmez. batch=1 eski davranış.
    rows = llm.run_worker_reliable("triage", items, out_name, model, label, batch=batch)
    # İşçi, aynı çıktı dosyasındaki önceki satırları da döndürür (yeniden başlatma
    # kolaylığı). Bu satırlar bugünün kayıt kümesinde bulunmayabilir; ikinci geçişte
    # sözlük araması KeyError veriyordu. Sonuçlar istenen kimliklerle sınırlanır.
    wanted = {item["id"] for item in items}
    return {r["id"]: r for r in rows if not r.get("error") and r.get("id") in wanted}


# İkinci geçiş kapsamı: "all" (Doğrudan + Dolaylı + cerrahi anahtar sözcüklü konu dışı)
# veya "direct" (Dolaylı atlanır). Varsayılan ölçümle belirlenir; PASS2_SCOPE ile değişir.
PASS2_SCOPE = os.environ.get("PASS2_SCOPE", "all").strip().lower()


def _candidates(records: list[dict], first: dict[str, dict],
                payloads: dict[str, dict], scope: str | None = None) -> list[dict]:
    """İkinci geçiş adayları: Doğrudan, (kapsam açıksa) Dolaylı ve cerrahi anahtar sözcüklü kayıtlar."""
    active = (scope or PASS2_SCOPE or "all").strip().lower()
    out = []
    for rec in records:
        hit = first.get(rec["pmid"])
        if not hit:
            continue
        interest = hit.get("interest")
        text = f"{rec.get('title', '')} {rec.get('abstract', '')}"
        if interest == "dogrudan" or (interest == "dolayli" and active != "direct") or (
                interest == "konu_disi" and rules.SURGICAL_KEYWORD.search(text)):
            out.append({"id": rec["pmid"], "payload": payloads[rec["pmid"]]})
    return out


def run(records: list[dict]) -> dict:
    WORK.mkdir(parents=True, exist_ok=True)
    memory = memo.load(MEMO)
    # Günlük kadans aynı kayıtları yedi kez görmemek için önceki kararlar saklanır.
    payloads = {r["pmid"]: _payload(r) for r in records}
    items = [{"id": r["pmid"], "payload": payloads[r["pmid"]]} for r in records]
    todo, cached = memo.partition(items, memory)
    if cached:
        print(f"  bellekten: {len(cached)}/{len(records)} kayıt")

    first = _triage(todo, "classify_pass1.jsonl", MODEL_FAST, "birinci geçiş", batch=8)
    print(f"  birinci geçiş: {len(first)}/{len(todo)}")

    second_items = _candidates([r for r in records if r["pmid"] in first], first, payloads)
    # Derin modelde 4'lü grup tek çağrı bütçesini aşıyor (sağlayıcı reddediyor);
    # ikinci geçiş tek kayıtla sorulur, kayıt sayısı günde ~50 olduğu için maliyeti sınırlı.
    second = _triage(second_items, "classify_pass2.jsonl", MODEL_DEEP, "ikinci geçiş", batch=1)
    print(f"  ikinci geçiş: {len(second)}/{len(second_items)}")

    final = dict(cached)
    for pmid, hit in first.items():
        final[pmid] = {
            "interest": hit.get("interest") or "konu_disi",
            "cardiac": bool(hit.get("cardiac")),
            "tags": hit.get("tags") or [],
            "design": hit.get("design") or "other",
            "one_liner": hit.get("one_liner") or "",
            "source": "triage",
        }

    by_pmid = {r["pmid"]: r for r in records}
    for pmid, hit in second.items():
        if pmid not in by_pmid:
            continue
        interest = hit.get("interest") or "konu_disi"
        cardiac = bool(hit.get("cardiac"))
        # A grubu: ikinci geçişe gelen (cerrahi anahtar sözcüklü) kayıt konu dışı kalmaz.
        if journals.group_of(by_pmid[pmid]) == "A" and interest == "konu_disi" and not cardiac:
            interest = "dolayli"
        final[pmid] = {
            "interest": interest,
            "cardiac": cardiac,
            "tags": hit.get("tags") or [],
            "design": hit.get("design") or "other",
            "one_liner": hit.get("one_liner") or final.get(pmid, {}).get("one_liner") or "",
            "source": "recheck",
        }

    (WORK / "final_cls.json").write_text(json.dumps(final, ensure_ascii=False, indent=0), encoding="utf-8")
    memory.update({memo.key(pmid, payloads[pmid]): value
                   for pmid, value in final.items() if pmid in payloads})
    memo.save(MEMO, memory)
    counts = {}
    for value in final.values():
        key = (value["interest"], value["cardiac"])
        counts[key] = counts.get(key, 0) + 1
    for key in sorted(counts):
        print(f"  {key}: {counts[key]}")
    return final
