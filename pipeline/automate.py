"""Produce missing daily issues without AI, retaining the existing archive."""
from __future__ import annotations

import json
import subprocess
import sys
from datetime import date, timedelta

import config
import scan_state


def missing_dates(today: date) -> list[date]:
    index = json.loads(config.INDEX.read_text(encoding="utf-8"))
    if not isinstance(index, list) or not index:
        raise ValueError("Sayı dizini boş veya geçersiz; otomasyon başlatılmadı")
    dates = [date.fromisoformat(item["date"]) for item in index]
    if len(set(dates)) != len(dates):
        raise ValueError("Sayı dizininde yinelenen tarihler var")
    latest = max(dates)
    if not (config.ISSUES / f"{latest.isoformat()}.json").is_file():
        raise ValueError("Dizindeki en yeni sayı dosyası bulunamadı")
    if latest > today:
        raise ValueError("En yeni sayı bugünden sonraya ait")
    state = scan_state.load()
    if state is not None and date.fromisoformat(state["scannedOn"]) != latest:
        raise ValueError("Kaynak durumu ve en yeni sayı tarihi uyuşmuyor")
    missing = [latest + timedelta(days=offset) for offset in range(1, (today - latest).days + 1)]
    for day in missing:
        if (config.ISSUES / f"{day.isoformat()}.json").exists():
            raise ValueError(f"{day.isoformat()} sayı dosyası dizinde yok; üzerine yazılmadı")
    return missing


def main() -> None:
    for day in missing_dates(config.issue_date_for()):
        print(f"Otomatik sayı: {day.isoformat()}", flush=True)
        subprocess.run(
            [sys.executable, str(config.PIPELINE / "run.py"), "--date", day.isoformat(),
             "--persistent-scan", "--raw"],
            cwd=config.ROOT,
            check=True,
        )


if __name__ == "__main__":
    main()
