import { artifactUrl } from './api.js'
import { formatDuration, formatNumber, formatResolution } from './format.js'
import { motionCoverage, motionEntries, representativeShots, rhythmBars } from './view-model.js'

export function buildDnaCardModel(analysis = {}) {
  const summary = analysis.summary || {}
  return {
    title: analysis.source_name || 'FrameLens analysis',
    shotCount: summary.shot_count ?? analysis.shots?.length ?? 0,
    duration: analysis.metadata?.duration_seconds ?? 0,
    resolution: formatResolution(analysis.metadata),
    averageCut: summary.average_shot_duration,
    motionIntensity: summary.average_motion_intensity,
    motionCoverage: motionCoverage(analysis.shots || []),
    shots: representativeShots(analysis.shots || [], 6),
    palette: (summary.dominant_palette || []).slice(0, 5),
    motion: motionEntries(summary).slice(0, 4),
    rhythm: rhythmBars(summary.rhythm || []),
  }
}

function loadImage(url) {
  return new Promise((resolve) => {
    const image = new Image()
    image.onload = () => resolve(image)
    image.onerror = () => resolve(null)
    image.src = url
  })
}

function drawCover(ctx, image, x, y, width, height) {
  if (!image) {
    ctx.fillStyle = '#151b23'
    ctx.fillRect(x, y, width, height)
    ctx.fillStyle = '#697584'
    ctx.font = '18px ui-monospace, monospace'
    ctx.fillText('FRAME UNAVAILABLE', x + 22, y + height / 2)
    return
  }
  const scale = Math.max(width / image.naturalWidth, height / image.naturalHeight)
  const sourceWidth = width / scale
  const sourceHeight = height / scale
  const sourceX = (image.naturalWidth - sourceWidth) / 2
  const sourceY = (image.naturalHeight - sourceHeight) / 2
  ctx.drawImage(image, sourceX, sourceY, sourceWidth, sourceHeight, x, y, width, height)
}

function truncate(ctx, text, maxWidth) {
  const value = String(text)
  if (ctx.measureText(value).width <= maxWidth) return value
  let output = value
  while (output.length > 4 && ctx.measureText(`${output}…`).width > maxWidth) output = output.slice(0, -1)
  return `${output}…`
}

export async function renderDnaCardCanvas(canvas, jobId, analysis) {
  const model = buildDnaCardModel(analysis)
  const ctx = canvas.getContext('2d')
  if (!ctx) throw new Error('Canvas is not available in this browser.')

  const width = canvas.width
  const height = canvas.height
  ctx.clearRect(0, 0, width, height)
  ctx.fillStyle = '#090b0f'
  ctx.fillRect(0, 0, width, height)

  ctx.fillStyle = '#55d9ff'
  ctx.font = '700 21px ui-monospace, SFMono-Regular, Menlo, monospace'
  ctx.fillText('FRAMELENS / VIDEO DNA', 72, 74)

  ctx.fillStyle = '#f5f7fa'
  ctx.font = '650 48px Inter, Arial, sans-serif'
  ctx.fillText(truncate(ctx, model.title, 1050), 72, 132)

  ctx.fillStyle = '#8f9baa'
  ctx.font = '600 20px ui-monospace, SFMono-Regular, Menlo, monospace'
  const headline = `${model.shotCount} SHOTS   ·   ${formatDuration(model.duration)}   ·   ${model.resolution}   ·   AVG CUT ${formatDuration(model.averageCut)}   ·   MOTION ${formatNumber(model.motionIntensity, 1)}   ·   COVERAGE ${model.motionCoverage}%`
  ctx.fillText(headline, 72, 172)

  const frameGap = 12
  const frameWidth = (width - 144 - frameGap * 2) / 3
  const frameHeight = 235
  const frameTop = 220
  const imagePromises = model.shots.map((shot) => shot.keyframes?.hero ? loadImage(artifactUrl(jobId, shot.keyframes.hero)) : Promise.resolve(null))
  const images = await Promise.all(imagePromises)

  for (let index = 0; index < 6; index += 1) {
    const row = Math.floor(index / 3)
    const col = index % 3
    const x = 72 + col * (frameWidth + frameGap)
    const y = frameTop + row * (frameHeight + frameGap)
    drawCover(ctx, images[index] || null, x, y, frameWidth, frameHeight)
    const shot = model.shots[index]
    if (shot) {
      ctx.fillStyle = 'rgba(9,11,15,.74)'
      ctx.fillRect(x, y + frameHeight - 38, frameWidth, 38)
      ctx.fillStyle = '#f5f7fa'
      ctx.font = '600 17px ui-monospace, monospace'
      ctx.fillText(`SHOT ${String(shot.index + 1).padStart(2, '0')}`, x + 14, y + frameHeight - 14)
    }
  }

  const footerY = 726
  ctx.fillStyle = '#141a22'
  ctx.fillRect(72, footerY, width - 144, 188)

  ctx.fillStyle = '#8f9baa'
  ctx.font = '700 16px ui-monospace, monospace'
  ctx.fillText('RHYTHM', 96, footerY + 34)
  const rhythmWidth = 620
  const rhythmHeight = 92
  const rhythm = model.rhythm.slice(0, 60)
  const barGap = 4
  const barWidth = rhythm.length ? Math.max(3, (rhythmWidth - barGap * (rhythm.length - 1)) / rhythm.length) : 0
  rhythm.forEach((item, index) => {
    const barHeight = Math.max(4, (item.height / 100) * rhythmHeight)
    ctx.fillStyle = index % 5 === 0 ? '#55d9ff' : '#42505e'
    ctx.fillRect(96 + index * (barWidth + barGap), footerY + 154 - barHeight, barWidth, barHeight)
  })

  ctx.fillStyle = '#8f9baa'
  ctx.fillText('PALETTE', 790, footerY + 34)
  const palette = model.palette.length ? model.palette : ['#202833']
  const swatchWidth = 330 / palette.length
  palette.forEach((color, index) => {
    ctx.fillStyle = color
    ctx.fillRect(790 + index * swatchWidth, footerY + 56, swatchWidth, 54)
  })

  ctx.fillStyle = '#8f9baa'
  ctx.fillText('MOTION', 1160, footerY + 34)
  ctx.font = '600 18px ui-monospace, monospace'
  model.motion.slice(0, 4).forEach(([label, count], index) => {
    ctx.fillStyle = index === 0 ? '#ffbf66' : '#aab4bf'
    ctx.fillText(`${label}  ${count}`, 1160, footerY + 66 + index * 29)
  })
  if (!model.motion.length) {
    ctx.fillStyle = '#697584'
    ctx.fillText('unavailable', 1160, footerY + 66)
  }

  ctx.fillStyle = '#596473'
  ctx.font = '500 15px ui-monospace, monospace'
  ctx.fillText('Generated locally · FrameLens AI', 72, 958)
  return canvas
}

export async function downloadDnaCard(canvas, jobId, analysis) {
  await renderDnaCardCanvas(canvas, jobId, analysis)
  const blob = await new Promise((resolve, reject) => {
    canvas.toBlob((value) => value ? resolve(value) : reject(new Error('PNG export failed.')), 'image/png')
  })
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  const stem = String(analysis.source_name || 'framelens').replace(/\.[^.]+$/, '').replace(/[^a-zA-Z0-9_-]+/g, '-') || 'framelens'
  link.href = url
  link.download = `${stem}-video-dna.png`
  document.body.append(link)
  link.click()
  link.remove()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}
