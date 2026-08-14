import { formatDuration, formatNumber } from './format.js'

export function sortedShots(shots = []) {
  return [...shots].sort((a, b) => (a?.timing?.start_seconds ?? a?.index ?? 0) - (b?.timing?.start_seconds ?? b?.index ?? 0))
}

export function shotMotionLabel(shot) {
  return shot?.motion?.label || 'unavailable'
}

export function buildOverviewMetrics(analysis = {}) {
  const summary = analysis.summary || {}
  const metadata = analysis.metadata || {}
  return [
    { label: 'Shots', value: String(summary.shot_count ?? analysis.shots?.length ?? 0), accent: true },
    { label: 'Avg cut', value: formatDuration(summary.average_shot_duration) },
    { label: 'Median cut', value: formatDuration(summary.median_shot_duration) },
    { label: 'Motion', value: formatNumber(summary.average_motion_intensity, 1), hint: 'avg intensity' },
    { label: 'Motion coverage', value: `${motionCoverage(analysis.shots || [])}%`, hint: 'confident labels' },
    { label: 'Frame rate', value: metadata.fps == null ? '—' : `${formatNumber(metadata.fps, metadata.fps % 1 ? 2 : 0)} fps` },
  ]
}

export function motionEntries(summary = {}) {
  return Object.entries(summary.camera_motion_distribution || {})
    .filter(([label, count]) => label !== 'mixed/uncertain' && Number(count) > 0)
    .sort((a, b) => Number(b[1]) - Number(a[1]) || String(a[0]).localeCompare(String(b[0])))
}

export function rhythmBars(rhythm = []) {
  const values = rhythm.map(Number).filter(Number.isFinite).map((value) => Math.max(0, value))
  const max = Math.max(0, ...values)
  return values.map((value, index) => ({ index, value, height: max > 0 ? Math.round((value / max) * 100) : 0 }))
}

export function representativeShots(shots = [], limit = 6) {
  const ordered = sortedShots(shots)
  const count = Math.max(0, Math.floor(limit))
  if (!count || !ordered.length) return []
  if (ordered.length <= count) return ordered
  if (count === 1) return [ordered[Math.floor((ordered.length - 1) / 2)]]
  const indices = new Set()
  for (let i = 0; i < count; i += 1) {
    indices.add(Math.round((i * (ordered.length - 1)) / (count - 1)))
  }
  return [...indices].sort((a, b) => a - b).map((index) => ordered[index])
}

export function motionCoverage(shots = [], minConfidence = 0.5) {
  if (!shots.length) return 0
  const confident = shots.filter((shot) => {
    const motion = shot?.motion
    return motion && motion.label !== 'mixed/uncertain' && Number(motion.confidence) >= minConfidence
  }).length
  return Math.round((confident / shots.length) * 100)
}

export function filterShots(shots = [], mode = 'all', minConfidence = 0.5) {
  const ordered = sortedShots(shots)
  const isConfident = (shot) => {
    const motion = shot?.motion
    return motion && motion.label !== 'mixed/uncertain' && Number(motion.confidence) >= minConfidence
  }
  if (mode === 'moving') {
    return ordered.filter((shot) => isConfident(shot) && shot.motion.label !== 'static')
  }
  if (mode === 'static') return ordered.filter((shot) => isConfident(shot) && shot.motion.label === 'static')
  if (mode === 'uncertain') return ordered.filter((shot) => !isConfident(shot))
  if (mode === 'notes') return ordered.filter((shot) => (shot?.warnings || []).length > 0)
  return ordered
}
