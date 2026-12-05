#!/usr/bin/env bash
# Manus yayını: en güncel sayıyı doğrular, değişiklik varsa işleyip origin'e iter.
# origin'e itme Manus tarafında otomatik yayını tetikler; GitHub deposu da güncellenir.
# Kapatma: VERIFY_SKIP=1 (doğrulama), PUBLISH=0 (bu betiğin çağrısı run_daily.sh içinde).
# Kullanım: bash pipeline/publish_manus.sh
set -euo pipefail
cd "$(dirname "$0")/.."
LOG=pipeline/.work/run.log
mkdir -p "$(dirname "$LOG")"

ISSUE="$(ls -1t content/issues/*.json 2>/dev/null | head -1 || true)"
VERIFY=/home/ubuntu/skills/literature-tracking-site/scripts/verify_issue.py
if [ "${VERIFY_SKIP:-0}" != "1" ] && [ -n "$ISSUE" ] && [ -f "$VERIFY" ]; then
  if python3 "$VERIFY" "$ISSUE" >>"$LOG" 2>&1; then
    echo "Sayı doğrulaması geçti: $(basename "$ISSUE")"
  else
    echo "Sayı doğrulaması geçmedi: $(basename "$ISSUE"); yayın yapılmadı." >&2
    exit 1
  fi
fi

if [ -z "$(git status --porcelain)" ]; then
  echo "Değişiklik yok; itme ve yayın atlandı."
  exit 0
fi

git add -A
git commit -q -m "Gunluk sayi: $(basename "${ISSUE:-guncelleme}" .json)"
if git push origin HEAD:main >>"$LOG" 2>&1; then
  echo "Manus yayını tetiklendi (origin main)."
else
  echo "origin itme başarısız; Manus yayını güncellenmedi (ayrıntı: $LOG)." >&2
fi
if git remote get-url gh >/dev/null 2>&1; then
  if git push gh HEAD:main >>"$LOG" 2>&1; then
    echo "GitHub deposu güncellendi (gh main)."
  else
    echo "GitHub itme başarısız (ayrıntı: $LOG)." >&2
  fi
fi
