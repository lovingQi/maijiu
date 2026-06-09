const BASE = '/api'

async function request(path, options = {}) {
  const res = await fetch(BASE + path, {
    headers: { 'Content-Type': 'application/json' },
    ...options,
  })
  if (!res.ok) {
    let detail = res.statusText
    try {
      const data = await res.json()
      detail = data.detail || JSON.stringify(data)
    } catch (e) {
      // ignore
    }
    throw new Error(detail)
  }
  if (res.status === 204) return null
  return res.json()
}

export const api = {
  // 陪练
  startSession: (body) =>
    request('/practice/sessions', { method: 'POST', body: JSON.stringify(body) }),
  getSession: (id) => request(`/practice/sessions/${id}`),
  sendMessage: (id, content, reveal) =>
    request(`/practice/sessions/${id}/messages?reveal=${reveal ? 'true' : 'false'}`, {
      method: 'POST',
      body: JSON.stringify({ content }),
    }),
  // 评分战报
  evaluate: (id) => request(`/scoring/sessions/${id}/evaluate`, { method: 'POST' }),
  getReport: (id) => request(`/scoring/sessions/${id}/report`),
  // 问答
  ask: (question, includeTrace) =>
    request(`/qa/ask?include_trace=${includeTrace ? 'true' : 'false'}`, {
      method: 'POST',
      body: JSON.stringify({ question }),
    }),
  // 知识管理
  listKnowledge: (params = {}) => {
    const q = new URLSearchParams(params).toString()
    return request(`/knowledge/items${q ? '?' + q : ''}`)
  },
  createKnowledge: (body) =>
    request('/knowledge/items', { method: 'POST', body: JSON.stringify(body) }),
  publishKnowledge: (id) => request(`/knowledge/items/${id}/publish`, { method: 'POST' }),
  deleteKnowledge: (id) => request(`/knowledge/items/${id}`, { method: 'DELETE' }),
  search: (q) => request(`/retrieval/search?q=${encodeURIComponent(q)}`),
  // 计量
  metering: () => request('/metering/dashboard'),
  health: () => request('/health'),
  // 语音
  voiceStatus: () => request('/voice/status'),
}
