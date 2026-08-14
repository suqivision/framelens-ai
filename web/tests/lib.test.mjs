import test from 'node:test'
import assert from 'node:assert/strict'

import { artifactUrl, blueprintExportUrl, createAnalysis, deleteAnalysis, getAnalysisStatus } from '../assets/lib/api.js'
import { formatDuration, formatNumber, formatTimecode } from '../assets/lib/format.js'
import { renderUniversalPrompt } from '../assets/lib/prompt.js'

test('artifactUrl encodes job id and each artifact path segment', () => {
  assert.equal(
    artifactUrl('job 1', 'shots/000/hero image.jpg'),
    '/api/analysis/job%201/artifacts/shots/000/hero%20image.jpg',
  )
})

test('formatters produce creator-friendly labels', () => {
  assert.equal(formatTimecode(83.456), '01:23.456')
  assert.equal(formatDuration(3.58), '3.58s')
  assert.equal(formatNumber(null, 1), '—')
  assert.equal(formatNumber(7.126, 1), '7.1')
})

test('renderUniversalPrompt omits missing fields', () => {
  const prompt = renderUniversalPrompt({
    subject: null,
    camera_motion: 'pan-right',
    palette: '#112233, #445566',
    timing: '2.4-second shot',
    lighting: null,
  })
  assert.equal(
    prompt,
    'camera movement: pan-right, palette: #112233, #445566, timing: 2.4-second shot',
  )
  assert.doesNotMatch(prompt, /lighting/)
})

test('createAnalysis posts multipart form and returns job id', async () => {
  const original = globalThis.fetch
  let captured
  globalThis.fetch = async (url, init) => {
    captured = { url, init }
    return new Response(JSON.stringify({ job_id: 'abc' }), {
      status: 202,
      headers: { 'content-type': 'application/json' },
    })
  }
  try {
    const file = new File(['video'], 'clip.mp4', { type: 'video/mp4' })
    const response = await createAnalysis(file)
    assert.equal(response.job_id, 'abc')
    assert.equal(captured.url, '/api/analysis')
    assert.equal(captured.init.method, 'POST')
    assert.ok(captured.init.body instanceof FormData)
  } finally {
    globalThis.fetch = original
  }
})

test('API error detail becomes a useful Error message', async () => {
  const original = globalThis.fetch
  globalThis.fetch = async () => new Response(JSON.stringify({ detail: 'Analysis job not found' }), {
    status: 404,
    headers: { 'content-type': 'application/json' },
  })
  try {
    await assert.rejects(() => getAnalysisStatus('missing'), /Analysis job not found/)
  } finally {
    globalThis.fetch = original
  }
})


test('blueprint export URL and cleanup request use the job id safely', async () => {
  assert.equal(blueprintExportUrl('job 1'), '/api/analysis/job%201/export/blueprint')
  const original = globalThis.fetch
  let captured
  globalThis.fetch = async (url, init) => {
    captured = { url, init }
    return new Response(null, { status: 204 })
  }
  try {
    await deleteAnalysis('job 1')
    assert.equal(captured.url, '/api/analysis/job%201')
    assert.equal(captured.init.method, 'DELETE')
  } finally {
    globalThis.fetch = original
  }
})

test('FastAPI validation arrays become readable API errors', async () => {
  const original = globalThis.fetch
  globalThis.fetch = async () => new Response(JSON.stringify({
    detail: [{ loc: ['body', 'file'], msg: 'Field required', type: 'missing' }],
  }), {
    status: 422,
    headers: { 'content-type': 'application/json' },
  })
  try {
    await assert.rejects(() => getAnalysisStatus('bad'), /Field required/)
  } finally {
    globalThis.fetch = original
  }
})
