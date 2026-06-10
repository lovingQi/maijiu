import { useEffect, useState } from 'react'
import { Card, Input, Button, Space, Collapse, Tag, Typography, message, Divider } from 'antd'
import { ThunderboltOutlined } from '@ant-design/icons'
import { api } from '../api.js'

const { Paragraph, Text } = Typography

// 服务展示名；shared=true 表示可被「SiliconFlow 共享 key」一键填充
const SERVICE_META = {
  llm_primary: { label: 'LLM 主力', shared: true },
  llm_fallback: { label: 'LLM 备用（降级）', shared: true },
  llm_catalog: { label: 'LLM 模型菜单', shared: true, modelLabel: '模型菜单（LLM_CATALOG，逗号分隔）' },
  llm_official: { label: 'LLM 官方 DeepSeek（独立 key）', shared: false },
  embedding: { label: 'Embedding 向量', shared: true },
  rerank: { label: 'Rerank 重排', shared: true },
  asr: { label: '语音识别 ASR', shared: true },
  tts: { label: '语音合成 TTS', shared: true },
}

export default function KeyAdminPage() {
  const [items, setItems] = useState([])
  const [loading, setLoading] = useState(false)
  const [saving, setSaving] = useState(false)
  const [sharedKey, setSharedKey] = useState('')
  const [testing, setTesting] = useState({})
  const [results, setResults] = useState({})

  const load = async () => {
    setLoading(true)
    try {
      const r = await api.getKeys()
      setItems(r.items || [])
    } catch (e) {
      message.error('加载失败：' + e.message)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    load()
  }, [])

  const updateField = (service, field, value) => {
    setItems((prev) => prev.map((it) => (it.service === service ? { ...it, [field]: value } : it)))
  }

  const fillShared = () => {
    if (!sharedKey) {
      message.warning('请先填写共享 key')
      return
    }
    setItems((prev) =>
      prev.map((it) => (SERVICE_META[it.service]?.shared ? { ...it, key: sharedKey } : it)),
    )
    message.success('已填充到全部 SiliconFlow 项（官方 DeepSeek 除外），可逐项调整后保存')
  }

  const testOne = async (service) => {
    const it = items.find((x) => x.service === service)
    if (!it) return
    setTesting((p) => ({ ...p, [service]: true }))
    try {
      const r = await api.testKey(it)
      setResults((p) => ({ ...p, [service]: r }))
    } catch (e) {
      setResults((p) => ({ ...p, [service]: { ok: false, detail: e.message } }))
    } finally {
      setTesting((p) => ({ ...p, [service]: false }))
    }
  }

  const save = async () => {
    setSaving(true)
    try {
      const r = await api.saveKeys(items)
      setItems(r.items || [])
      message.success('已保存并即时生效')
    } catch (e) {
      message.error('保存失败：' + e.message)
    } finally {
      setSaving(false)
    }
  }

  return (
    <Card
      title="密钥管理"
      loading={loading}
      extra={
        <Button type="primary" loading={saving} onClick={save}>
          保存并生效
        </Button>
      }
    >
      <Paragraph type="secondary">
        管理外部 AI 服务的 API Key（LLM / Embedding / Rerank / 语音）。保存后立即生效，无需重启；
        同时写回服务器 <Text code>.env</Text>，重启后依然保留。
      </Paragraph>

      <Space.Compact style={{ width: '100%', maxWidth: 640 }}>
        <Input
          placeholder="SiliconFlow 共享 key（一键填充除官方 DeepSeek 外的所有项）"
          value={sharedKey}
          onChange={(e) => setSharedKey(e.target.value)}
        />
        <Button onClick={fillShared}>填充共享 key</Button>
      </Space.Compact>

      <Divider />

      <Space direction="vertical" size="middle" style={{ width: '100%' }}>
        {items.map((it) => {
          const meta = SERVICE_META[it.service] || { label: it.service }
          const res = results[it.service]
          return (
            <Card key={it.service} type="inner" size="small" title={meta.label}>
              <Space direction="vertical" style={{ width: '100%' }}>
                <Input
                  addonBefore="API Key"
                  placeholder="sk-..."
                  value={it.key}
                  onChange={(e) => updateField(it.service, 'key', e.target.value)}
                />
                <Collapse
                  ghost
                  items={[
                    {
                      key: 'adv',
                      label: '高级（Base URL / 模型）',
                      children: (
                        <Space direction="vertical" style={{ width: '100%' }}>
                          <Input
                            addonBefore="Base URL"
                            value={it.base_url}
                            onChange={(e) => updateField(it.service, 'base_url', e.target.value)}
                          />
                          <Input
                            addonBefore={meta.modelLabel || '模型'}
                            value={it.model}
                            onChange={(e) => updateField(it.service, 'model', e.target.value)}
                          />
                        </Space>
                      ),
                    },
                  ]}
                />
                <Space>
                  <Button
                    size="small"
                    icon={<ThunderboltOutlined />}
                    loading={testing[it.service]}
                    onClick={() => testOne(it.service)}
                  >
                    测试连接
                  </Button>
                  {res && (
                    <Tag color={res.ok ? 'success' : 'error'}>
                      {res.ok ? '可用' : '失败'}
                      {res.detail ? `：${res.detail}` : ''}
                    </Tag>
                  )}
                </Space>
              </Space>
            </Card>
          )
        })}
      </Space>
    </Card>
  )
}
