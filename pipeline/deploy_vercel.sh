#!/usr/bin/env bash
# Derlenmiş siteyi (dist/) Vercel'deki toraks projesine üretim olarak yükler.
# Token sırası: VERCEL_TOKEN ortam değişkeni, sonra pipeline/.work/vercel.token dosyası.
# Ön koşul: pnpm build ile üretilmiş dist/ ve depo kökünde .vercel/project.json.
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
if [ ! -f dist/index.html ]; then
  echo "dist/index.html yok; önce pnpm build çalıştırın." >&2
  exit 1
fi
if [ ! -f .vercel/project.json ]; then
  echo ".vercel/project.json yok; vercel link --project toraks gerekli." >&2
  exit 1
fi

OUT=.vercel/output
rm -rf "$OUT"
mkdir -p "$OUT/static"
cp -R dist/. "$OUT/static/"
printf '{"version":3}\n' > "$OUT/config.json"

vercel deploy --prebuilt --prod --yes --token "$TOKEN" 2>&1 | tail -4
