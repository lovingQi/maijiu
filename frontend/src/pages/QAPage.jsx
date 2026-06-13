import { useEffect, useRef, useState } from 'react'
import { Card, Input, Button, List, Typography, Tag, message, Empty, Switch, Space, Select } from 'antd'
import { api } from '../api.js'
import useIsMobile from '../hooks/useIsMobile.js'

const { TextArea } = Input
const { Paragraph, Text } = Typography

export default function QAPage() {
  const isMobile = useIsMobile()
  const [question, setQuestion] = useState('')
  const [trace, setTrace] = useState(false)
  const [loading, setLoading] = useState(false)
  const [result, setResult] = useState(null)
  const [modelItems, setModelItems] = useState([])
  const [model, setModel] = useState('')
  const [thinking, setThinking] = useState(false)
  const defaultModelRef = useRef('')

  const modelOptions = modelItems
    .filter((m) => !thinking || m.think)
    .map((m) => ({
      value: m.id,
      label: m.id === defaultModelRef.current ? `${m.name}（默认）` : m.name,
    }))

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
      .models()
      .then((r) => {
        setModelItems(r.items || [])
        defaultModelRef.current = r.default || ''
        if (r.default) setModel(r.default)
      })
      .catch(() => {})
  }, [])

  const ask = async () => {
    const q = question.trim()
    if (!q) return
    setLoading(true)
    try {
      const r = await api.ask(q, trace, model, thinking)
      setResult(r)
    } catch (e) {
      message.error('提问失败：' + e.message)
    } finally {
      setLoading(false)
    }
  }

  return (
    <div>
      <Card title="物料问答（基于知识底座）">
        <TextArea
          rows={3}
          placeholder="例如：飞天茅台的香型和度数是多少？"
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
        />
        <Space
          wrap
          direction={isMobile ? 'vertical' : 'horizontal'}
          style={{ marginTop: 12, width: isMobile ? '100%' : undefined }}
        >
          <Button type="primary" loading={loading} onClick={ask} block={isMobile}>
            提问
          </Button>
          <span>模型：</span>
          <Select
            value={model}
            onChange={setModel}
            options={modelOptions}
            style={{ width: isMobile ? '100%' : 180 }}
            placeholder="默认主力"
          />
          <span>思考：</span>
          <Switch checked={thinking} onChange={onToggleThinking} />
          <span>显示推理轨迹：</span>
          <Switch checked={trace} onChange={setTrace} />
        </Space>
      </Card>

      <Card style={{ marginTop: 16 }} title="回答">
        {!result ? (
          <Empty description="提交问题后显示答案与依据" />
        ) : (
          <div>
            {result.blocked && <Tag color="red">内容安全拦截</Tag>}
            <Tag color={result.grounded ? 'green' : 'orange'}>
              {result.grounded ? '基于知识库取证' : '证据不足'}
            </Tag>
            <Paragraph style={{ marginTop: 12, whiteSpace: 'pre-wrap' }}>{result.answer}</Paragraph>

            {result.sources?.length > 0 && (
              <>
                <Text strong>依据来源：</Text>
                <List
                  size="small"
                  dataSource={result.sources}
                  renderItem={(s) => (
                    <List.Item>
                      <Tag>#{s.item_id}</Tag>
                      {s.title}
                    </List.Item>
                  )}
                />
              </>
            )}

            {trace && result.trace?.length > 0 && (
              <pre
                style={{
                  marginTop: 12,
                  background: '#f6f6f6',
                  padding: 12,
                  borderRadius: 6,
                  fontSize: 12,
                }}
              >
                {JSON.stringify(result.trace, null, 2)}
              </pre>
            )}
          </div>
        )}
      </Card>
    </div>
  )
}
