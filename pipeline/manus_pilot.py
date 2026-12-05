"""Tek seferlik, sentetik kayıtlarla Manus API bağlantı denemesi."""
from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request

API = "https://api.manus.ai/v2/"
TIMEOUT_SECONDS = 180
POLL_SECONDS = 5

SCHEMA = {
    "type": "object",
    "properties": {
        "records": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "id": {"type": "string"},
                    "interest": {"type": "string", "enum": ["dogrudan", "konu_disi"]},
                },
                "required": ["id", "interest"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["records"],
    "additionalProperties": False,
}

PROMPT = (
    "Bu iki kayıt tamamen uydurmadır. Yalnızca verilen başlıklara göre torasik cerrahiyle "
    "doğrudan ilgili olanı dogrudan, olmayanı konu_disi olarak sınıflandır. "
    "Araç, web, dosya, yeni görev veya arka plan işi kullanma. "
    "Her iki kimliği sonuçta aynen koru. "
    "1: Akciğer lobektomisi sonrası cerrahi sonuçlar. "
    "2: Serada domates yetiştirme yöntemleri."
)


def request(key: str, endpoint: str, *, payload: dict | None = None,
            params: dict | None = None) -> dict:
    url = API + endpoint
    if params:
        url += "?" + urllib.parse.urlencode(params)
    body = json.dumps(payload).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(url, data=body, headers={
        "x-manus-api-key": key,
        "Content-Type": "application/json",
    })
    try:
        with urllib.request.urlopen(req, timeout=30) as response:
            data = json.load(response)
    except urllib.error.HTTPError as exc:
        code = exc.code
        exc.close()
        raise RuntimeError(f"Manus {endpoint} isteği başarısız: HTTP {code}") from None
    except (OSError, ValueError) as exc:
        raise RuntimeError(f"Manus {endpoint} isteği başarısız: {type(exc).__name__}") from None
    if not isinstance(data, dict) or data.get("ok") is not True:
        raise RuntimeError(f"Manus {endpoint} başarısız yanıt döndürdü")
    return data


def output_result(key: str, task_id: str) -> dict | None:
    params = {"task_id": task_id, "order": "desc", "limit": 100}
    seen_cursors = set()
    while True:
        data = request(key, "task.listMessages", params=params)
        messages = data.get("messages")
        if not isinstance(messages, list):
            raise RuntimeError("Manus mesaj listesi geçersiz")
        for message in messages:
            if message.get("type") == "structured_output_result":
                result = message.get("structured_output_result")
                if not isinstance(result, dict) or result.get("success") is not True:
                    raise RuntimeError("Manus yapılandırılmış çıktı üretemedi")
                return result.get("value")
        if not data.get("has_more"):
            return None
        cursor = data.get("next_cursor")
        if not cursor or cursor in seen_cursors or len(seen_cursors) >= 5:
            raise RuntimeError("Manus mesaj sayfalaması geçersiz")
        seen_cursors.add(cursor)
        params["cursor"] = cursor


def waiting_reason(key: str, task_id: str) -> str | None:
    data = request(key, "task.listMessages", params={"task_id": task_id, "order": "desc", "limit": 100})
    messages = data.get("messages")
    if not isinstance(messages, list):
        raise RuntimeError("Manus mesaj listesi geçersiz")
    for message in messages:
        if not isinstance(message, dict) or message.get("type") != "status_update":
            continue
        update = message.get("status_update")
        if not isinstance(update, dict):
            raise RuntimeError("Manus durum olayı geçersiz")
        if update.get("agent_status") != "waiting":
            return None
        detail = update.get("status_detail")
        event_type = detail.get("waiting_for_event_type") if isinstance(detail, dict) else None
        if isinstance(event_type, str) and event_type.isascii() and event_type.isalnum() and len(event_type) <= 80:
            return event_type
        return "nedeni bildirilmedi"
    return None


def validate(value: object) -> list[dict]:
    if not isinstance(value, dict) or set(value) != {"records"} or not isinstance(value["records"], list):
        raise RuntimeError("Manus deneme çıktısı geçersiz")
    records = value["records"]
    if len(records) != 2 or any(
        not isinstance(row, dict) or set(row) != {"id", "interest"}
        or row["id"] not in ("1", "2") or row["interest"] not in ("dogrudan", "konu_disi")
        for row in records
    ) or {row["id"] for row in records} != {"1", "2"}:
        raise RuntimeError("Manus deneme kayıtları geçersiz veya eksik")
    return records


def run(key: str) -> tuple[list[dict], int | None]:
    if not key:
        raise RuntimeError("MANUS_API_KEY tanımlı değil")
    try:
        created = request(key, "task.create", payload={
            "message": {"content": PROMPT},
            "title": "Toraks literatür sentetik API denemesi",
            "agent_profile": "lite",
            "share_visibility": "private",
            "clear_connectors": True,
            "interactive_mode": False,
            "structured_output_schema": SCHEMA,
        })
    except RuntimeError as exc:
        raise RuntimeError(f"{exc}; görev oluşturulmuş olabilir, yeniden denemeden Manus'u kontrol edin") from None
    task_id = created.get("task_id")
    if not isinstance(task_id, str) or not task_id:
        raise RuntimeError("Manus görev kimliği döndürmedi; yeniden denemeden Manus'u kontrol edin")
    deadline = time.monotonic() + TIMEOUT_SECONDS
    finished = False
    try:
        while time.monotonic() < deadline:
            detail = request(key, "task.detail", params={"task_id": task_id}).get("task")
            if not isinstance(detail, dict):
                raise RuntimeError("Manus görev durumu geçersiz")
            status = detail.get("status")
            if status == "stopped" and not detail.get("has_running_background_jobs"):
                result = output_result(key, task_id)
                if result is not None:
                    records = validate(result)
                    credits = detail.get("credit_usage")
                    if credits is not None and (type(credits) is not int or credits < 0):
                        raise RuntimeError("Manus görev kredi bilgisi geçersiz")
                    finished = True
                    return records, credits
            elif status == "waiting":
                reason = waiting_reason(key, task_id)
                if reason is not None:
                    raise RuntimeError(f"Manus görevi girdi veya onay bekliyor: {reason}")
            elif status in ("error", "deleted"):
                raise RuntimeError(f"Manus görevi tamamlanmadı: {status}")
            elif status not in ("running", "stopped"):
                raise RuntimeError("Manus görev durumu tanınmadı")
            time.sleep(POLL_SECONDS)
        raise RuntimeError("Manus denemesi zaman aşımına uğradı")
    finally:
        if not finished:
            try:
                request(key, "task.stop", payload={"task_id": task_id})
            except RuntimeError as exc:
                print(f"UYARI: Görev durdurulamadı ({exc}); Manus hesabından durumunu kontrol edin.")


def main() -> None:
    try:
        rows, credits = run(os.environ.get("MANUS_API_KEY", "").strip())
    except RuntimeError as exc:
        raise SystemExit(str(exc)) from None
    for row in rows:
        print(f"Örnek {row['id']}: {row['interest']}")
    print(f"Görev kredi kullanımı: {credits if credits is not None else 'bildirilmedi'}")
    if {r["id"]: r["interest"] for r in rows} != {"1": "dogrudan", "2": "konu_disi"}:
        raise SystemExit("Deneme sınıflandırması beklenen sonuçlarla uyuşmadı")


if __name__ == "__main__":
    main()
