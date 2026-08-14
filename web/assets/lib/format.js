export function formatTimecode(seconds) {
  const value = Number.isFinite(Number(seconds)) ? Math.max(0, Number(seconds)) : 0
  const minutes = Math.floor(value / 60)
  const remaining = value - minutes * 60
  const wholeSeconds = Math.floor(remaining)
  const milliseconds = Math.round((remaining - wholeSeconds) * 1000)
  const normalizedMs = milliseconds === 1000 ? 0 : milliseconds
  const normalizedSeconds = milliseconds === 1000 ? wholeSeconds + 1 : wholeSeconds
  const carryMinutes = normalizedSeconds >= 60 ? minutes + 1 : minutes
  const displaySeconds = normalizedSeconds >= 60 ? 0 : normalizedSeconds
  return `${String(carryMinutes).padStart(2, '0')}:${String(displaySeconds).padStart(2, '0')}.${String(normalizedMs).padStart(3, '0')}`
}

export function formatDuration(seconds) {
  const value = Number(seconds)
  if (!Number.isFinite(value)) return '—'
  if (value >= 60) return `${(value / 60).toFixed(value >= 600 ? 0 : 1)}m`
  return `${value.toFixed(value >= 10 ? 1 : 2)}s`
}

export function formatNumber(value, digits = 1) {
  if (value === null || value === undefined || value === '') return '—'
  const number = Number(value)
  return Number.isFinite(number) ? number.toFixed(digits) : '—'
}

export function formatResolution(metadata) {
  if (!metadata || !metadata.width || !metadata.height) return '—'
  return `${metadata.width}×${metadata.height}`
}

export function clamp01(value) {
  const number = Number(value)
  if (!Number.isFinite(number)) return 0
  return Math.min(1, Math.max(0, number))
}
