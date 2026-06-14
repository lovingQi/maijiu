// 全局头像缓存：{用户名 -> data-url}。首次被订阅时拉取一次 /auth/avatars，
// 上传/代改后通过 setAvatar 即时更新，供 UserBadge 经 useAvatar 订阅渲染。
import { useSyncExternalStore } from 'react'
import { api } from './api.js'

let map = {}
let snapshot = {}
let loaded = false
let loading = null
const listeners = new Set()

function emit() {
  snapshot = { ...map }
  listeners.forEach((l) => l())
}

function ensureLoaded() {
  if (loaded || loading) return
  loading = api
    .getAvatars()
    .then((r) => {
      map = r.items || {}
      loaded = true
      emit()
    })
    .catch(() => {
      loaded = true
    })
    .finally(() => {
      loading = null
    })
}

export function setAvatar(username, dataurl) {
  if (!username) return
  if (dataurl) {
    map = { ...map, [username]: dataurl }
  } else {
    const next = { ...map }
    delete next[username]
    map = next
  }
  emit()
}

export function resetAvatars() {
  map = {}
  loaded = false
  loading = null
  emit()
}

function subscribe(cb) {
  listeners.add(cb)
  ensureLoaded()
  return () => listeners.delete(cb)
}

function getSnapshot() {
  return snapshot
}

export function useAvatar(username) {
  const m = useSyncExternalStore(subscribe, getSnapshot)
  return username ? m[username] : undefined
}
