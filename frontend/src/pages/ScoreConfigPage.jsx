import { useEffect, useState } from 'react'
import {
  Card,
  InputNumber,
  Switch,
  Button,
  Space,
  Divider,
  Input,
  Tag,
  message,
} from 'antd'
import { api } from '../api.js'
import ResponsiveTable from '../components/ResponsiveTable.jsx'
import useIsMobile from '../hooks/useIsMobile.js'

const GROUP = { process: { color: 'blue', label: '过程力' }, soft: { color: 'green', label: '软实力' } }

export default function ScoreConfigPage() {
  const isMobile = useIsMobile()
  const [dims, setDims] = useState([])
  const [loading, setLoading] = useState(false)
  const [deal, setDeal] = useState(null)
  const [dealText, setDealText] = useState({ weights: '', scene_weight: '', personality_weight: '' })
  const [thresholds, setThresholds] = useState({ deal_intent: 80, deal_trust: 60, excellent_overall: 80 })

  const load = async () => {
    setLoading(true)
    try {
      const [d, dc] = await Promise.all([api.listDimensions(), api.getDealConfig()])
      setDims(d)
      setDeal(dc)
      setDealText({
        weights: JSON.stringify(dc.weights || {}, null, 2),
        scene_weight: JSON.stringify(dc.scene_weight || {}, null, 2),
        personality_weight: JSON.stringify(dc.personality_weight || {}, null, 2),
      })
      setThresholds({
        deal_intent: dc.thresholds?.deal_intent ?? 80,
        deal_trust: dc.thresholds?.deal_trust ?? 60,
        excellent_overall: dc.thresholds?.excellent_overall ?? 80,
      })
    } catch (e) {
      message.error('加载失败：' + e.message)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    load()
  }, [])

  const seed = async () => {
    try {
      await api.seedDimensions()
      message.success('已初始化默认维度')
      load()
    } catch (e) {
      message.error('初始化失败：' + e.message)
    }
  }

  const setLocal = (key, patch) =>
    setDims((rows) => rows.map((r) => (r.key === key ? { ...r, ...patch } : r)))

  const saveWeight = async (row) => {
    try {
      await api.updateDimension(row.key, { weight: row.weight })
      message.success(`已保存「${row.name}」权重`)
    } catch (e) {
      message.error('保存失败：' + e.message)
    }
  }

  const toggleActive = async (row, active) => {
    setLocal(row.key, { active })
    try {
      await api.updateDimension(row.key, { active })
    } catch (e) {
      message.error('保存失败：' + e.message)
      setLocal(row.key, { active: !active })
    }
  }

  const saveDeal = async () => {
    let body
    try {
      body = {
        weights: JSON.parse(dealText.weights || '{}'),
        scene_weight: JSON.parse(dealText.scene_weight || '{}'),
        personality_weight: JSON.parse(dealText.personality_weight || '{}'),
        thresholds: {
          deal_intent: Number(thresholds.deal_intent),
          deal_trust: Number(thresholds.deal_trust),
          excellent_overall: Number(thresholds.excellent_overall),
        },
      }
    } catch (e) {
      message.error('JSON 格式有误，请检查')
      return
    }
    try {
      await api.updateDealConfig(body)
      message.success('成交配置已保存')
      load()
    } catch (e) {
      message.error('保存失败：' + e.message)
    }
  }

  const columns = [
    {
      title: '分组',
      dataIndex: 'group',
      width: 90,
      render: (g) => <Tag color={GROUP[g]?.color}>{GROUP[g]?.label || g}</Tag>,
    },
    { title: '维度键', dataIndex: 'key', width: 160 },
    { title: '名称', dataIndex: 'name' },
    {
      title: '权重',
      dataIndex: 'weight',
      width: 120,
      render: (w, row) => (
        <InputNumber
          min={0}
          step={0.1}
          value={w}
          onChange={(v) => setLocal(row.key, { weight: v })}
        />
      ),
    },
    {
      title: '启用',
      dataIndex: 'active',
      width: 80,
      render: (a, row) => <Switch checked={a} onChange={(v) => toggleActive(row, v)} />,
    },
    {
      title: '操作',
      width: 100,
      render: (_, row) => (
        <Button size="small" type="link" onClick={() => saveWeight(row)}>
          保存权重
        </Button>
      ),
    },
  ]

  return (
    <Card
      title="评分配置"
      extra={
        <Space>
          <Button onClick={load}>刷新</Button>
          <Button onClick={seed}>初始化默认</Button>
        </Space>
      }
    >
      <ResponsiveTable rowKey="key" loading={loading} dataSource={dims} columns={columns} size="small" pagination={false} />

      <Divider>成交判定阈值</Divider>
      <Space size="large" wrap>
        <div>
          <div>成交意愿线 deal_intent</div>
          <InputNumber
            min={0}
            max={100}
            value={thresholds.deal_intent}
            onChange={(v) => setThresholds((s) => ({ ...s, deal_intent: v }))}
          />
        </div>
        <div>
          <div>信任线 deal_trust</div>
          <InputNumber
            min={0}
            max={100}
            value={thresholds.deal_trust}
            onChange={(v) => setThresholds((s) => ({ ...s, deal_trust: v }))}
          />
        </div>
      </Space>

      <Divider>优秀率判定</Divider>
      <Space size="large" wrap>
        <div>
          <div>优秀分线 excellent_overall（综合分≥此值计为优秀）</div>
          <InputNumber
            min={0}
            max={100}
            value={thresholds.excellent_overall}
            onChange={(v) => setThresholds((s) => ({ ...s, excellent_overall: v }))}
          />
        </div>
      </Space>

      <Divider>成交判定权重（高级，JSON）</Divider>
      <Space align="start" wrap size="large">
        <div>
          <div>基础权重 weights</div>
          <Input.TextArea
            rows={8}
            style={{ width: isMobile ? '100%' : 240 }}
            value={dealText.weights}
            onChange={(e) => setDealText((s) => ({ ...s, weights: e.target.value }))}
          />
        </div>
        <div>
          <div>场景权重 scene_weight</div>
          <Input.TextArea
            rows={8}
            style={{ width: isMobile ? '100%' : 240 }}
            value={dealText.scene_weight}
            onChange={(e) => setDealText((s) => ({ ...s, scene_weight: e.target.value }))}
          />
        </div>
        <div>
          <div>性格权重 personality_weight</div>
          <Input.TextArea
            rows={8}
            style={{ width: isMobile ? '100%' : 240 }}
            value={dealText.personality_weight}
            onChange={(e) => setDealText((s) => ({ ...s, personality_weight: e.target.value }))}
          />
        </div>
      </Space>
      <div style={{ marginTop: 12 }}>
        <Button type="primary" onClick={saveDeal} disabled={!deal}>
          保存成交配置
        </Button>
      </div>
    </Card>
  )
}
