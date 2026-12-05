import assert from 'node:assert/strict'
import test from 'node:test'

import { chunk, collectBatch } from '../pipeline/batch.mjs'

const items = (n) => Array.from({ length: n }, (_, i) => ({ id: String(1000 + i) }))

test('chunk kayıtları eşit gruplara böler, artan son grubu korur', () => {
  const groups = chunk(items(17), 8)
  assert.equal(groups.length, 3)
  assert.deepEqual(groups.map((g) => g.length), [8, 8, 1])
  assert.equal(groups.flat().length, 17)
})

test('chunk geçersiz boyutta tek kayıtlık gruplara düşer', () => {
  assert.deepEqual(chunk(items(3), 0).map((g) => g.length), [1, 1, 1])
  assert.deepEqual(chunk(items(3), -5).map((g) => g.length), [1, 1, 1])
  assert.deepEqual(chunk([], 8), [])
})

test('collectBatch kimlikleri bağlar, id alanını sonuçtan çıkarır', () => {
  const batch = items(3)
  const { rows, missing } = collectBatch(batch, [
    { id: '1002', interest: 'dogrudan', tags: [], design: 'cohort', cardiac: false, one_liner: '', why: 'x' },
    { id: '1000', interest: 'konu_disi', tags: [], design: 'other', cardiac: false, one_liner: '', why: 'y' },
    { id: '1001', interest: 'dolayli', tags: [], design: 'cohort', cardiac: false, one_liner: 'a', why: 'z' },
  ])
  assert.equal(rows.length, 3)
  assert.deepEqual(rows.map((r) => r.id).sort(), ['1000', '1001', '1002'])
  assert.equal('id' in rows[0], true)
  assert.equal(missing.length, 0)
})

test('collectBatch grupta olmayan ve yinelenen kimlikleri atar', () => {
  const batch = items(2)
  const { rows, missing } = collectBatch(batch, [
    { id: '1000', interest: 'dogrudan' },
    { id: '1000', interest: 'konu_disi' },
    { id: '9999', interest: 'dogrudan' },
  ])
  assert.equal(rows.length, 1)
  assert.equal(rows[0].interest, 'dogrudan')
  assert.deepEqual(missing.map((m) => m.id), ['1001'])
})

test('collectBatch bozuk yanıtta tüm grubu eksik sayar', () => {
  const batch = items(2)
  assert.deepEqual(collectBatch(batch, null).missing.map((m) => m.id), ['1000', '1001'])
  assert.deepEqual(collectBatch(batch, 'metin').missing.length, 2)
})
