const API_BASE = (import.meta.env.VITE_API_URL || '').replace(/\/$/, '')

async function request(path, options = {}) {
  const url = `${API_BASE}${path}`
  const res = await fetch(url, {
    headers: {
      'Content-Type': 'application/json',
      ...(options.headers || {}),
    },
    ...options,
  })
  const contentType = res.headers.get('content-type') || ''
  if (!res.ok) {
    let detail = `Request failed (${res.status})`
    if (contentType.includes('application/json')) {
      try {
        const body = await res.json()
        if (body && body.detail) {
          detail = typeof body.detail === 'string' ? body.detail : JSON.stringify(body.detail)
        }
      } catch {
        // ignore json parse error
      }
    }
    throw new Error(detail)
  }
  if (!contentType.includes('application/json')) {
    throw new Error(
      `Expected JSON from API (${url}), got ${contentType || 'non-JSON response'}. Verify VITE_API_URL is set to the Render backend URL and redeploy.`
    )
  }
  return res.json()
}

export const api = {
  getHealth: () => request('/api/health'),
  resetDemo: () => request('/api/reset-demo', { method: 'POST' }),

  getOverview: () => request('/api/dashboard/overview'),
  getAnalytics: () => request('/api/dashboard/analytics'),

  getResources: (params = {}) => {
    const qs = new URLSearchParams()
    if (params.team && params.team !== 'all') qs.set('team', params.team)
    if (params.resource_type && params.resource_type !== 'all') qs.set('resource_type', params.resource_type)
    if (params.search) qs.set('search', params.search)
    const q = qs.toString()
    return request(`/api/resources${q ? `?${q}` : ''}`)
  },

  getRecommendations: (params = {}) => {
    const qs = new URLSearchParams()
    if (params.status && params.status !== 'all') qs.set('status', params.status)
    if (params.team && params.team !== 'all') qs.set('team', params.team)
    const q = qs.toString()
    return request(`/api/recommendations${q ? `?${q}` : ''}`)
  },
  reevaluateRecommendations: (evaluation_date = null) =>
    request('/api/recommendations/reevaluate', {
      method: 'POST',
      body: JSON.stringify({ evaluation_date }),
    }),
  decideRecommendation: (id, payload) =>
    request(`/api/recommendations/${id}/decide`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  clarifyRecommendation: (id, payload) =>
    request(`/api/recommendations/${id}/clarify`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  recordOutcome: (id, payload) =>
    request(`/api/recommendations/${id}/outcome`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  getMemories: (params = {}) => {
    const qs = new URLSearchParams()
    if (params.memory_type && params.memory_type !== 'all') qs.set('memory_type', params.memory_type)
    if (params.team && params.team !== 'all') qs.set('team', params.team)
    const q = qs.toString()
    return request(`/api/memory${q ? `?${q}` : ''}`)
  },
  recallMemories: (query, memory_types = null, limit = 8) =>
    request('/api/memory/recall', {
      method: 'POST',
      body: JSON.stringify({ query, memory_types, limit }),
    }),
  reflectMemories: (query) =>
    request('/api/memory/reflect', {
      method: 'POST',
      body: JSON.stringify({ query }),
    }),

  getConstraints: (status = 'all') =>
    request(`/api/constraints${status && status !== 'all' ? `?status=${status}` : ''}`),
  createConstraint: (payload) =>
    request('/api/constraints', { method: 'POST', body: JSON.stringify(payload) }),
  deleteConstraint: (id) =>
    request(`/api/constraints/${id}`, { method: 'DELETE' }),
  simulateDate: (evaluation_date) =>
    request('/api/constraints/simulate-date', {
      method: 'POST',
      body: JSON.stringify({ evaluation_date }),
    }),

  getDecisions: () => request('/api/decisions'),

  getLatestSimulation: () => request('/api/simulation/latest'),
  runSimulation: () => request('/api/simulation/run', { method: 'POST' }),
}

export function fmtCurrency(val, decimals = 0) {
  const num = Number(val || 0)
  return new Intl.NumberFormat('en-US', {
    style: 'currency',
    currency: 'USD',
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  }).format(num)
}

export function fmtDate(iso) {
  if (!iso) return '—'
  try {
    return new Date(iso).toLocaleDateString('en-US', {
      year: 'numeric',
      month: 'short',
      day: 'numeric',
    })
  } catch {
    return iso
  }
}
