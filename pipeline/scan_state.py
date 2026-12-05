"""Günlük kaynak taramasını yeni çalıştırmalara eksiksiz taşı."""
from __future__ import annotations

import json
import os
from datetime import date, timedelta

import config


def path():
    return config.CONTENT / "state" / "scan.json"


def load() -> dict | None:
    if not path().exists():
        return None
    state = json.loads(path().read_text(encoding="utf-8"))
    date.fromisoformat(state["scannedOn"])
    for source in ("pubmed", "external"):
        if not isinstance(state.get(source), dict) or not isinstance(state[source].get("records"), list):
            raise ValueError(f"Geçersiz tarama durumu: {path()}")
    return state


def scan_start(state: dict | None, today: date, window_start: str) -> str:
    if state is None:
        return window_start
    scanned = date.fromisoformat(state["scannedOn"])
    if scanned > today:
        raise ValueError("Kaynak tarama durumu istenen sayı tarihinden daha yeni")
    return max(date.fromisoformat(window_start), scanned - timedelta(days=1)).isoformat()


def restore(state: dict | None) -> None:
    if state is None:
        return
    config.WORK.mkdir(parents=True, exist_ok=True)
    for source in ("pubmed", "external"):
        (config.WORK / f"{source}.json").write_text(
            json.dumps(state[source], ensure_ascii=False), encoding="utf-8")


def save(today: date, pubmed: dict, external: dict, *, omit_abstracts: bool = False) -> None:
    failures = [r for r in external.get("report", []) if r.get("error")]
    if failures:
        names = ", ".join(str(r.get("journal") or r.get("source")) for r in failures)
        raise RuntimeError(f"Kaynak taraması eksik; durum kaydedilmedi: {names}")
    if omit_abstracts:
        pubmed = {**pubmed, "records": [{k: v for k, v in row.items() if k != "abstract"}
                                       for row in pubmed["records"]]}
        external = {**external, "records": [{k: v for k, v in row.items() if k != "abstract"}
                                           for row in external["records"]]}
    target = path()
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_suffix(".json.tmp")
    tmp.write_text(json.dumps({"scannedOn": today.isoformat(), "pubmed": pubmed,
                               "external": external}, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    os.replace(tmp, target)
