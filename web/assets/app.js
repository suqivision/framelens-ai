import { createAnalysis, deleteAnalysis, getAnalysisResult, getAnalysisStatus } from './lib/api.js'
import { processingModel, validateVideoFile } from './lib/state.js'
import { renderResultsPage } from './lib/view.js'
import { downloadDnaCard } from './lib/dna-card.js'

const $ = (id) => document.getElementById(id)
const landing = $('landing')
const processing = $('processing')
const results = $('results')
const errorPanel = $('error-panel')
const uploadZone = $('upload-zone')
const fileInput = $('file-input')
const chooseFile = $('choose-file')
const progressFill = $('progress-fill')
const progressPercent = $('progress-percent')
const processingTitle = $('processing-title')
const processingFile = $('processing-file')
const stageList = $('stage-list')
const errorMessage = $('error-message')

let activeJobId = null
let pollToken = 0
let currentResult = null

function showOnly(section) {
  for (const item of [landing, processing, results, errorPanel]) item.classList.toggle('hidden', item !== section)
}

function renderProcessing(status, fileName = '') {
  const model = processingModel(status)
  progressPercent.textContent = `${model.percent}%`
  progressFill.style.width = `${model.percent}%`
  processingTitle.textContent = model.title
  processingFile.textContent = fileName ? `Working locally on ${fileName}` : ''
  stageList.replaceChildren(...model.stages.map((stage) => {
    const li = document.createElement('li')
    li.className = stage.state
    const label = document.createElement('span')
    label.textContent = stage.label
    const state = document.createElement('small')
    state.textContent = stage.state === 'active' ? 'working' : stage.state === 'done' ? 'done' : ''
    li.append(label, state)
    return li
  }))
}

function showError(error) {
  pollToken += 1
  const message = error instanceof Error ? error.message : String(error)
  errorMessage.textContent = message
  showOnly(errorPanel)
}

function resetApp() {
  pollToken += 1
  const jobToDelete = activeJobId
  activeJobId = null
  currentResult = null
  fileInput.value = ''
  uploadZone.classList.remove('dragging')
  showOnly(landing)
  if (jobToDelete) deleteAnalysis(jobToDelete).catch(() => {})
}

async function waitForResult(jobId, token, fileName) {
  while (token === pollToken) {
    const status = await getAnalysisStatus(jobId)
    renderProcessing(status, fileName)
    if (status.status === 'failed') throw new Error(status.error || 'Analysis failed.')
    if (status.status === 'completed') return getAnalysisResult(jobId)
    await new Promise((resolve) => setTimeout(resolve, 650))
  }
  throw new Error('Analysis cancelled.')
}

async function startAnalysis(file) {
  const validation = validateVideoFile(file)
  if (validation) {
    showError(new Error(validation))
    return
  }

  pollToken += 1
  const token = pollToken
  showOnly(processing)
  renderProcessing({ stage: 'queued', progress: 0 }, file.name)

  try {
    const { job_id: jobId } = await createAnalysis(file)
    if (token !== pollToken) {
      deleteAnalysis(jobId).catch(() => {})
      return
    }
    activeJobId = jobId
    currentResult = await waitForResult(jobId, token, file.name)
    if (token !== pollToken) return
    renderResultsPage(jobId, currentResult)
    document.dispatchEvent(new CustomEvent('framelens:result', { detail: { jobId, analysis: currentResult } }))
    showOnly(results)
  } catch (error) {
    if (token === pollToken) showError(error)
  }
}


function consumeFileList(files) {
  const file = files?.[0]
  if (file) startAnalysis(file)
}

chooseFile.addEventListener('click', (event) => {
  event.stopPropagation()
  fileInput.click()
})
uploadZone.addEventListener('click', () => fileInput.click())
uploadZone.addEventListener('keydown', (event) => {
  if (event.key === 'Enter' || event.key === ' ') {
    event.preventDefault()
    fileInput.click()
  }
})
fileInput.addEventListener('change', () => consumeFileList(fileInput.files))
for (const eventName of ['dragenter', 'dragover']) {
  uploadZone.addEventListener(eventName, (event) => {
    event.preventDefault()
    uploadZone.classList.add('dragging')
  })
}
for (const eventName of ['dragleave', 'drop']) {
  uploadZone.addEventListener(eventName, (event) => {
    event.preventDefault()
    uploadZone.classList.remove('dragging')
  })
}
uploadZone.addEventListener('drop', (event) => consumeFileList(event.dataTransfer?.files))
$('new-analysis').addEventListener('click', resetApp)
$('error-reset').addEventListener('click', resetApp)
$('png-export').addEventListener('click', async () => {
  if (!activeJobId || !currentResult) return
  const button = $('png-export')
  const original = button.textContent
  button.disabled = true
  button.textContent = 'Rendering…'
  try {
    await downloadDnaCard($('dna-canvas'), activeJobId, currentResult)
    button.textContent = 'Saved'
  } catch (error) {
    button.textContent = 'Export failed'
    button.title = error instanceof Error ? error.message : String(error)
  } finally {
    setTimeout(() => { button.disabled = false; button.textContent = original }, 1400)
  }
})

document.addEventListener('framelens:reset', resetApp)
window.FrameLens = { get activeJobId() { return activeJobId }, get currentResult() { return currentResult } }
