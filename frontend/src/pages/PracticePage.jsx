import { useEffect, useRef, useState } from 'react'
import {
  Card,
  Select,
  Switch,
  Button,
  Input,
  Space,
  Tag,
  message,
  Empty,
  Descriptions,
  Divider,
  Tooltip,
  Tabs,
  Drawer,
} from 'antd'
import { AudioOutlined, SendOutlined } from '@ant-design/icons'
import { useSearchParams } from 'react-router-dom'
import { api, auth } from '../api.js'
import { palette } from '../theme/tokens.js'
import ReportView from '../components/ReportView.jsx'
import useIsMobile from '../hooks/useIsMobile.js'

const OUTCOME = {
  deal: { color: 'success', label: '成交' },
  no_deal: { color: 'error', label: '未成交' },
  undecided: { color: 'default', label: '未决' },
}

const TABS_KEY = 'coach_practice_tabs'
const PREFS_KEY = 'coach_practice_prefs'
const SESS_PREFS_KEY = 'coach_practice_sess_prefs'

function loadPrefs() {
  try {
    return JSON.parse(localStorage.getItem(PREFS_KEY)) || {}
  } catch (e) {
    return {}
  }
}
function loadSessPrefs() {
  try {
    return JSON.parse(localStorage.getItem(SESS_PREFS_KEY)) || {}
  } catch (e) {
    return {}
  }
}

// 由后端轮次重建前端消息（ai_customer -> customer）
function turnsToMessages(turns) {
  return (turns || []).map((t) =>
    t.role === 'sales'
      ? { role: 'sales', content: t.content }
      : { role: 'customer', content: t.content, strategy: t.strategy },
  )
}
function lastStateOf(turns) {
  for (let i = (turns || []).length - 1; i >= 0; i--) {
    if (turns[i].role === 'ai_customer' && turns[i].hidden_state) return turns[i].hidden_state
  }
  return null
}

export default function PracticePage() {
  const isMobile = useIsMobile()
  const [stateDrawer, setStateDrawer] = useState(false)
  const [scene, setScene] = useState(() => loadPrefs().scene || '')
  const [scenes, setScenes] = useState([{ value: '', label: '随机场景' }])
  const [language, setLanguage] = useState(() => loadPrefs().language || 'zh')
  const [modelItems, setModelItems] = useState([])
  const [model, setModel] = useState('')
  const [thinking, setThinking] = useState(false)
  const [voices, setVoices] = useState([{ value: '', label: '自动（随客户性别）' }])
  const [voice, setVoice] = useState('')
  const [reveal, setReveal] = useState(true)
  const [heuristic, setHeuristic] = useState(false)
  const [voiceReady, setVoiceReady] = useState(false)
  const [recording, setRecording] = useState(false)
  const [loading, setLoading] = useState(false)
  const [input, setInput] = useState('')
  const [aiCoach, setAiCoach] = useState(false)

  // 多会话：convs 按 session.id 存对话；openIds 为打开的标签；activeId 当前激活
  const [convs, setConvs] = useState({})
  const [openIds, setOpenIds] = useState([])
  const [activeId, setActiveId] = useState(null)
  const [activeSessions, setActiveSessions] = useState([])

  const recStart = useRef(0)
  const wsRef = useRef(null)
  const recorderRef = useRef(null)
  const revealRef = useRef(true)
  const audioQueueRef = useRef([])
  const audioPlayingRef = useRef(false)
  const currentAudioRef = useRef(null)
  const voiceRef = useRef(null)
  const modelRef = useRef(null)
  const thinkingRef = useRef(false)
  const heuristicRef = useRef(false)
  const defaultModelRef = useRef('')
  const recordingSessionRef = useRef(null)
  const restoredRef = useRef(false)
  const sessPrefsRef = useRef(loadSessPrefs())
  const [searchParams, setSearchParams] = useSearchParams()
  const oneClickRef = useRef(false)

  const active = activeId != null ? convs[activeId] : null
  const ended = active ? active.ended : false

  const modelOptions = modelItems
    .filter((m) => !thinking || m.think)
    .map((m) => ({
      value: m.id,
      label: m.id === defaultModelRef.current ? `${m.name}（默认）` : m.name,
    }))

  const persistPrefs = (next) => localStorage.setItem(PREFS_KEY, JSON.stringify(next))

  const writeSessPref = (id, patch) => {
    if (id == null) return
    const all = sessPrefsRef.current
    all[id] = { ...(all[id] || {}), ...patch }
    localStorage.setItem(SESS_PREFS_KEY, JSON.stringify(all))
  }

  const onSceneChange = (v) => {
    setScene(v)
    persistPrefs({ scene: v, language })
  }
  const onLanguageChange = (v) => {
    setLanguage(v)
    persistPrefs({ scene, language: v })
  }
  const onModelChange = (v) => {
    setModel(v)
    writeSessPref(activeId, { model: v })
  }
  const onVoiceChange = (v) => {
    setVoice(v)
    writeSessPref(activeId, { voice: v })
  }
  const onRevealChange = (v) => {
    setReveal(v)
    writeSessPref(activeId, { reveal: v })
  }
  const onHeuristicChange = (v) => {
    setHeuristic(v)
    writeSessPref(activeId, { heuristic: v })
  }

  const onToggleThinking = (v) => {
    setThinking(v)
    const allowed = modelItems.filter((m) => !v || m.think)
    let nextModel = model
    if (!allowed.some((m) => m.id === model)) {
      const fallback = allowed.find((m) => m.id === defaultModelRef.current) || allowed[0]
      nextModel = fallback ? fallback.id : ''
      setModel(nextModel)
    }
    writeSessPref(activeId, { thinking: v, model: nextModel })
  }

  const patchConv = (id, patch) =>
    setConvs((prev) => {
      const cur = prev[id]
      if (!cur) return prev
      const next = typeof patch === 'function' ? patch(cur) : patch
      return { ...prev, [id]: { ...cur, ...next } }
    })

  // 初始化：拉取下拉数据 + 进行中会话，并按 localStorage 恢复已打开标签
  useEffect(() => {
    api.me().then((m) => setAiCoach(!!m.ai_coach)).catch(() => {})
    api.voiceStatus().then((s) => setVoiceReady(s.asr_ready)).catch(() => setVoiceReady(false))
    api
      .scenes()
      .then((list) =>
        setScenes([{ value: '', label: '随机场景' }, ...list.map((s) => ({ value: s.key, label: s.name }))]),
      )
      .catch(() => {})
    api
      .models()
      .then((r) => {
        setModelItems(r.items || [])
        defaultModelRef.current = r.default || ''
        setModel((prev) => prev || r.default || '')
      })
      .catch(() => {})
    api
      .voices()
      .then((r) =>
        setVoices([
          { value: '', label: '自动（随客户性别）' },
          ...(r.voices || []).map((v) => ({ value: v.id, label: v.name })),
        ]),
      )
      .catch(() => {})

    api
      .listSessions({ status: 'active', limit: 50 })
      .then(async (r) => {
        const items = r.items || []
        setActiveSessions(items)
        if (restoredRef.current) return
        restoredRef.current = true
        let saved = { openIds: [], activeId: null }
        try {
          saved = JSON.parse(localStorage.getItem(TABS_KEY)) || saved
        } catch (e) {
          /* ignore */
        }
        const valid = (saved.openIds || []).filter((id) => items.some((s) => s.id === id))
        const restored = {}
        for (const id of valid) {
          const sess = items.find((s) => s.id === id)
          try {
            const tr = await api.getSessionTurns(id)
            restored[id] = {
              session: sess,
              messages: turnsToMessages(tr.items),
              ended: false,
              outcome: null,
              lastState: lastStateOf(tr.items),
              report: null,
            }
          } catch (e) {
            /* skip */
          }
        }
        const ids = Object.keys(restored).map(Number)
        setConvs(restored)
        setOpenIds(ids)
        setActiveId(ids.includes(saved.activeId) ? saved.activeId : ids[0] ?? null)
      })
      .catch(() => {})

    return () => {
      if (wsRef.current) wsRef.current.close()
    }
  }, [])

  // 同步 refs 供 WS 回调使用
  useEffect(() => {
    revealRef.current = reveal
    voiceRef.current = voice
    modelRef.current = model
    thinkingRef.current = thinking
    heuristicRef.current = heuristic
  }, [reveal, voice, model, thinking, heuristic])

  // 持久化打开的标签
  useEffect(() => {
    if (!restoredRef.current) return
    localStorage.setItem(TABS_KEY, JSON.stringify({ openIds, activeId }))
  }, [openIds, activeId])

  // 切换/恢复激活会话时，载入该会话记忆的模型/思考/音色/教学模式
  useEffect(() => {
    if (activeId == null) return
    if (!modelItems.length) return
    const p = sessPrefsRef.current[activeId]
    if (!p) {
      setModel(defaultModelRef.current || '')
      setThinking(false)
      setVoice('')
      setReveal(true)
      setHeuristic(false)
      return
    }
    const modelOk = modelItems.some((m) => m.id === p.model)
    const nextModel = modelOk ? p.model : defaultModelRef.current || ''
    const supportsThink = modelItems.some((m) => m.id === nextModel && m.think)
    setModel(nextModel)
    setThinking(!!p.thinking && supportsThink)
    setVoice(p.voice || '')
    setReveal(p.reveal ?? true)
    setHeuristic(!!p.heuristic)
  }, [activeId, modelItems])

  const startWith = async (opts = {}) => {
    setLoading(true)
    try {
      const s = await api.startSession({
        scene_key: opts.scene_key ?? (scene || null),
        personality_key: opts.personality_key ?? null,
        language: opts.language ?? language,
      })
      writeSessPref(s.id, { model, thinking, voice, reveal, heuristic })
      setConvs((prev) => ({
        ...prev,
        [s.id]: {
          session: s,
          messages: [],
          ended: false,
          outcome: null,
          lastState: null,
          report: null,
          suggestions: [],
          suggestLoading: false,
        },
      }))
      setOpenIds((prev) => [...prev.filter((id) => id !== s.id), s.id])
      setActiveId(s.id)
      setActiveSessions((prev) => [s, ...prev.filter((x) => x.id !== s.id)])
      message.success(`开始陪练：${s.display_name}（${s.personality_name} · ${s.scene_name}）`)
    } catch (e) {
      message.error('开局失败：' + e.message)
    } finally {
      setLoading(false)
    }
  }

  const start = () => startWith({})

  // 定向训练「一键开练」：带 scene+personality 进入即自动按指派开局
  useEffect(() => {
    if (oneClickRef.current) return
    const sc = searchParams.get('scene')
    const pe = searchParams.get('personality')
    if (sc && pe) {
      oneClickRef.current = true
      const lang = searchParams.get('lang') || 'zh'
      startWith({ scene_key: sc, personality_key: pe, language: lang })
      setSearchParams({}, { replace: true })
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [searchParams])

  const openExisting = async (id) => {
    if (openIds.includes(id)) {
      setActiveId(id)
      return
    }
    const sess = activeSessions.find((s) => s.id === id)
    if (!sess) return
    try {
      const tr = await api.getSessionTurns(id)
      setConvs((prev) => ({
        ...prev,
        [id]: {
          session: sess,
          messages: turnsToMessages(tr.items),
          ended: false,
          outcome: null,
          lastState: lastStateOf(tr.items),
          report: null,
        },
      }))
      setOpenIds((prev) => [...prev, id])
      setActiveId(id)
    } catch (e) {
      message.error('打开会话失败：' + e.message)
    }
  }

  // 关闭标签：仅从界面移除，会话仍进行中，可再打开
  const closeTab = (id) => {
    setOpenIds((prev) => {
      const next = prev.filter((x) => x !== id)
      setActiveId((cur) => (cur === id ? next[next.length - 1] ?? null : cur))
      return next
    })
    setConvs((prev) => {
      const next = { ...prev }
      delete next[id]
      return next
    })
    const all = sessPrefsRef.current
    if (all[id]) {
      delete all[id]
      localStorage.setItem(SESS_PREFS_KEY, JSON.stringify(all))
    }
  }

  const fetchSuggestions = async (id) => {
    if (!aiCoach) return
    patchConv(id, { suggestLoading: true, suggestions: [] })
    try {
      const r = await api.getSuggestions(id, model, thinking)
      patchConv(id, { suggestions: r.suggestions || [], suggestLoading: false })
    } catch (e) {
      patchConv(id, { suggestions: [], suggestLoading: false })
    }
  }

  const send = async () => {
    const content = input.trim()
    if (!content || !active || ended) return
    const id = activeId
    setInput('')
    patchConv(id, (c) => ({ messages: [...c.messages, { role: 'sales', content }], suggestions: [] }))
    setLoading(true)
    try {
      const r = await api.sendMessage(id, content, reveal, model, thinking, heuristic)
      patchConv(id, (c) => ({
        messages: [...c.messages, { role: 'customer', content: r.reply, strategy: r.strategy, blocked: r.blocked }],
        lastState: r.hidden_state || c.lastState,
        ended: r.ended ? true : c.ended,
        outcome: r.ended ? r.outcome : c.outcome,
      }))
      if (r.ended) setActiveSessions((prev) => prev.filter((s) => s.id !== id))
      else if (aiCoach) fetchSuggestions(id)
    } catch (e) {
      message.error('发送失败：' + e.message)
    } finally {
      setLoading(false)
    }
  }

  const [review, setReview] = useState(true)
  const evaluate = async () => {
    const id = activeId
    setLoading(true)
    try {
      const rep = await api.evaluate(id, review)
      patchConv(id, { report: rep })
      message.success('战报已生成')
    } catch (e) {
      message.error('评估失败：' + e.message)
    } finally {
      setLoading(false)
    }
  }

  const endLocal = async () => {
    const id = activeId
    if (!id) return
    setLoading(true)
    try {
      const s = await api.endSession(id)
      patchConv(id, { ended: true, outcome: s.outcome })
      setActiveSessions((prev) => prev.filter((x) => x.id !== id))
      message.success('本局已结束，可生成战报')
    } catch (e) {
      message.error('结束失败：' + e.message)
    } finally {
      setLoading(false)
    }
  }

  const stopAudio = () => {
    audioQueueRef.current = []
    audioPlayingRef.current = false
    const cur = currentAudioRef.current
    if (cur) {
      try {
        cur.pause()
      } catch (e) {
        /* ignore */
      }
      currentAudioRef.current = null
    }
  }

  // 边到边播放：每段为一句完整 MP3，按到达顺序排队，首句一到即出声
  const playNextClip = () => {
    if (audioPlayingRef.current) return
    const next = audioQueueRef.current.shift()
    if (next == null) return
    const advance = () => {
      audioPlayingRef.current = false
      currentAudioRef.current = null
      playNextClip()
    }
    try {
      const bytes = Uint8Array.from(atob(next), (c) => c.charCodeAt(0))
      const audio = new Audio(URL.createObjectURL(new Blob([bytes], { type: 'audio/mpeg' })))
      currentAudioRef.current = audio
      audioPlayingRef.current = true
      audio.onended = advance
      audio.onerror = advance
      audio.play().catch(advance)
    } catch (e) {
      advance()
    }
  }

  const ensureWs = () =>
    new Promise((resolve, reject) => {
      const ws = wsRef.current
      if (ws && ws.readyState === WebSocket.OPEN) return resolve(ws)
      const proto = location.protocol === 'https:' ? 'wss' : 'ws'
      const token = encodeURIComponent(auth.token())
      const sock = new WebSocket(`${proto}://${location.host}/api/voice/ws?token=${token}`)
      sock.binaryType = 'arraybuffer'
      sock.onopen = () => resolve(sock)
      sock.onerror = (e) => reject(e)
      sock.onclose = (e) => {
        if (e.code === 4401) message.error('语音通道鉴权失败，请重新登录')
      }
      sock.onmessage = (ev) => {
        const msg = JSON.parse(ev.data)
        const id = recordingSessionRef.current
        if (msg.type === 'asr') {
          patchConv(id, (c) => ({ messages: [...c.messages, { role: 'sales', content: msg.text }] }))
        } else if (msg.type === 'reply_text') {
          stopAudio()
          patchConv(id, (c) => ({
            messages: [...c.messages, { role: 'customer', content: msg.reply, strategy: msg.strategy, blocked: msg.blocked }],
            lastState: msg.hidden_state || c.lastState,
            ended: msg.ended ? true : c.ended,
            outcome: msg.ended ? msg.outcome : c.outcome,
          }))
          if (msg.ended) setActiveSessions((prev) => prev.filter((s) => s.id !== id))
        } else if (msg.type === 'audio_chunk') {
          audioQueueRef.current.push(msg.audio)
          playNextClip()
        } else if (msg.type === 'reply_done') {
          if (msg.degraded_tts) message.info('语音合成不可用，已降级为文字')
        } else if (msg.type === 'degrade') {
          message.info((msg.message || '语音不可用') + '，已自动降级为文字')
        } else if (msg.type === 'error') {
          message.error(msg.message)
        }
      }
      wsRef.current = sock
    })

  const voiceDown = async () => {
    if (!active || ended) return
    let ws
    try {
      ws = await ensureWs()
    } catch (e) {
      message.error('语音通道连接失败，请使用文字对练。')
      return
    }
    recordingSessionRef.current = activeId
    setRecording(true)
    recStart.current = Date.now()
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true })
      const recorder = new MediaRecorder(stream)
      recorderRef.current = recorder
      ws.send(
        JSON.stringify({
          type: 'audio_start',
          session_id: activeId,
          format: 'webm',
          voice: voiceRef.current,
          reveal: revealRef.current,
          model: modelRef.current,
          thinking: thinkingRef.current,
          heuristic: heuristicRef.current,
        }),
      )
      recorder.ondataavailable = (e) => {
        if (e.data.size > 0 && ws.readyState === WebSocket.OPEN) {
          e.data.arrayBuffer().then((buf) => ws.send(buf))
        }
      }
      recorder.onstop = () => {
        stream.getTracks().forEach((t) => t.stop())
        if (ws.readyState === WebSocket.OPEN) ws.send(JSON.stringify({ type: 'audio_end' }))
      }
      recorder.start(250)
    } catch (e) {
      setRecording(false)
      message.warning('无法访问麦克风，请使用文字对练。')
    }
  }

  const voiceUp = async () => {
    if (!recording) return
    setRecording(false)
    const recorder = recorderRef.current
    if (!recorder || recorder.state === 'inactive') return
    recorder.stop()
  }

  const reopenOptions = activeSessions
    .filter((s) => !openIds.includes(s.id))
    .map((s) => ({ value: s.id, label: `#${s.id} ${s.display_name} · ${s.personality_name}` }))

  return (
    <div>
      <Card>
        <Space wrap direction={isMobile ? 'vertical' : 'horizontal'} style={isMobile ? { width: '100%' } : undefined}>
          <span>场景：</span>
          <Select value={scene} onChange={onSceneChange} options={scenes} style={{ width: isMobile ? '100%' : 140 }} />
          <span>语言：</span>
          <Select
            value={language}
            onChange={onLanguageChange}
            options={[
              { value: 'zh', label: '中文' },
              { value: 'es', label: '西班牙语' },
            ]}
            style={{ width: isMobile ? '100%' : 110 }}
          />
          <span>模型：</span>
          <Select value={model} onChange={onModelChange} options={modelOptions} style={{ width: isMobile ? '100%' : 180 }} placeholder="默认主力" />
          <span>思考：</span>
          <Switch checked={thinking} onChange={onToggleThinking} />
          <span>启发式分析：</span>
          <Switch checked={heuristic} onChange={onHeuristicChange} />
          <span>音色：</span>
          <Select value={voice} onChange={onVoiceChange} options={voices} style={{ width: isMobile ? '100%' : 160 }} placeholder="默认音色" />
          <span>教学模式（看隐藏状态）：</span>
          <Switch checked={reveal} onChange={onRevealChange} />
          <Button type="primary" loading={loading} onClick={start} block={isMobile}>
            开始陪练
          </Button>
          {reopenOptions.length > 0 && (
            <Select
              value={null}
              onChange={openExisting}
              options={reopenOptions}
              style={{ width: isMobile ? '100%' : 220 }}
              placeholder={`打开进行中会话(${reopenOptions.length})`}
            />
          )}
          <Tag color={voiceReady ? 'green' : 'default'}>
            语音：{voiceReady ? '实时(ASR/TTS 已接入)' : '占位(将自动降级为文字)'}
          </Tag>
        </Space>
      </Card>

      {openIds.length === 0 ? (
        <Card style={{ marginTop: 16 }}>
          <Empty description="点击「开始陪练」生成一位 AI 客户；可同时与多位客户对练，切走/刷新都不会丢失" />
        </Card>
      ) : (
        <Card style={{ marginTop: 16 }}>
          <Tabs
            type="editable-card"
            hideAdd
            activeKey={activeId != null ? String(activeId) : undefined}
            onChange={(k) => setActiveId(Number(k))}
            onEdit={(targetKey, action) => {
              if (action === 'remove') closeTab(Number(targetKey))
            }}
            items={openIds.map((id) => {
              const c = convs[id]
              const s = c?.session
              return {
                key: String(id),
                label: s ? `${s.display_name}·${s.personality_name}${c.ended ? '（已结束）' : ''}` : `#${id}`,
                children: c ? renderConversation(id, c) : null,
              }
            })}
          />
        </Card>
      )}

      {active && active.report && (
        <>
          <Divider>复盘战报</Divider>
          <ReportView report={active.report} />
        </>
      )}

      <Drawer
        title="隐藏状态"
        placement="right"
        width="100%"
        open={stateDrawer}
        onClose={() => setStateDrawer(false)}
      >
        {active && active.lastState ? (
          <Descriptions column={1} size="small" bordered>
            <Descriptions.Item label="信任">{active.lastState.trust}</Descriptions.Item>
            <Descriptions.Item label="情绪">{active.lastState.emotion}</Descriptions.Item>
            <Descriptions.Item label="购买意愿">{active.lastState.purchase_intent}</Descriptions.Item>
            <Descriptions.Item label="异议栈">
              {(active.lastState.objection_stack || []).join('、') || '无'}
            </Descriptions.Item>
          </Descriptions>
        ) : (
          <Empty description="暂无隐藏状态" />
        )}
      </Drawer>
    </div>
  )

  function renderConversation(id, c) {
    const isEnded = c.ended
    return (
      <div style={{ display: 'flex', gap: 16 }}>
        <div style={{ flex: 1 }}>
          <Space wrap style={{ marginBottom: 8 }}>
            <Tag color="purple">
              客户：{c.session.display_name} · {c.session.personality_name} · {c.session.scene_name}
            </Tag>
            {isEnded && <Tag color={OUTCOME[c.outcome]?.color}>本局结束：{OUTCOME[c.outcome]?.label}</Tag>}
            {isMobile && reveal && c.lastState && (
              <Button size="small" onClick={() => setStateDrawer(true)}>
                查看隐藏状态
              </Button>
            )}
          </Space>
          <div
            style={{
              minHeight: 320,
              maxHeight: 420,
              overflowY: 'auto',
              padding: 8,
              background: '#fafafa',
              borderRadius: 8,
            }}
          >
            {c.messages.length === 0 && <Empty description="向客户开口吧" />}
            {c.messages.map((m, i) => (
              <div
                key={i}
                style={{
                  display: 'flex',
                  justifyContent: m.role === 'sales' ? 'flex-end' : 'flex-start',
                  margin: '8px 0',
                }}
              >
                <div
                  style={{
                    maxWidth: '72%',
                    padding: '8px 12px',
                    borderRadius: 10,
                    background: m.role === 'sales' ? palette.wine : '#fff',
                    color: m.role === 'sales' ? '#fff' : '#000',
                    border: m.role === 'sales' ? 'none' : '1px solid #eee',
                  }}
                >
                  {m.role === 'customer' && m.strategy && <Tag style={{ marginBottom: 4 }}>{m.strategy}</Tag>}
                  <div>{m.content}</div>
                </div>
              </div>
            ))}
          </div>

          {!isEnded && id === activeId && aiCoach && (c.suggestLoading || (c.suggestions || []).length > 0) && (
            <div style={{ marginTop: 12 }}>
              <div style={{ fontSize: 12, color: '#888', marginBottom: 6 }}>
                AI 销售建议（点选可填入下方编辑后再发）：
              </div>
              {c.suggestLoading ? (
                <Tag color="processing">AI 教练正在想话术…</Tag>
              ) : (
                <Space direction="vertical" style={{ width: '100%' }}>
                  {(c.suggestions || []).map((sug, i) => (
                    <Button
                      key={i}
                      block
                      style={{ textAlign: 'left', whiteSpace: 'normal', height: 'auto', padding: '6px 10px' }}
                      onClick={() => setInput(sug)}
                    >
                      {sug}
                    </Button>
                  ))}
                </Space>
              )}
            </div>
          )}

          <Space.Compact style={{ width: '100%', marginTop: 12 }}>
            <Input
              placeholder={isEnded ? '本局已结束' : '输入你的销售话术…'}
              value={id === activeId ? input : ''}
              disabled={isEnded || id !== activeId}
              onChange={(e) => setInput(e.target.value)}
              onPressEnter={send}
            />
            <Button
              icon={<AudioOutlined />}
              danger={recording}
              disabled={isEnded || id !== activeId}
              onMouseDown={voiceDown}
              onMouseUp={voiceUp}
              onMouseLeave={voiceUp}
              onTouchStart={(e) => {
                e.preventDefault()
                voiceDown()
              }}
              onTouchEnd={(e) => {
                e.preventDefault()
                voiceUp()
              }}
            >
              {recording ? '松开结束' : '按住说话'}
            </Button>
            <Button
              type="primary"
              icon={<SendOutlined />}
              disabled={isEnded || id !== activeId}
              loading={loading}
              onClick={send}
            >
              发送
            </Button>
          </Space.Compact>

          {!isEnded && (
            <Tooltip title="建议进行 ≥6 轮再结束，评分更可靠（不强制）">
              <Button style={{ marginTop: 12 }} onClick={endLocal} loading={loading}>
                结束本局
              </Button>
            </Tooltip>
          )}
          {isEnded && (
            <div style={{ marginTop: 12 }}>
              <Space>
                <span>AI 教练点评：</span>
                <Switch checked={review} onChange={setReview} />
              </Space>
              <Button type="primary" ghost style={{ marginTop: 12 }} onClick={evaluate} loading={loading}>
                生成战报
              </Button>
            </div>
          )}
        </div>

        {!isMobile && reveal && c.lastState && (
          <div style={{ width: 200 }}>
            <Descriptions title="隐藏状态" column={1} size="small" bordered>
              <Descriptions.Item label="信任">{c.lastState.trust}</Descriptions.Item>
              <Descriptions.Item label="情绪">{c.lastState.emotion}</Descriptions.Item>
              <Descriptions.Item label="购买意愿">{c.lastState.purchase_intent}</Descriptions.Item>
              <Descriptions.Item label="异议栈">
                {(c.lastState.objection_stack || []).join('、') || '无'}
              </Descriptions.Item>
            </Descriptions>
          </div>
        )}
      </div>
    )
  }
}
