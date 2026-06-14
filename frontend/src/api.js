const BASE = '/api'
const TOKEN_KEY = 'coach_token'
const ROLE_KEY = 'coach_role'
const USER_KEY = 'coach_user'
const ONBOARDED_KEY = 'coach_onboarded'
const AVATAR_KEY = 'coach_avatar'

export const auth = {
  token: () => localStorage.getItem(TOKEN_KEY) || '',
  role: () => localStorage.getItem(ROLE_KEY) || '',
  username: () => localStorage.getItem(USER_KEY) || '',
  avatar: () => localStorage.getItem(AVATAR_KEY) || '',
  onboarded: () => localStorage.getItem(ONBOARDED_KEY) === '1',
  setOnboarded: (v) => localStorage.setItem(ONBOARDED_KEY, v ? '1' : '0'),
  setAvatar: (v) => {
    if (v) localStorage.setItem(AVATAR_KEY, v)
    else localStorage.removeItem(AVATAR_KEY)
  },
  isLoggedIn: () => !!localStorage.getItem(TOKEN_KEY),
  save: ({ access_token, role, username, onboarded, avatar }) => {
    localStorage.setItem(TOKEN_KEY, access_token)
    localStorage.setItem(ROLE_KEY, role || '')
    localStorage.setItem(USER_KEY, username || '')
    localStorage.setItem(ONBOARDED_KEY, onboarded ? '1' : '0')
    if (avatar) localStorage.setItem(AVATAR_KEY, avatar)
    else localStorage.removeItem(AVATAR_KEY)
  },
  clear: () => {
    localStorage.removeItem(TOKEN_KEY)
    localStorage.removeItem(ROLE_KEY)
    localStorage.removeItem(USER_KEY)
    localStorage.removeItem(ONBOARDED_KEY)
    localStorage.removeItem(AVATAR_KEY)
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
  const isLogin = path.startsWith('/auth/login')
  if (res.status === 401 && !isLogin) {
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
  endSession: (id) => request(`/practice/sessions/${id}/end`, { method: 'POST' }),
  scenes: () => request('/practice/scenes'),
  listSessions: (params = {}) => {
    const q = new URLSearchParams(params).toString()
    return request(`/practice/sessions${q ? '?' + q : ''}`)
  },
  getSessionTurns: (id) => request(`/practice/sessions/${id}/turns`),
  sendMessage: (id, content, reveal, model, thinking, heuristic) =>
    request(`/practice/sessions/${id}/messages?reveal=${reveal ? 'true' : 'false'}`, {
      method: 'POST',
      body: JSON.stringify({ content, model, thinking, heuristic }),
    }),
  getSuggestions: (id, model, thinking) =>
    request(`/practice/sessions/${id}/suggestions`, {
      method: 'POST',
      body: JSON.stringify({ model, thinking }),
    }),
  // 评分战报
  evaluate: (id, review = true) =>
    request(`/scoring/sessions/${id}/evaluate?review=${review ? 'true' : 'false'}`, { method: 'POST' }),
  getReport: (id) => request(`/scoring/sessions/${id}/report`),
  // 评分配置（admin/trainer）
  listDimensions: () => request('/scoring/dimensions'),
  seedDimensions: () => request('/scoring/dimensions/seed', { method: 'POST' }),
  updateDimension: (key, body) =>
    request(`/scoring/dimensions/${key}`, { method: 'PATCH', body: JSON.stringify(body) }),
  getDealConfig: () => request('/scoring/deal-config'),
  updateDealConfig: (body) =>
    request('/scoring/deal-config', { method: 'PATCH', body: JSON.stringify(body) }),
  // 问答
  ask: (question, includeTrace, model, thinking) =>
    request(`/qa/ask?include_trace=${includeTrace ? 'true' : 'false'}`, {
      method: 'POST',
      body: JSON.stringify({ question, model, thinking }),
    }),
  // 可选模型菜单
  models: () => request('/models'),
  // 知识管理
  listKnowledge: (params = {}) => {
    const q = new URLSearchParams(params).toString()
    return request(`/knowledge/items${q ? '?' + q : ''}`)
  },
  createKnowledge: (body) =>
    request('/knowledge/items', { method: 'POST', body: JSON.stringify(body) }),
  updateKnowledge: (id, body) =>
    request(`/knowledge/items/${id}`, { method: 'PATCH', body: JSON.stringify(body) }),
  submitKnowledge: (id) => request(`/knowledge/items/${id}/submit`, { method: 'POST' }),
  publishKnowledge: (id) => request(`/knowledge/items/${id}/publish`, { method: 'POST' }),
  deleteKnowledge: (id) => request(`/knowledge/items/${id}`, { method: 'DELETE' }),
  search: (q) => request(`/retrieval/search?q=${encodeURIComponent(q)}`),
  // 操作日志（admin/trainer）
  listAuditLogs: (params = {}) => {
    const q = new URLSearchParams(params).toString()
    return request(`/knowledge/audit-logs${q ? '?' + q : ''}`)
  },
  // 敏感词（admin/trainer）
  listSensitiveWords: () => request('/safety/sensitive-words'),
  addSensitiveWord: (word) =>
    request('/safety/sensitive-words', { method: 'POST', body: JSON.stringify({ word }) }),
  deleteSensitiveWord: (id) => request(`/safety/sensitive-words/${id}`, { method: 'DELETE' }),
  // 计量
  metering: () => request('/metering/dashboard'),
  health: () => request('/health'),
  // 语音
  voiceStatus: () => request('/voice/status'),
  voices: () => request('/voice/voices'),
  // 鉴权
  login: (username, password) =>
    request('/auth/login', { method: 'POST', body: JSON.stringify({ username, password }) }),
  me: () => request('/auth/me'),
  markOnboarded: () => request('/auth/me/onboarded', { method: 'POST' }),
  // 头像
  getAvatars: () => request('/auth/avatars'),
  setMyAvatar: (avatar) =>
    request('/auth/me/avatar', { method: 'POST', body: JSON.stringify({ avatar }) }),
  setUserAvatar: (id, avatar) =>
    request(`/auth/users/${id}/avatar`, { method: 'PATCH', body: JSON.stringify({ avatar }) }),
  // 用户管理（仅 admin）
  listUsers: () => request('/auth/users'),
  createUser: (body) => request('/auth/users', { method: 'POST', body: JSON.stringify(body) }),
  setUserPassword: (id, password) =>
    request(`/auth/users/${id}/password`, { method: 'PATCH', body: JSON.stringify({ password }) }),
  setUserRole: (id, role) =>
    request(`/auth/users/${id}/role`, { method: 'PATCH', body: JSON.stringify({ role }) }),
  setUserActive: (id, active) =>
    request(`/auth/users/${id}/active`, { method: 'PATCH', body: JSON.stringify({ active }) }),
  setUserFeature: (id, feature, enabled) =>
    request(`/auth/users/${id}/feature`, { method: 'PATCH', body: JSON.stringify({ feature, enabled }) }),
  deleteUser: (id) => request(`/auth/users/${id}`, { method: 'DELETE' }),
  // 在线密钥管理（仅 admin）
  getKeys: () => request('/admin/keys'),
  saveKeys: (items) => request('/admin/keys', { method: 'PUT', body: JSON.stringify({ items }) }),
  testKey: (item) => request('/admin/keys/test', { method: 'POST', body: JSON.stringify(item) }),
  // 模型菜单管理（仅 admin）
  getCatalog: () => request('/admin/catalog'),
  saveCatalog: (items, def_) =>
    request('/admin/catalog', { method: 'PUT', body: JSON.stringify({ items, default: def_ }) }),
  // 系统日志（仅 admin）
  getLoggingStatus: () => request('/admin/logging'),
  setLoggingStatus: (enabled) =>
    request('/admin/logging', { method: 'PUT', body: JSON.stringify({ enabled }) }),
  listErrorLogs: (params = {}) => {
    const q = new URLSearchParams(params).toString()
    return request(`/admin/error-logs${q ? '?' + q : ''}`)
  },
  // 销售能力管理
  getCapabilityProfile: () => request('/capability/profile'),
  getCapabilityProfileOf: (username) => request(`/capability/profile/${encodeURIComponent(username)}`),
  getTeamCapability: () => request('/capability/team'),
  getCapabilitySales: () => request('/capability/sales'),
  listAssignments: (params = {}) => {
    const q = new URLSearchParams(params).toString()
    return request(`/capability/assignments${q ? '?' + q : ''}`)
  },
  createAssignment: (body) =>
    request('/capability/assignments', { method: 'POST', body: JSON.stringify(body) }),
  updateAssignment: (id, body) =>
    request(`/capability/assignments/${id}`, { method: 'PATCH', body: JSON.stringify(body) }),
  // 场景库 / 角色库（读：全员；写：admin/trainer，软删）
  listScenes: (includeInactive = false) =>
    request(`/personas/scenes${includeInactive ? '?include_inactive=true' : ''}`),
  createScene: (body) => request('/personas/scenes', { method: 'POST', body: JSON.stringify(body) }),
  updateScene: (key, body) =>
    request(`/personas/scenes/${encodeURIComponent(key)}`, { method: 'PATCH', body: JSON.stringify(body) }),
  deleteScene: (key) =>
    request(`/personas/scenes/${encodeURIComponent(key)}`, { method: 'DELETE' }),
  listPersonalityDefs: (includeInactive = false) =>
    request(`/personas/personalities${includeInactive ? '?include_inactive=true' : ''}`),
  createPersonality: (body) =>
    request('/personas/personalities', { method: 'POST', body: JSON.stringify(body) }),
  updatePersonality: (key, body) =>
    request(`/personas/personalities/${encodeURIComponent(key)}`, { method: 'PATCH', body: JSON.stringify(body) }),
  deletePersonality: (key) =>
    request(`/personas/personalities/${encodeURIComponent(key)}`, { method: 'DELETE' }),
  // 课程（CRUD/指派：admin/trainer；我的课程：本人）
  listCourses: (includeInactive = false) =>
    request(`/courses${includeInactive ? '?include_inactive=true' : ''}`),
  getCourse: (id) => request(`/courses/${id}`),
  createCourse: (body) => request('/courses', { method: 'POST', body: JSON.stringify(body) }),
  updateCourse: (id, body) =>
    request(`/courses/${id}`, { method: 'PATCH', body: JSON.stringify(body) }),
  deleteCourse: (id) => request(`/courses/${id}`, { method: 'DELETE' }),
  assignCourse: (id, salesUsernames) =>
    request(`/courses/${id}/assign`, {
      method: 'POST',
      body: JSON.stringify({ sales_usernames: salesUsernames }),
    }),
  listCourseEnrollments: (id) => request(`/courses/${id}/enrollments`),
  myCourses: () => request('/courses/my'),
  // 首页概览（按角色 + 统计周期聚合）
  overview: (period = 'month') => request(`/overview?period=${encodeURIComponent(period)}`),
  overviewTrend: (days = 7) => request(`/overview/trend?days=${days}`),
}
