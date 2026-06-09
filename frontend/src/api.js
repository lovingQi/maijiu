const BASE = '/api'
const TOKEN_KEY = 'coach_token'
const ROLE_KEY = 'coach_role'
const USER_KEY = 'coach_user'

export const auth = {
  token: () => localStorage.getItem(TOKEN_KEY) || '',
  role: () => localStorage.getItem(ROLE_KEY) || '',
  username: () => localStorage.getItem(USER_KEY) || '',
  isLoggedIn: () => !!localStorage.getItem(TOKEN_KEY),
  save: ({ access_token, role, username }) => {
    localStorage.setItem(TOKEN_KEY, access_token)
    localStorage.setItem(ROLE_KEY, role || '')
    localStorage.setItem(USER_KEY, username || '')
  },
  clear: () => {
    localStorage.removeItem(TOKEN_KEY)
    localStorage.removeItem(ROLE_KEY)
    localStorage.removeItem(USER_KEY)
  },
}

async function request(path, options = {}) {
  const token = auth.token()
  const res = await fetch(BASE + path, {
    headers: {
      'Content-Type': 'application/json',
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    },
    ...options,
  })
  if (res.status === 401) {
    auth.clear()
    window.dispatchEvent(new Event('coach-unauthorized'))
    throw new Error('登录已过期，请重新登录')
  }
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
  // 鉴权
  login: (username, password) =>
    request('/auth/login', { method: 'POST', body: JSON.stringify({ username, password }) }),
  me: () => request('/auth/me'),
}
