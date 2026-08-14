import { artifactUrl, blueprintExportUrl, jsonExportUrl, markdownExportUrl } from './api.js'
import { formatDuration, formatNumber, formatResolution, formatTimecode } from './format.js'
import { renderUniversalPrompt } from './prompt.js'
import { buildOverviewMetrics, filterShots, motionCoverage, motionEntries, representativeShots, rhythmBars, shotMotionLabel, sortedShots } from './view-model.js'

const $ = (id) => document.getElementById(id)

function element(tag, className, text) {
  const node = document.createElement(tag)
  if (className) node.className = className
  if (text !== undefined && text !== null) node.textContent = String(text)
  return node
}

function imageOrPlaceholder(jobId, path, className, alt) {
  if (!path) return element('div', `${className} empty-frame`, 'No frame')
  const img = element('img', className)
  img.src = artifactUrl(jobId, path)
  img.alt = alt
  img.loading = 'lazy'
  img.decoding = 'async'
  return img
}

function renderOverview(analysis) {
  const root = $('overview-grid')
  root.replaceChildren(...buildOverviewMetrics(analysis).map((metric) => {
    const card = element('div', 'metric-card')
    const label = element('small', '', metric.label)
    const value = element('strong', metric.accent ? 'accent' : '', metric.value)
    card.append(label, value)
    if (metric.hint) card.append(element('small', '', metric.hint))
    return card
  }))

  const rhythm = $('rhythm-strip')
  rhythm.replaceChildren(...rhythmBars(analysis.summary?.rhythm || []).map((item) => {
    const bar = element('div', 'rhythm-bar')
    bar.style.height = `${Math.max(4, item.height)}%`
    bar.title = `Shot ${item.index + 1}: ${formatDuration(item.value)}`
    return bar
  }))

  const motions = motionEntries(analysis.summary)
  const max = Math.max(1, ...motions.map(([, count]) => Number(count)))
  $('motion-distribution').replaceChildren(...motions.map(([label, count]) => {
    const row = element('div', 'motion-row')
    row.append(element('span', '', label))
    const track = element('div', 'motion-bar-track')
    const bar = element('div', 'motion-bar')
    bar.style.width = `${(Number(count) / max) * 100}%`
    track.append(bar)
    row.append(track, element('span', '', count))
    return row
  }))
  if (!motions.length) $('motion-distribution').append(element('p', 'muted', 'No confident motion labels yet.'))

  const palette = analysis.summary?.dominant_palette || []
  $('palette-strip').replaceChildren(...palette.slice(0, 5).map((color) => {
    const swatch = element('div', 'palette-swatch')
    swatch.style.background = color
    swatch.append(element('span', '', color))
    return swatch
  }))
  if (!palette.length) $('palette-strip').append(element('div', 'palette-swatch', 'Palette unavailable'))
}

function renderShotCard(jobId, shot, selected, onSelect) {
  const button = element('button', `shot-card${selected ? ' selected' : ''}`)
  button.type = 'button'
  button.dataset.shotIndex = String(shot.index)
  button.append(imageOrPlaceholder(jobId, shot.keyframes?.hero, 'shot-thumb', `Shot ${shot.index + 1} hero frame`))
  const body = element('div', 'shot-card-body')
  const top = element('div', 'shot-card-top')
  top.append(
    element('span', '', `SHOT ${String(shot.index + 1).padStart(2, '0')}`),
    element('span', '', formatDuration(shot.timing?.duration_seconds)),
  )
  const motion = element('div', 'shot-motion')
  motion.append(
    element('span', 'motion-pill', shotMotionLabel(shot)),
    element('span', 'muted', `${formatTimecode(shot.timing?.start_seconds)} → ${formatTimecode(shot.timing?.end_seconds)}`),
  )
  body.append(top, motion)
  button.append(body)
  button.addEventListener('click', () => onSelect(shot.index))
  return button
}

function metric(label, value) {
  const node = element('div', 'inspector-metric')
  node.append(element('small', '', label), element('strong', '', value))
  return node
}

async function copyText(text, button) {
  try {
    await navigator.clipboard.writeText(text)
    const original = button.textContent
    button.textContent = 'Copied'
    setTimeout(() => { button.textContent = original }, 1200)
  } catch {
    button.textContent = 'Copy failed'
  }
}

function renderInspector(jobId, shot) {
  const root = $('shot-inspector')
  root.replaceChildren()
  if (!shot) {
    root.append(element('p', 'muted', 'Select a shot to inspect its DNA.'))
    return
  }

  root.append(imageOrPlaceholder(jobId, shot.keyframes?.hero, 'inspector-hero', `Shot ${shot.index + 1} hero frame`))
  const frames = element('div', 'frame-grid')
  for (const [name, path] of [['start', shot.keyframes?.start], ['middle', shot.keyframes?.middle], ['end', shot.keyframes?.end]]) {
    frames.append(imageOrPlaceholder(jobId, path, '', `${name} frame`))
  }
  root.append(frames)

  const title = element('div', 'inspector-title')
  title.append(element('h3', '', `Shot ${shot.index + 1}`), element('span', 'motion-pill', shotMotionLabel(shot)))
  root.append(title)

  const grid = element('div', 'inspector-grid')
  grid.append(
    metric('Time', `${formatTimecode(shot.timing?.start_seconds)} – ${formatTimecode(shot.timing?.end_seconds)}`),
    metric('Duration', formatDuration(shot.timing?.duration_seconds)),
    metric('Motion confidence', shot.motion ? `${Math.round((shot.motion.confidence || 0) * 100)}%` : '—'),
    metric('Global motion', formatNumber(shot.motion?.global_intensity, 1)),
    metric('Residual motion', formatNumber(shot.motion?.residual_intensity, 1)),
    metric('Brightness', formatNumber(shot.image_metrics?.brightness, 1)),
    metric('Contrast', formatNumber(shot.image_metrics?.contrast, 1)),
    metric('Saturation', formatNumber(shot.image_metrics?.saturation, 1)),
  )
  root.append(grid)

  const palette = shot.image_metrics?.palette || []
  if (palette.length) {
    const paletteNode = element('div', 'shot-palette')
    for (const color of palette.slice(0, 5)) {
      const swatch = element('span', 'shot-palette-swatch')
      swatch.style.background = color
      swatch.title = color
      paletteNode.append(swatch)
    }
    root.append(paletteNode)
  }

  const prompt = renderUniversalPrompt(shot.prompt_fields)
  const box = element('div', 'prompt-box')
  box.append(element('p', '', prompt || 'No deterministic prompt fields are available for this shot yet.'))
  if (prompt) {
    const actions = element('div', 'prompt-actions')
    const copy = element('button', 'ghost-button', 'Copy prompt')
    copy.type = 'button'
    copy.addEventListener('click', () => copyText(prompt, copy))
    actions.append(copy)
    box.append(actions)
  }
  root.append(box)

  if (shot.warnings?.length) {
    const warnings = element('div', 'warning-list')
    warnings.append(element('small', '', 'Analysis notes'))
    for (const warning of shot.warnings) warnings.append(element('p', '', warning))
    root.append(warnings)
  }
}

function renderDnaPreview(jobId, analysis) {
  const preview = $('dna-card-preview')
  preview.replaceChildren()
  const card = element('div', 'dna-preview-card')
  const header = element('div', 'dna-preview-head')
  const copy = element('div')
  copy.append(element('small', '', 'FRAMELENS / VIDEO DNA'), element('h4', '', analysis.source_name))
  header.append(copy, element('strong', '', `${analysis.summary?.shot_count ?? analysis.shots?.length ?? 0} SHOTS`))
  card.append(header)
  const frames = element('div', 'dna-preview-frames')
  for (const shot of representativeShots(analysis.shots, 6)) {
    frames.append(imageOrPlaceholder(jobId, shot.keyframes?.hero, '', `Representative shot ${shot.index + 1}`))
  }
  card.append(frames)
  const footer = element('div', 'dna-preview-footer')
  footer.append(
    element('span', '', `AVG CUT ${formatDuration(analysis.summary?.average_shot_duration)}`),
    element('span', '', `MOTION ${formatNumber(analysis.summary?.average_motion_intensity, 1)}`),
    element('span', '', `COVERAGE ${motionCoverage(analysis.shots || [])}%`),
    element('span', '', formatResolution(analysis.metadata)),
  )
  card.append(footer)
  preview.append(card)
}

export function renderResultsPage(jobId, analysis) {
  $('result-title').textContent = analysis.source_name || 'FrameLens analysis'
  $('result-meta').textContent = `${formatDuration(analysis.metadata?.duration_seconds)} · ${formatResolution(analysis.metadata)} · ${analysis.summary?.shot_count ?? analysis.shots?.length ?? 0} shots`
  $('json-export').href = jsonExportUrl(jobId)
  $('markdown-export').href = markdownExportUrl(jobId)
  $('blueprint-export').href = blueprintExportUrl(jobId)

  renderOverview(analysis)
  renderDnaPreview(jobId, analysis)

  const shots = sortedShots(analysis.shots)
  const filterRoot = $('shot-filters')
  const filters = [
    ['all', 'All'],
    ['moving', 'Moving'],
    ['static', 'Static'],
    ['uncertain', 'Uncertain'],
    ['notes', 'Notes'],
  ]
  let filterMode = 'all'
  let selectedIndex = shots[0]?.index ?? null

  const draw = () => {
    const visibleShots = filterShots(shots, filterMode)
    if (!visibleShots.some((shot) => shot.index === selectedIndex)) {
      selectedIndex = visibleShots[0]?.index ?? null
    }

    filterRoot.replaceChildren(...filters.map(([mode, label]) => {
      const button = element('button', `filter-chip${mode === filterMode ? ' active' : ''}`, label)
      button.type = 'button'
      button.setAttribute('aria-pressed', mode === filterMode ? 'true' : 'false')
      button.addEventListener('click', () => {
        filterMode = mode
        draw()
      })
      return button
    }))

    $('shot-count-badge').textContent = visibleShots.length === shots.length
      ? `${shots.length} SHOTS`
      : `${visibleShots.length} / ${shots.length} SHOTS`

    const list = $('shot-list')
    if (!visibleShots.length) {
      list.replaceChildren(element('div', 'empty-filter', 'No shots match this filter.'))
    } else {
      list.replaceChildren(...visibleShots.map((shot) => renderShotCard(jobId, shot, shot.index === selectedIndex, (index) => {
        selectedIndex = index
        draw()
      })))
    }
    renderInspector(jobId, shots.find((shot) => shot.index === selectedIndex))
  }
  draw()
}
