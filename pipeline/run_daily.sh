#!/usr/bin/env bash
# Günlük site güncellemesi: son 24 saati tarar, 7 günlük kayan pencereye ekler,
# sayıyı üretir ve siteyi besler. Pencereyi baştan kurmak için: --scan-window 7
# Aynı kayıtlar için LLM belleği (.work/cls_memo.json, cards_memo.json) kullanılır.
# Bellek ayrıca content/memo altında saklanır; .work kaybolursa oradan geri gelir.
# Koşu çıktısı pipeline/.work/run.log dosyasına da yazılır.
# Sonda site derlenip Vercel'deki toraks projesine yüklenir (VERCEL_DEPLOY=0 ile kapatılır).
# Kullanım: bash pipeline/run_daily.sh [--date YYYY-MM-DD] [--stages ...]
set -euo pipefail
cd "$(dirname "$0")/.."
LOG=pipeline/.work/run.log
mkdir -p "$(dirname "$LOG")"
# Günlük dosyası sınırsız büyümesin: 2 MB üstündeyse son 2000 satır tutulur.
if [ -f "$LOG" ] && [ "$(wc -c < "$LOG")" -gt 2097152 ]; then
  tail -n 2000 "$LOG" > "$LOG.tmp" && mv "$LOG.tmp" "$LOG"
fi
{
  echo "=== $(date -Iseconds) günlük koşu ==="
  python3 pipeline/run.py --cadence daily --report "$@"
} 2>&1 | tee -a "$LOG"
STATUS="${PIPESTATUS[0]}"

# Vercel yayını: dist/ yeniden derlenir ve toraks projesine üretim olarak yüklenir.
# Token: VERCEL_TOKEN ya da pipeline/.work/vercel.token. Hata günlük akışı durdurmaz.
if [ "$STATUS" -eq 0 ] && [ "${VERCEL_DEPLOY:-1}" = "1" ] && { [ -n "${VERCEL_TOKEN:-}" ] || [ -f pipeline/.work/vercel.token ]; }; then
  if pnpm build >>"$LOG" 2>&1 && bash pipeline/deploy_vercel.sh >>"$LOG" 2>&1; then
    echo "Vercel yayını güncellendi: https://toraks.vercel.app"
  else
    echo "Vercel dağıtımı başarısız; günlük akış tamamlandı (ayrıntı: $LOG)." >&2
  fi
fi

exit "$STATUS"
