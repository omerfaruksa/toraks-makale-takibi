#!/usr/bin/env bash
# Vercel yayını: siteyi derler (dist/) ve Vercel'deki toraks projesine üretim olarak yükler.
# Tarama yapmaz; content/issues altındaki mevcut sayıları kullanır.
# Token sırası: VERCEL_TOKEN ortam değişkeni, sonra pipeline/.work/vercel.token dosyası.
# Ön koşul: depo kökünde .vercel/project.json (vercel link --project toraks).
# Kullanım: bash pipeline/deploy_vercel.sh
set -euo pipefail
cd "$(dirname "$0")/.."

TOKEN="${VERCEL_TOKEN:-}"
if [ -z "$TOKEN" ] && [ -f pipeline/.work/vercel.token ]; then
  TOKEN="$(tr -d '[:space:]' < pipeline/.work/vercel.token)"
fi
if [ -z "$TOKEN" ]; then
  echo "VERCEL_TOKEN bulunamadı; dağıtım atlandı." >&2
  exit 1
fi
if [ ! -f .vercel/project.json ]; then
  echo ".vercel/project.json yok; vercel link --project toraks gerekli." >&2
  exit 1
fi

# Derleme her koşuda yapılır: yayın, depodaki en güncel sayılarla aynı olur.
if [ "${VERCEL_SKIP_BUILD:-0}" != "1" ]; then
  pnpm build
fi
if [ ! -f dist/index.html ]; then
  echo "dist/index.html yok; derleme başarısız." >&2
  exit 1
fi

OUT=.vercel/output
rm -rf "$OUT"
mkdir -p "$OUT/static"
cp -R dist/. "$OUT/static/"
printf '{"version":3}\n' > "$OUT/config.json"

vercel deploy --prebuilt --prod --yes --token "$TOKEN" 2>&1 | tail -4
