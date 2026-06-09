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
} from 'antd'
import { AudioOutlined, SendOutlined } from '@ant-design/icons'
import { api } from '../api.js'
import ReportView from '../components/ReportView.jsx'

const SCENES = [
  { value: '', label: '随机场景' },
  { value: 'store_reception', label: '门店接待' },
  { value: 'dealer_negotiation', label: '经销商谈判' },
]

const OUTCOME = {
  deal: { color: 'success', label: '成交' },
  no_deal: { color: 'error', label: '未成交' },
  undecided: { color: 'default', label: '未决' },
}

export default function PracticePage() {
  const [scene, setScene] = useState('')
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
  const chunksRef = useRef([])
  const sessionRef = useRef(null)
  const revealRef = useRef(true)

  useEffect(() => {
    api
      .voiceStatus()
      .then((s) => setVoiceReady(s.asr_ready))
      .catch(() => setVoiceReady(false))
    return () => {
      if (wsRef.current) wsRef.current.close()
    }
  }, [])

  useEffect(() => {
    sessionRef.current = session
    revealRef.current = reveal
  }, [session, reveal])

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
      const r = await api.sendMessage(session.id, content, reveal)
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

  const ensureWs = () =>
    new Promise((resolve, reject) => {
      const ws = wsRef.current
      if (ws && ws.readyState === WebSocket.OPEN) return resolve(ws)
      const proto = location.protocol === 'https:' ? 'wss' : 'ws'
      const sock = new WebSocket(`${proto}://${location.host}/api/voice/ws`)
      sock.onopen = () => resolve(sock)
      sock.onerror = (e) => reject(e)
      sock.onmessage = (ev) => {
        const msg = JSON.parse(ev.data)
        if (msg.type === 'asr') {
          setMessages((m) => [...m, { role: 'sales', content: msg.text }])
        } else if (msg.type === 'reply') {
          setMessages((m) => [
            ...m,
            { role: 'customer', content: msg.reply, strategy: msg.strategy, blocked: msg.blocked },
          ])
          if (msg.hidden_state) setLastState(msg.hidden_state)
          if (msg.ended) {
            setEnded(true)
            setOutcome(msg.outcome)
          }
          if (msg.audio) {
            try {
              new Audio('data:audio/mpeg;base64,' + msg.audio).play()
            } catch (e) {
              /* ignore */
            }
          }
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
    setRecording(true)
    recStart.current = Date.now()
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true })
      const recorder = new MediaRecorder(stream)
      chunksRef.current = []
      recorder.ondataavailable = (e) => e.data.size > 0 && chunksRef.current.push(e.data)
      recorder.onstop = () => stream.getTracks().forEach((t) => t.stop())
      recorderRef.current = recorder
      recorder.start()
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
    recorder.onstop = () => {
      const blob = new Blob(chunksRef.current, { type: 'audio/webm' })
      const reader = new FileReader()
      reader.onloadend = async () => {
        const b64 = String(reader.result).split(',')[1]
        try {
          const ws = await ensureWs()
          ws.send(
            JSON.stringify({
              type: 'audio',
              session_id: sessionRef.current.id,
              audio: b64,
              format: 'webm',
              reveal: revealRef.current,
            }),
          )
        } catch (e) {
          message.error('语音通道连接失败，请使用文字对练。')
        }
      }
      reader.readAsDataURL(blob)
    }
  }

  return (
    <div>
      <Card>
        <Space wrap>
          <span>场景：</span>
          <Select value={scene} onChange={setScene} options={SCENES} style={{ width: 140 }} />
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
