const MAX_UPLOAD_BYTES = 2 * 1024 * 1024 * 1024
const VIDEO_EXTENSIONS = new Set(['mp4', 'mov', 'mkv', 'webm', 'avi', 'm4v'])

const STAGE_ORDER = [
  { id: 'queued', label: 'Queued', title: 'Preparing local analysis' },
  { id: 'probing', label: 'Inspect video', title: 'Reading video structure' },
  { id: 'detecting-scenes', label: 'Detect shots', title: 'Finding cuts and shot boundaries' },
  { id: 'analyzing-shots', label: 'Build Shot DNA', title: 'Measuring Shot DNA and Motion DNA' },
  { id: 'summarizing', label: 'Build Video DNA', title: 'Summarizing rhythm, motion and palette' },
  { id: 'finalizing', label: 'Prepare results', title: 'Preparing creator-ready results' },
  { id: 'completed', label: 'Complete', title: 'Analysis complete' },
]

function clamp01(value) {
  const number = Number(value)
  if (!Number.isFinite(number)) return 0
  return Math.min(1, Math.max(0, number))
}

export function validateVideoFile(file) {
  if (!file) return 'Choose a video file first.'
  const name = String(file.name || '')
  const type = String(file.type || '')
  const extension = name.includes('.') ? name.split('.').pop().toLowerCase() : ''
  const isVideo = type.startsWith('video/') || VIDEO_EXTENSIONS.has(extension)
  if (!isVideo) return 'FrameLens needs a video file, not a document or image.'
  if (Number(file.size) > MAX_UPLOAD_BYTES) return 'Video exceeds the 2 GiB local upload limit.'
  return null
}

export function processingModel(status = {}) {
  const stageId = STAGE_ORDER.some((stage) => stage.id === status.stage) ? status.stage : 'queued'
  const activeIndex = STAGE_ORDER.findIndex((stage) => stage.id === stageId)
  const progress = stageId === 'completed' ? 1 : clamp01(status.progress)
  const current = STAGE_ORDER[activeIndex]
  return {
    percent: Math.round(progress * 100),
    title: current.title,
    stages: STAGE_ORDER.filter((stage) => stage.id !== 'completed').map((stage, index) => ({
      ...stage,
      state: index < activeIndex ? 'done' : index === activeIndex ? 'active' : 'pending',
    })),
  }
}

export function isTerminalStatus(status) {
  return status === 'completed' || status === 'failed'
}
