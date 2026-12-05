/** Toplu LLM çağrıları için yardımcılar: kayıtları gruplar, dönen sonuçları kimlikle eşler. */

/** Kayıtları en fazla `size` elemanlı gruplara böler. */
export function chunk(items, size) {
  const step = Math.max(1, Math.floor(Number(size) || 1))
  const out = []
  for (let i = 0; i < items.length; i += step) out.push(items.slice(i, i + step))
  return out
}

/**
 * Modelin döndürdüğü sonuç dizisini gruba bağlar.
 * Grupta olmayan veya yinelenen kimlikler atılır; eksik kalanlar `missing` içinde döner.
 */
export function collectBatch(batch, results) {
  const allowed = new Set(batch.map((item) => String(item.id)))
  const rows = []
  const seen = new Set()
  for (const raw of Array.isArray(results) ? results : []) {
    const id = String(raw?.id ?? '')
    if (!allowed.has(id) || seen.has(id)) continue
    seen.add(id)
    const { id: _ignored, ...fields } = raw
    rows.push({ id, ...fields })
  }
  const missing = batch.filter((item) => !seen.has(String(item.id)))
  return { rows, missing }
}
