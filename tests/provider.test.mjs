import test from 'node:test'
import assert from 'node:assert/strict'

process.env.LLM_PROVIDER = 'anthropic'
process.env.ANTHROPIC_API_KEY = 'test-key'
process.env.LLM_BASE_URL = 'https://example.invalid'
const { LlmClient, messageText } = await import('../pipeline/provider.mjs')

const request = {
  model: 'claude-haiku-4-5-20251001',
  messages: [
    { role: 'system', content: 'Use only the supplied text.' },
    { role: 'user', content: '{"title":"Example"}' },
  ],
  max_completion_tokens: 100,
  response_format: {
    type: 'json_schema',
    json_schema: {
      name: 'result',
      strict: true,
      schema: { type: 'object', properties: { title: { type: 'string' } },
        required: ['title'], additionalProperties: false },
    },
  },
}

test('Claude isteğini kendi API biçimine çevirir', async () => {
  const original = globalThis.fetch
  let observed
  globalThis.fetch = async (url, options) => {
    observed = { url, ...options, body: JSON.parse(options.body) }
    return new Response(JSON.stringify({
      stop_reason: 'end_turn', content: [{ type: 'text', text: '{"title":"Örnek"}' }],
    }))
  }
  try {
    const result = await new LlmClient({ maxRetries: 0 }).chat(request)
    assert.equal(observed.url, 'https://api.anthropic.com/v1/messages')
    assert.equal(observed.headers['x-api-key'], 'test-key')
    assert.equal(observed.headers['anthropic-version'], '2026-10-21')
    assert.equal(observed.body.system, 'Use only the supplied text.')
    assert.deepEqual(observed.body.messages, [request.messages[1]])
    assert.equal(observed.body.max_tokens, 100)
    assert.deepEqual(observed.body.output_config.format.schema, request.response_format.json_schema.schema)
    assert.deepEqual(JSON.parse(messageText(result)), { title: 'Örnek' })
  } finally {
    globalThis.fetch = original
  }
})

test('Claude eksik yanıtı başarı olarak döndürmez', async () => {
  const original = globalThis.fetch
  globalThis.fetch = async () => new Response(JSON.stringify({
    stop_reason: 'max_tokens', content: [{ type: 'text', text: '{"title":"incomplete"}' }],
  }))
  try {
    await assert.rejects(new LlmClient({ maxRetries: 0 }).chat(request), /tamamlanmadı/)
  } finally {
    globalThis.fetch = original
  }
})

test('Claude kota hatasını ölümcül olarak bildirir', async () => {
  const original = globalThis.fetch
  globalThis.fetch = async () => new Response('credit balance too low', { status: 400 })
  try {
    await assert.rejects(new LlmClient({ maxRetries: 0 }).chat(request),
      (error) => error.fatal && error.status === 400)
  } finally {
    globalThis.fetch = original
  }
})
