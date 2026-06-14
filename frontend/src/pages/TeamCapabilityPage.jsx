import { useEffect, useState } from 'react'
import {
  Card,
  Tag,
  Button,
  Space,
  Select,
  InputNumber,
  Input,
  Progress,
  Drawer,
  Row,
  Col,
  Statistic,
  message,
} from 'antd'
import { api } from '../api.js'
import { PERSONALITY_OPTIONS } from '../constants.js'
import RadarChart from '../components/RadarChart.jsx'
import CapabilityTrend from '../components/CapabilityTrend.jsx'
import ResponsiveTable from '../components/ResponsiveTable.jsx'
import UserBadge from '../components/UserBadge.jsx'
import useIsMobile from '../hooks/useIsMobile.js'

const STATUS = {
  open: { color: 'processing', label: '进行中' },
  completed: { color: 'success', label: '已完成' },
  cancelled: { color: 'default', label: '已取消' },
}

export default function TeamCapabilityPage() {
  const isMobile = useIsMobile()
  const [team, setTeam] = useState({ members: [], distribution: [] })
  const [loading, setLoading] = useState(false)
  const [sales, setSales] = useState([])
  const [scenes, setScenes] = useState([])
  const [personalities, setPersonalities] = useState(PERSONALITY_OPTIONS)
  const [dims, setDims] = useState([])
  const [assignments, setAssignments] = useState([])

  // 指派表单
  const [form, setForm] = useState({
    sales_username: undefined,
    scene: undefined,
    personality: undefined,
    target_dims: [],
    required_count: 3,
    language: 'zh',
    note: '',
  })
  const [saving, setSaving] = useState(false)

  // 学员档案抽屉
  const [drawer, setDrawer] = useState(false)
  const [profile, setProfile] = useState(null)

  const teamMap = (() => {
    const m = {}
    ;(team.distribution || []).forEach((d) => (m[d.key] = d.avg))
    return m
  })()

  const loadTeam = async () => {
    setLoading(true)
    try {
      const t = await api.getTeamCapability()
      setTeam(t)
    } catch (e) {
      message.error('加载团队视图失败：' + e.message)
    } finally {
      setLoading(false)
    }
  }

  const loadAssignments = async () => {
    try {
      const a = await api.listAssignments()
      setAssignments(a.items || [])
    } catch (e) {
      message.error('加载指派失败：' + e.message)
    }
  }

  useEffect(() => {
    loadTeam()
    loadAssignments()
    api.getCapabilitySales().then((r) => setSales(r.items || [])).catch(() => setSales([]))
    api.scenes().then((r) => setScenes(r || [])).catch(() => setScenes([]))
    api
      .listPersonalityDefs()
      .then((r) => setPersonalities((r || []).map((p) => ({ value: p.key, label: p.name }))))
      .catch(() => {})
    api.listDimensions().then((r) => setDims(r || [])).catch(() => setDims([]))
  }, [])

  const openProfile = async (username) => {
    setProfile(null)
    setDrawer(true)
    try {
      const p = await api.getCapabilityProfileOf(username)
      setProfile(p)
    } catch (e) {
      message.error('加载档案失败：' + e.message)
    }
  }

  const submit = async () => {
    if (!form.sales_username || !form.scene || !form.personality) {
      message.warning('请选择学员、场景与性格')
      return
    }
    setSaving(true)
    try {
      await api.createAssignment(form)
      message.success('已下发定向训练')
      setForm({ ...form, target_dims: [], note: '' })
      loadAssignments()
    } catch (e) {
      message.error('指派失败：' + e.message)
    } finally {
      setSaving(false)
    }
  }

  const cancelAssignment = async (id) => {
    try {
      await api.updateAssignment(id, { status: 'cancelled' })
      message.success('已取消')
      loadAssignments()
    } catch (e) {
      message.error('取消失败：' + e.message)
    }
  }

  const memberColumns = [
    {
      title: '排名',
      width: 64,
      render: (_, __, i) => i + 1,
    },
    {
      title: '学员',
      dataIndex: 'username',
      render: (u) => <UserBadge username={u} size={22} onClick={() => openProfile(u)} style={{ color: '#7c1f2b' }} />,
    },
    { title: '局数', dataIndex: 'sessions', width: 70, sorter: (a, b) => a.sessions - b.sessions },
    {
      title: '成交率',
      dataIndex: 'deal_rate',
      width: 90,
      sorter: (a, b) => a.deal_rate - b.deal_rate,
      render: (v) => `${Math.round((v || 0) * 100)}%`,
    },
    { title: '过程力', dataIndex: 'process_avg', width: 80, sorter: (a, b) => a.process_avg - b.process_avg },
    { title: '软实力', dataIndex: 'soft_avg', width: 80, sorter: (a, b) => a.soft_avg - b.soft_avg },
    { title: '成交分', dataIndex: 'deal_avg', width: 80, sorter: (a, b) => a.deal_avg - b.deal_avg },
    {
      title: '综合',
      dataIndex: 'overall',
      width: 80,
      defaultSortOrder: 'descend',
      sorter: (a, b) => a.overall - b.overall,
      render: (v) => <strong>{v}</strong>,
    },
  ]

  const distColumns = [
    { title: '能力维度', dataIndex: 'name', width: 120 },
    {
      title: '分组',
      dataIndex: 'group',
      width: 90,
      render: (g) => <Tag color={g === 'process' ? 'geekblue' : 'green'}>{g === 'process' ? '过程力' : '软实力'}</Tag>,
    },
    {
      title: '团队均值',
      dataIndex: 'avg',
      render: (v) => <Progress percent={Math.round(v)} size="small" />,
    },
    {
      title: '区间(最低~最高)',
      width: 140,
      render: (_, row) => `${row.min} ~ ${row.max}`,
    },
  ]

  const assignColumns = [
    { title: '学员', dataIndex: 'sales_username', width: 130, render: (u) => <UserBadge username={u} size={22} /> },
    { title: '场景', dataIndex: 'scene_name', width: 100 },
    { title: '性格', dataIndex: 'personality_name', width: 100 },
    {
      title: '目标维度',
      render: (_, row) => (row.target_dims || []).map((k) => <Tag key={k}>{k}</Tag>),
    },
    {
      title: '进度',
      width: 120,
      render: (_, row) => `${row.progress}/${row.required_count}`,
    },
    {
      title: '状态',
      dataIndex: 'status',
      width: 90,
      render: (s) => <Tag color={STATUS[s]?.color}>{STATUS[s]?.label || s}</Tag>,
    },
    {
      title: '操作',
      width: 90,
      render: (_, row) =>
        row.status === 'open' ? (
          <Button size="small" danger onClick={() => cancelAssignment(row.id)}>
            取消
          </Button>
        ) : (
          '-'
        ),
    },
  ]

  return (
    <div>
      <Card title="团队能力排行榜" loading={loading} extra={<Button onClick={loadTeam}>刷新</Button>}>
        <ResponsiveTable rowKey="username" dataSource={team.members} columns={memberColumns} size="small" pagination={false} />
      </Card>

      <Card title="团队能力分布" style={{ marginTop: 16 }}>
        <ResponsiveTable rowKey="key" dataSource={team.distribution} columns={distColumns} size="small" pagination={false} />
      </Card>

      <Card title="下发定向训练" style={{ marginTop: 16 }}>
        <Space
          wrap
          align="start"
          direction={isMobile ? 'vertical' : 'horizontal'}
          style={isMobile ? { width: '100%' } : undefined}
        >
          <Select
            placeholder="学员"
            showSearch
            style={{ width: isMobile ? '100%' : 150 }}
            value={form.sales_username}
            onChange={(v) => setForm({ ...form, sales_username: v })}
            options={sales.map((s) => ({ value: s, label: s }))}
          />
          <Select
            placeholder="场景"
            style={{ width: isMobile ? '100%' : 140 }}
            value={form.scene}
            onChange={(v) => setForm({ ...form, scene: v })}
            options={scenes.map((s) => ({ value: s.key, label: s.name }))}
          />
          <Select
            placeholder="性格"
            style={{ width: isMobile ? '100%' : 140 }}
            value={form.personality}
            onChange={(v) => setForm({ ...form, personality: v })}
            options={personalities}
          />
          <Select
            mode="multiple"
            placeholder="目标维度"
            style={isMobile ? { width: '100%' } : { minWidth: 220 }}
            value={form.target_dims}
            onChange={(v) => setForm({ ...form, target_dims: v })}
            options={dims.map((d) => ({ value: d.key, label: d.name }))}
          />
          <InputNumber
            min={1}
            max={50}
            value={form.required_count}
            onChange={(v) => setForm({ ...form, required_count: v || 1 })}
            addonBefore="局数"
            style={{ width: isMobile ? '100%' : 130 }}
          />
          <Select
            style={{ width: isMobile ? '100%' : 110 }}
            value={form.language}
            onChange={(v) => setForm({ ...form, language: v })}
            options={[
              { value: 'zh', label: '中文' },
              { value: 'es', label: '西班牙语' },
            ]}
          />
          <Input
            placeholder="备注（可选）"
            style={{ width: isMobile ? '100%' : 220 }}
            value={form.note}
            onChange={(e) => setForm({ ...form, note: e.target.value })}
          />
          <Button type="primary" loading={saving} onClick={submit} block={isMobile}>
            下发
          </Button>
        </Space>
      </Card>

      <Card title="指派记录" style={{ marginTop: 16 }} extra={<Button onClick={loadAssignments}>刷新</Button>}>
        <ResponsiveTable rowKey="id" dataSource={assignments} columns={assignColumns} size="small" pagination={false} />
      </Card>

      <Drawer title={profile ? `能力档案 · ${profile.username}` : '能力档案'} open={drawer} width={isMobile ? '100%' : 720} onClose={() => setDrawer(false)}>
        {profile && (
          <>
            <Row gutter={16}>
              <Col xs={12} md={6}>
                <Statistic title="局数" value={profile.sessions} />
              </Col>
              <Col xs={12} md={6}>
                <Statistic title="成交率" value={Math.round((profile.deal_rate || 0) * 100)} suffix="%" />
              </Col>
              <Col xs={12} md={6}>
                <Statistic title="过程力" value={profile.process_avg} />
              </Col>
              <Col xs={12} md={6}>
                <Statistic title="软实力" value={profile.soft_avg} />
              </Col>
            </Row>
            <Card size="small" title="能力雷达（对照团队平均）" style={{ marginTop: 16 }}>
              <RadarChart data={profile.dimensions || []} compareMap={teamMap} />
            </Card>
            <Card size="small" title="能力趋势（最近 20 局）" style={{ marginTop: 16 }}>
              <CapabilityTrend trend={profile.trend || []} />
            </Card>
          </>
        )}
      </Drawer>
    </div>
  )
}
