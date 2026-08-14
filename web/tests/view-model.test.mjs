import test from 'node:test'
import assert from 'node:assert/strict'

import {
  buildOverviewMetrics,
  filterShots,
  motionCoverage,
  motionEntries,
  representativeShots,
  rhythmBars,
  sortedShots,
  shotMotionLabel,
} from '../assets/lib/view-model.js'

const analysis = {
  metadata: { duration_seconds: 12, width: 1920, height: 1080, fps: 24 },
  summary: {
    shot_count: 4,
    average_shot_duration: 3,
    median_shot_duration: 2.8,
    shortest_shot_duration: 1.2,
    longest_shot_duration: 5,
    average_motion_intensity: 7.45,
    camera_motion_distribution: { static: 1, 'pan-right': 2, 'mixed/uncertain': 1 },
    dominant_palette: ['#111111', '#eeeeee'],
    rhythm: [1, 2, 4, 2],
  },
  shots: [
    { index: 2, timing: { start_seconds: 6, end_seconds: 9, duration_seconds: 3 }, motion: null },
    { index: 0, timing: { start_seconds: 0, end_seconds: 2, duration_seconds: 2 }, motion: { label: 'static', confidence: 0.8 } },
    { index: 3, timing: { start_seconds: 9, end_seconds: 12, duration_seconds: 3 }, motion: { label: 'pan-right', confidence: 0.9 } },
    { index: 1, timing: { start_seconds: 2, end_seconds: 6, duration_seconds: 4 }, motion: { label: 'pan-right', confidence: 0.7 } },
  ],
}

test('overview metrics expose useful creator-level summary', () => {
  const metrics = buildOverviewMetrics(analysis)
  assert.deepEqual(metrics.map((metric) => metric.label), ['Shots', 'Avg cut', 'Median cut', 'Motion', 'Motion coverage', 'Frame rate'])
  assert.equal(metrics[0].value, '4')
  assert.equal(metrics[3].value, '7.5')
  assert.equal(metrics[4].value, '75%')
})

test('shots are sorted chronologically and null motion is honest', () => {
  assert.deepEqual(sortedShots(analysis.shots).map((shot) => shot.index), [0, 1, 2, 3])
  assert.equal(shotMotionLabel(analysis.shots[0]), 'unavailable')
})

test('motion distribution is sorted by frequency and omits uncertain labels', () => {
  assert.deepEqual(motionEntries(analysis.summary), [['pan-right', 2], ['static', 1]])
})

test('rhythm bars normalize relative shot duration', () => {
  assert.deepEqual(rhythmBars([1, 2, 4]).map((item) => item.height), [25, 50, 100])
})

test('representativeShots chooses at most six spread across timeline', () => {
  const shots = Array.from({ length: 12 }, (_, index) => ({ index }))
  const selected = representativeShots(shots, 6)
  assert.equal(selected.length, 6)
  assert.equal(selected[0].index, 0)
  assert.equal(selected.at(-1).index, 11)
})


test('motion coverage reports the confident share of the timeline', () => {
  assert.equal(motionCoverage(analysis.shots), 75)
  assert.equal(motionCoverage([]), 0)
})

test('shot filters keep long analyses navigable', () => {
  const shots = [
    ...analysis.shots,
    { index: 4, timing: { start_seconds: 13 }, motion: { label: 'mixed/uncertain', confidence: 0.1 }, warnings: ['low texture'] },
    { index: 5, timing: { start_seconds: 14 }, motion: { label: 'pan-left', confidence: 0.3 } },
  ]
  assert.deepEqual(filterShots(shots, 'moving').map((shot) => shot.index), [1, 3])
  assert.deepEqual(filterShots(shots, 'static').map((shot) => shot.index), [0])
  assert.deepEqual(filterShots(shots, 'uncertain').map((shot) => shot.index), [2, 4, 5])
  assert.deepEqual(filterShots(shots, 'notes').map((shot) => shot.index), [4])
})
