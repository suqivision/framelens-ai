function formatApiDetail(detail) {
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail)) {
    const messages = detail
      .map((item) => {
        if (typeof item === 'string') return item
        if (!item || typeof item !== 'object') return ''
        const location = Array.isArray(item.loc) ? item.loc.filter((part) => part !== 'body').join('.') : ''
        const message = typeof item.msg === 'string' ? item.msg : ''
        if (!message) return ''
        return location ? `${location}: ${message}` : message
      })
      .filter(Boolean)
    if (messages.length) return messages.join('; ')
  }
  return ''
}

async function parseError(response) {
  const contentType = response.headers.get('content-type') || ''
  if (contentType.includes('application/json')) {
    try {
      const data = await response.json()
      const detail = formatApiDetail(data?.detail)
      if (detail) return detail
      if (data && typeof data.message === 'string') return data.message
      return `Request failed with status ${response.status}`
    } catch {
      return `Request failed with status ${response.status}`
    }
  }
  const text = await response.text().catch(() => '')
  return text || `Request failed with status ${response.status}`
}

async function requestJson(url, init) {
  const response = await fetch(url, init)
  if (!response.ok) throw new Error(await parseError(response))
  return response.json()
}

export async function createAnalysis(file) {
  const body = new FormData()
  body.append('file', file, file.name)
  return requestJson('/api/analysis', { method: 'POST', body })
}

export function getAnalysisStatus(jobId) {
  return requestJson(`/api/analysis/${encodeURIComponent(jobId)}`)
}

export function getAnalysisResult(jobId) {
  return requestJson(`/api/analysis/${encodeURIComponent(jobId)}/result`)
}

export function artifactUrl(jobId, path) {
  const safePath = String(path)
    .split('/')
    .filter(Boolean)
    .map((part) => encodeURIComponent(part))
    .join('/')
  return `/api/analysis/${encodeURIComponent(jobId)}/artifacts/${safePath}`
}

export function jsonExportUrl(jobId) {
  return `/api/analysis/${encodeURIComponent(jobId)}/export/json`
}

export function markdownExportUrl(jobId) {
  return `/api/analysis/${encodeURIComponent(jobId)}/export/markdown`
}

export function promptUrl(jobId, shotIndex) {
  return `/api/analysis/${encodeURIComponent(jobId)}/shots/${encodeURIComponent(String(shotIndex))}/prompt`
}


export function blueprintExportUrl(jobId) {
  return `/api/analysis/${encodeURIComponent(jobId)}/export/blueprint`
}

export async function deleteAnalysis(jobId) {
  const response = await fetch(`/api/analysis/${encodeURIComponent(jobId)}`, { method: 'DELETE' })
  if (!response.ok) throw new Error(await parseError(response))
}
