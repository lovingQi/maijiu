import { useEffect, useState } from 'react'
import { Card, Input, Button, Space, Collapse, Tag, Typography, message, Divider, Switch } from 'antd'
import { ThunderboltOutlined } from '@ant-design/icons'
import { api } from '../api.js'
import useIsMobile from '../hooks/useIsMobile.js'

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
  const isMobile = useIsMobile()
  const [items, setItems] = useState([])
  const [loading, setLoading] = useState(false)
  const [saving, setSaving] = useState(false)
  const [sharedKey, setSharedKey] = useState('')
  const [testing, setTesting] = useState({})
  const [results, setResults] = useState({})
  const [catalog, setCatalog] = useState([])
  const [catalogDefault, setCatalogDefault] = useState('')
  const [catSaving, setCatSaving] = useState(false)

  const load = async () => {
    setLoading(true)
    try {
      const [r, c] = await Promise.all([api.getKeys(), api.getCatalog()])
      setItems(r.items || [])
      setCatalog(c.items || [])
      setCatalogDefault(c.default || '')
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

  const updateCatalogRow = (idx, patch) =>
    setCatalog((prev) => prev.map((row, i) => (i === idx ? { ...row, ...patch } : row)))

  const addCatalogRow = () => setCatalog((prev) => [...prev, { id: '', think: false }])

  const removeCatalogRow = (idx) => setCatalog((prev) => prev.filter((_, i) => i !== idx))

  const saveCatalog = async () => {
    const seen = new Set()
    const clean = []
    for (const row of catalog) {
      const id = (row.id || '').trim()
      if (!id || seen.has(id)) continue
      seen.add(id)
      clean.push({ id, think: !!row.think })
    }
    setCatSaving(true)
    try {
      await api.saveCatalog(clean, catalogDefault || null)
      await load()
      message.success('模型菜单已保存并生效')
    } catch (e) {
      message.error('保存失败：' + e.message)
    } finally {
      setCatSaving(false)
    }
  }

  const renderCatalog = () => (
    <div style={{ border: '1px solid #f0f0f0', borderRadius: 6, padding: 12 }}>
      <div style={{ marginBottom: 8 }}>
        <Text strong>可选模型清单</Text>{' '}
        <Text type="secondary" style={{ fontSize: 12 }}>
          仅填模型 ID（共用上方 Key / Base URL）；保存后在陪练/问答的模型下拉中可选。
        </Text>
      </div>
      <Space direction="vertical" style={{ width: '100%' }} size="small">
        {catalog.length === 0 && <Text type="secondary">暂无模型，点击下方“添加模型”。</Text>}
        {catalog.map((row, idx) => (
          <Space key={idx} wrap>
            <Input
              placeholder="模型 ID，如 deepseek-ai/DeepSeek-V4-Pro"
              value={row.id}
              onChange={(e) => updateCatalogRow(idx, { id: e.target.value })}
              style={{ width: isMobile ? '100%' : 320 }}
            />
            <span>思考</span>
            <Switch checked={!!row.think} onChange={(v) => updateCatalogRow(idx, { think: v })} />
            {catalogDefault && catalogDefault === (row.id || '').trim() ? (
              <Tag color="blue">默认主力</Tag>
            ) : (
              <Button
                size="small"
                disabled={!(row.id || '').trim()}
                onClick={() => setCatalogDefault((row.id || '').trim())}
              >
                设为默认
              </Button>
            )}
            <Button size="small" danger onClick={() => removeCatalogRow(idx)}>
              删除
            </Button>
          </Space>
        ))}
      </Space>
      <Space style={{ marginTop: 12 }}>
        <Button onClick={addCatalogRow}>+ 添加模型</Button>
        <Button type="primary" loading={catSaving} onClick={saveCatalog}>
          保存模型菜单
        </Button>
      </Space>
    </div>
  )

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
                      label:
                        it.service === 'llm_catalog' ? '高级（Base URL）' : '高级（Base URL / 模型）',
                      children: (
                        <Space direction="vertical" style={{ width: '100%' }}>
                          <Input
                            addonBefore="Base URL"
                            value={it.base_url}
                            onChange={(e) => updateField(it.service, 'base_url', e.target.value)}
                          />
                          {it.service !== 'llm_catalog' && (
                            <Input
                              addonBefore={meta.modelLabel || '模型'}
                              value={it.model}
                              onChange={(e) => updateField(it.service, 'model', e.target.value)}
                            />
                          )}
                        </Space>
                      ),
                    },
                  ]}
                />
                {it.service === 'llm_catalog' && renderCatalog()}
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
