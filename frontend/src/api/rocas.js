/* API layer RoCas portal — folosește apiClient (axios cu Bearer din localStorage). */
import { api as apiClient } from '@/api/apiClient'

const base = '/api/rocas'

// Token helpers (contract apiClient: interceptorul atașează Bearer din același key)
export const rocasToken = () => localStorage.getItem('rocas_token')
export const rocasUser = () => {
  try { return JSON.parse(localStorage.getItem('rocas_user') || 'null') } catch { return null }
}
export const rocasLogin = (token, user) => {
  localStorage.setItem('rocas_token', token)
  localStorage.setItem('rocas_user', JSON.stringify(user))
}
export const rocasLogout = () => {
  localStorage.removeItem('rocas_token')
  localStorage.removeItem('rocas_user')
}

const authHeaders = () => (rocasToken() ? { Authorization: `Bearer ${rocasToken()}` } : {})

async function req(method, path, { body, raw } = {}) {
  const res = await fetch(`${base}${path}`, {
    method,
    headers: { ...(raw ? {} : { 'Content-Type': 'application/json' }), ...authHeaders() },
    body: raw ? raw : body !== undefined ? JSON.stringify(body) : undefined,
  })
  if (res.status === 401) { rocasLogout(); window.location.href = '/LoginPage' }
  if (res.status === 204) return null
  const data = res.headers.get('content-type')?.includes('json') ? await res.json() : await res.text()
  if (!res.ok) throw Object.assign(new Error(data?.detail || 'Eroare server'), { status: res.status, data })
  return data
}

export const vitrinaApi = {
  list: async () => (await fetch('/api/rocas/public/vitrina')).json(),
}

export const rocas = {
  // R1 auth
  register: (p) => req('POST', '/auth/register', { body: p }),
  login: (p) => req('POST', '/auth/login', { body: p }),
  me: () => req('GET', '/auth/me'),

  // R2 proiecte
  projects: () => req('GET', '/projects'),
  project: (id) => req('GET', `/projects/${id}`),
  createProject: (p) => req('POST', '/projects', { body: p }),
  patchProject: (id, p) => req('PATCH', `/projects/${id}`, { body: p }),
  deleteProject: (id) => req('DELETE', `/projects/${id}`),

  // R3 upload (ADR-2)
  uploadInit: (projectId, p) => req('POST', `/upload/${projectId}/init`, { body: p }),
  uploadStatus: (uploadId) => req('GET', `/upload/${uploadId}`),
  uploadSessions: (projectId) => req('GET', `/upload/${projectId}/sessions`),
  uploadChunk: async (uploadId, number, blob) => {
    const res = await fetch(`${base}/upload/${uploadId}/chunks/${number}`,
      { method: 'PUT', headers: { 'Content-Type': 'application/octet-stream', ...authHeaders() }, body: blob })
    if (!res.ok) throw Object.assign(new Error('Chunk respins'), { status: res.status })
    return res.json()
  },
  uploadFinalize: (uploadId) => req('POST', `/upload/${uploadId}/finalize`),
  uploadCancel: (uploadId) => req('POST', `/upload/${uploadId}/cancel`),

  // R4 joburi (ADR-3)
  jobs: (projectId) => req('GET', `/projects/${projectId}/jobs`),
  job: (id) => req('GET', `/jobs/${id}`),
  cancelJob: (id) => req('POST', `/jobs/${id}/cancel`),

  // R6 artefacte
  artifacts: (projectId) => req('GET', `/projects/${projectId}/artifacts`),
  downloadUrl: (artifactId) => `${base}/artifacts/${artifactId}/download`,

  // R7 copilot (D5)
  copilotChat: (projectId, p) => req('POST', `/projects/${projectId}/copilot/chat`, { body: p }),
  copilotHistory: (projectId) => req('GET', `/projects/${projectId}/copilot/history`),

  // SolidCraft engine (aplicare ops + export)
  solidApply: (projectId, body) => req('POST', `/projects/${projectId}/solidcraft/apply`, { body }),
  solidExport: async (projectId, body) => {
    const res = await fetch(`${base}/projects/${projectId}/solidcraft/export`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', ...authHeaders() },
      body: JSON.stringify(body),
    })
    if (res.status === 401) { rocasLogout(); window.location.href = '/LoginPage' }
    if (!res.ok) {
      const j = res.headers.get('content-type')?.includes('json') ? await res.json() : null
      throw Object.assign(new Error(j?.detail || 'Export eșuat'), { status: res.status })
    }
    return res.blob()
  },

  // Model catalog (Ollama local + cloud)
  models: () => req('GET', '/llm/models'),

  // Scanare web (poze automate / video)
  captureBatch: (projectId, p) => req('POST', `/capture/${projectId}/batch`, { body: p }),

  // Scena SolidCraft
  sceneGet: (id) => req('GET', `/projects/${id}/scene`),
  scenePut: (id, scene) => req('PUT', `/projects/${id}/scene`, { body: scene }),

  // Admin
  adminGet: (key) => req('GET', `/admin/settings/${key}`),
  adminPut: (key, value) => req('PUT', `/admin/settings/${key}`, { body: value }),

  // Vitrină publică (fără sesiune)
  // R8 dispozitive
  devices: () => req('GET', '/devices'),
  createDevice: (p) => req('POST', '/devices', { body: p }),
  heartbeat: (id) => req('POST', `/devices/${id}/heartbeat`),
  deleteDevice: (id) => req('DELETE', `/devices/${id}`),
}

/* Consumator SSE pentru progres job (ADR-3, subset demo). */
/* Consumator SSE prin fetch + ReadableStream (EventSource nu poate trimite Bearer). */
export async function streamJobProgress(jobId, onEvent, signal) {
  while (!(signal?.aborted)) {
    let res
    try {
      res = await fetch(`${'/api/rocas'}/jobs/${jobId}/progress`, {
        headers: { Authorization: `Bearer ${rocasToken()}` },
        signal,
      })
    } catch (e) { return }
    if (res.status === 401) { rocasLogout(); window.location.href = '/LoginPage'; return }
    if (!res.ok || !res.body) { onEvent({ status: 'failed', stage: 'SSE indisponibil', progress: 0 }); return }
    const reader = res.body.getReader()
    const dec = new TextDecoder()
    let buf = ''
    let finished = false
    try {
      while (true) {
        const { done, value } = await reader.read()
        if (done) break
        buf += dec.decode(value, { stream: true })
        let idx
        while ((idx = buf.indexOf('\n\n')) !== -1) {
          const chunk = buf.slice(0, idx); buf = buf.slice(idx + 2)
          const line = chunk.split('\n').find(l => l.startsWith('data:'))
          if (line) {
            try { onEvent(JSON.parse(line.slice(5).trim())) } catch { /* malformat ignorat */ }
            if (line.includes('"succeeded"') || line.includes('"cancelled"') || line.includes('"failed"')) finished = true
          }
        }
      }
    } catch (e) { /* client deconectat */ }
    if (finished) return
  }
}
