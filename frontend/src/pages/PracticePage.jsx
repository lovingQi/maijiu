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
} from 'antd'
import { AudioOutlined, SendOutlined } from '@ant-design/icons'
import { api, auth } from '../api.js'
import ReportView from '../components/ReportView.jsx'

const OUTCOME = {
  deal: { color: 'success', label: '成交' },
  no_deal: { color: 'error', label: '未成交' },
  undecided: { color: 'default', label: '未决' },
}

export default function PracticePage() {
  const [scene, setScene] = useState('')
  const [scenes, setScenes] = useState([{ value: '', label: '随机场景' }])
  const [modelItems, setModelItems] = useState([])
  const [model, setModel] = useState('')
  const [thinking, setThinking] = useState(false)
  const [voices, setVoices] = useState([])
  const [voice, setVoice] = useState('zh-female-warm')
  const [reveal, setReveal] = useState(true)
  const [session, setSession] = useState(null)
  const [messages, setMessages] = useState([])
  const [input, setInput] = useState('')
  const [loading, setLoading] = useState(false)
  const [ended, setEnded] = useState(false)
  const [outcome, setOutcome] = useState(null)
  const [lastState, setLastState] = useState(null)
  const [report, setReport] = useState(null)
  const [recording, setRecording] = useState(false)
  const [voiceReady, setVoiceReady] = useState(false)
  const recStart = useRef(0)
  const wsRef = useRef(null)
  const recorderRef = useRef(null)
  const sessionRef = useRef(null)
  const revealRef = useRef(true)
  const audioChunksRef = useRef([])
  const voiceRef = useRef(null)
  const modelRef = useRef(null)
  const thinkingRef = useRef(false)
  const defaultModelRef = useRef('')

  const modelOptions = modelItems
    .filter((m) => !thinking || m.think)
    .map((m) => ({ value: m.id, label: m.name }))

  const onToggleThinking = (v) => {
    setThinking(v)
    const allowed = modelItems.filter((m) => !v || m.think)
    if (!allowed.some((m) => m.id === model)) {
      const fallback = allowed.find((m) => m.id === defaultModelRef.current) || allowed[0]
      setModel(fallback ? fallback.id : '')
    }
  }

  useEffect(() => {
    api
      .voiceStatus()
      .then((s) => setVoiceReady(s.asr_ready))
      .catch(() => setVoiceReady(false))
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
        if (r.default) setModel(r.default)
      })
      .catch(() => {})
    api
      .voices()
      .then((r) => setVoices((r.voices || []).map((v) => ({ value: v.id, label: v.name }))))
      .catch(() => {})
    return () => {
      if (wsRef.current) wsRef.current.close()
    }
  }, [])

  useEffect(() => {
    sessionRef.current = session
    revealRef.current = reveal
    voiceRef.current = voice
    modelRef.current = model
    thinkingRef.current = thinking
  }, [session, reveal, voice, model, thinking])

  const start = async () => {
    setLoading(true)
    try {
      const s = await api.startSession({ scene_key: scene || null })
      setSession(s)
      setMessages([])
      setEnded(false)
      setOutcome(null)
      setReport(null)
      setLastState(null)
      message.success(`开始陪练：${s.display_name}（${s.personality_name} · ${s.scene_name}）`)
    } catch (e) {
      message.error('开局失败：' + e.message)
    } finally {
      setLoading(false)
    }
  }

  const send = async () => {
    const content = input.trim()
    if (!content || !session) return
    setInput('')
    setMessages((m) => [...m, { role: 'sales', content }])
    setLoading(true)
    try {
      const r = await api.sendMessage(session.id, content, reveal, model, thinking)
      setMessages((m) => [
        ...m,
        { role: 'customer', content: r.reply, strategy: r.strategy, blocked: r.blocked },
      ])
      if (r.hidden_state) setLastState(r.hidden_state)
      if (r.ended) {
        setEnded(true)
        setOutcome(r.outcome)
      }
    } catch (e) {
      message.error('发送失败：' + e.message)
    } finally {
      setLoading(false)
    }
  }

  const evaluate = async () => {
    setLoading(true)
    try {
      const rep = await api.evaluate(session.id)
      setReport(rep)
      message.success('战报已生成')
    } catch (e) {
      message.error('评估失败：' + e.message)
    } finally {
      setLoading(false)
    }
  }

  const endLocal = async () => {
    if (!session) return
    setLoading(true)
    try {
      const s = await api.endSession(session.id)
      setEnded(true)
      setOutcome(s.outcome)
      message.success('本局已结束，可生成战报')
    } catch (e) {
      message.error('结束失败：' + e.message)
    } finally {
      setLoading(false)
    }
  }

  const playAudioChunks = (chunks) => {
    if (!chunks || chunks.length === 0) return
    try {
      const parts = chunks.map((b64) => Uint8Array.from(atob(b64), (c) => c.charCodeAt(0)))
      const blob = new Blob(parts, { type: 'audio/mpeg' })
      const audio = new Audio(URL.createObjectURL(blob))
      audio.play().catch(() => {})
    } catch (e) {
      /* ignore */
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
        if (msg.type === 'asr') {
          setMessages((m) => [...m, { role: 'sales', content: msg.text }])
        } else if (msg.type === 'reply_text') {
          audioChunksRef.current = []
          setMessages((m) => [
            ...m,
            { role: 'customer', content: msg.reply, strategy: msg.strategy, blocked: msg.blocked },
          ])
          if (msg.hidden_state) setLastState(msg.hidden_state)
          if (msg.ended) {
            setEnded(true)
            setOutcome(msg.outcome)
          }
        } else if (msg.type === 'audio_chunk') {
          audioChunksRef.current.push(msg.audio)
        } else if (msg.type === 'reply_done') {
          playAudioChunks(audioChunksRef.current)
          audioChunksRef.current = []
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
    if (!session || ended) return
    let ws
    try {
      ws = await ensureWs()
    } catch (e) {
      message.error('语音通道连接失败，请使用文字对练。')
      return
    }
    setRecording(true)
    recStart.current = Date.now()
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true })
      const recorder = new MediaRecorder(stream)
      recorderRef.current = recorder
      // 通知服务端开始接收音频分片（流式上行）
      ws.send(
        JSON.stringify({
          type: 'audio_start',
          session_id: sessionRef.current.id,
          format: 'webm',
          voice: voiceRef.current,
          reveal: revealRef.current,
          model: modelRef.current,
          thinking: thinkingRef.current,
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
      recorder.start(250) // 每 250ms 产出一帧，边录边传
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
    recorder.stop() // 触发 onstop -> 发送 audio_end
  }

  return (
    <div>
      <Card>
        <Space wrap>
          <span>场景：</span>
          <Select value={scene} onChange={setScene} options={scenes} style={{ width: 140 }} />
          <span>模型：</span>
          <Select
            value={model}
            onChange={setModel}
            options={modelOptions}
            style={{ width: 180 }}
            placeholder="默认主力"
          />
          <span>思考：</span>
          <Switch checked={thinking} onChange={onToggleThinking} />
          <span>音色：</span>
          <Select
            value={voice}
            onChange={setVoice}
            options={voices}
            style={{ width: 160 }}
            placeholder="默认音色"
          />
          <span>教学模式（看隐藏状态）：</span>
          <Switch checked={reveal} onChange={setReveal} />
          <Button type="primary" loading={loading} onClick={start}>
            {session ? '重新开始' : '开始陪练'}
          </Button>
          {session && (
            <Tag color="purple">
              客户：{session.display_name} · {session.personality_name} · {session.scene_name}
            </Tag>
          )}
          {ended && (
            <Tag color={OUTCOME[outcome]?.color}>本局结束：{OUTCOME[outcome]?.label}</Tag>
          )}
          <Tag color={voiceReady ? 'green' : 'default'}>
            语音：{voiceReady ? '实时(ASR/TTS 已接入)' : '占位(将自动降级为文字)'}
          </Tag>
        </Space>
      </Card>

      {!session ? (
        <Card style={{ marginTop: 16 }}>
          <Empty description="点击「开始陪练」生成一位 AI 客户，开始多轮对练" />
        </Card>
      ) : (
        <Card style={{ marginTop: 16 }} bodyStyle={{ display: 'flex', gap: 16 }}>
          <div style={{ flex: 1 }}>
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
              {messages.length === 0 && <Empty description="向客户开口吧" />}
              {messages.map((m, i) => (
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
                      background: m.role === 'sales' ? '#7c1f2b' : '#fff',
                      color: m.role === 'sales' ? '#fff' : '#000',
                      border: m.role === 'sales' ? 'none' : '1px solid #eee',
                    }}
                  >
                    {m.role === 'customer' && m.strategy && (
                      <Tag style={{ marginBottom: 4 }}>{m.strategy}</Tag>
                    )}
                    <div>{m.content}</div>
                  </div>
                </div>
              ))}
            </div>

            <Space.Compact style={{ width: '100%', marginTop: 12 }}>
              <Input
                placeholder={ended ? '本局已结束' : '输入你的销售话术…'}
                value={input}
                disabled={ended}
                onChange={(e) => setInput(e.target.value)}
                onPressEnter={send}
              />
              <Button
                icon={<AudioOutlined />}
                danger={recording}
                disabled={ended}
                onMouseDown={voiceDown}
                onMouseUp={voiceUp}
                onMouseLeave={voiceUp}
              >
                {recording ? '松开结束' : '按住说话'}
              </Button>
              <Button type="primary" icon={<SendOutlined />} disabled={ended} loading={loading} onClick={send}>
                发送
              </Button>
            </Space.Compact>

            {session && !ended && (
              <Tooltip title="建议进行 ≥6 轮再结束，评分更可靠（不强制）">
                <Button style={{ marginTop: 12 }} onClick={endLocal} loading={loading}>
                  结束本局
                </Button>
              </Tooltip>
            )}
            {ended && (
              <Button type="primary" ghost style={{ marginTop: 12 }} onClick={evaluate} loading={loading}>
                生成战报
              </Button>
            )}
          </div>

          {reveal && lastState && (
            <div style={{ width: 200 }}>
              <Descriptions title="隐藏状态" column={1} size="small" bordered>
                <Descriptions.Item label="信任">{lastState.trust}</Descriptions.Item>
                <Descriptions.Item label="情绪">{lastState.emotion}</Descriptions.Item>
                <Descriptions.Item label="购买意愿">{lastState.purchase_intent}</Descriptions.Item>
                <Descriptions.Item label="异议栈">
                  {(lastState.objection_stack || []).join('、') || '无'}
                </Descriptions.Item>
              </Descriptions>
            </div>
          )}
        </Card>
      )}

      {report && (
        <>
          <Divider>复盘战报</Divider>
          <ReportView report={report} />
        </>
      )}
    </div>
  )
}
