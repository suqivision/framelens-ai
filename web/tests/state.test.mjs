import test from 'node:test'
import assert from 'node:assert/strict'

import { processingModel, validateVideoFile } from '../assets/lib/state.js'

test('validateVideoFile accepts common video extensions even with generic MIME', () => {
  assert.equal(validateVideoFile({ name: 'reference.mkv', type: '', size: 1024 }), null)
  assert.equal(validateVideoFile({ name: 'clip.mp4', type: 'video/mp4', size: 1024 }), null)
})

test('validateVideoFile rejects obvious non-video and oversized files', () => {
  assert.match(validateVideoFile({ name: 'notes.txt', type: 'text/plain', size: 100 }), /video/i)
  assert.match(validateVideoFile({ name: 'huge.mp4', type: 'video/mp4', size: 2 * 1024 ** 3 + 1 }), /2 GiB/i)
})

test('processingModel maps backend progress to visible stage states', () => {
  const model = processingModel({ stage: 'analyzing-shots', progress: 0.64 })
  assert.equal(model.percent, 64)
  assert.match(model.title, /Shot DNA/i)
  assert.equal(model.stages.find((stage) => stage.id === 'analyzing-shots').state, 'active')
  assert.equal(model.stages.find((stage) => stage.id === 'probing').state, 'done')
})

test('processingModel clamps bad progress values', () => {
  assert.equal(processingModel({ stage: 'queued', progress: -2 }).percent, 0)
  assert.equal(processingModel({ stage: 'completed', progress: 8 }).percent, 100)
})
