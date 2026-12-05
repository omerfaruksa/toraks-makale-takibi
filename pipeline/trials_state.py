"""Persist the last successful ClinicalTrials.gov scan between runners."""
from __future__ import annotations

import json
import os
from datetime import date

import config


def state_path():
    return config.CONTENT / "state" / "trials.json"


def load() -> dict | None:
    path = state_path()
    if not path.exists():
        return None
    state = json.loads(path.read_text(encoding="utf-8"))
    date.fromisoformat(state["scannedOn"])
    if not isinstance(state.get("records"), list):
        raise ValueError(f"Geçersiz ClinicalTrials durumu: {path}")
    return state


def due(state: dict | None, today: date) -> bool:
    return state is None or (today - date.fromisoformat(state["scannedOn"])).days >= config.TRIALS_DAYS


def scan_start(state: dict | None, today: date) -> str:
    normal_start, _ = config.window(today, config.TRIALS_DAYS)
    if state is None:
        return normal_start
    return min(normal_start, state["scannedOn"])


def restore(state: dict | None) -> None:
    if state is not None:
        config.WORK.mkdir(parents=True, exist_ok=True)
        (config.WORK / "trials_raw.json").write_text(
            json.dumps(state["records"], ensure_ascii=False), encoding="utf-8"
        )


def save(today: date, records: list[dict]) -> None:
    path = state_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps({"scannedOn": today.isoformat(), "records": records},
                              ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, path)
