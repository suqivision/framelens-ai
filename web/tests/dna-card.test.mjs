import test from 'node:test'
import assert from 'node:assert/strict'

import { buildDnaCardModel } from '../assets/lib/dna-card.js'

test('buildDnaCardModel keeps the share card compact and honest', () => {
  const analysis = {
    source_name: 'reference.mp4',
    metadata: { duration_seconds: 42.2, width: 1920, height: 1080, fps: 24 },
    summary: {
      shot_count: 10,
      average_shot_duration: 4.22,
      average_motion_intensity: 8.3,
      camera_motion_distribution: { static: 2, 'pan-right': 5, 'mixed/uncertain': 3 },
      dominant_palette: ['#111111', '#222222', '#333333', '#444444', '#555555', '#666666'],
      rhythm: [1,2,3,4,5,4,3,2,1,2],
    },
    shots: Array.from({ length: 10 }, (_, index) => ({
      index,
      keyframes: { hero: `shots/${index}/hero.jpg` },
      timing: { start_seconds: index * 4 },
      motion: index < 7 ? { label: index === 6 ? 'mixed/uncertain' : 'pan-right', confidence: 0.8 } : null,
    })),
  }

  const model = buildDnaCardModel(analysis)

  assert.equal(model.title, 'reference.mp4')
  assert.equal(model.shots.length, 6)
  assert.equal(model.palette.length, 5)
  assert.deepEqual(model.motion.slice(0, 2), [['pan-right', 5], ['mixed/uncertain', 3]])
  assert.equal(model.shotCount, 10)
  assert.equal(model.motionCoverage, 60)
})
