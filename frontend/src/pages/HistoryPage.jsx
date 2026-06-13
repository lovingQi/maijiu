import { useEffect, useState } from 'react'
import { Card, Tag, Button, Drawer, Space, Switch, Select, Tabs, Spin, Tooltip, message } from 'antd'
import { api, auth } from '../api.js'
import ReportView from '../components/ReportView.jsx'
import ConversationView from '../components/ConversationView.jsx'
import ResponsiveTable from '../components/ResponsiveTable.jsx'
import useIsMobile from '../hooks/useIsMobile.js'

const OUTCOME = {
  deal: { color: 'success', label: '成交' },
  no_deal: { color: 'error', label: '未成交' },
  undecided: { color: 'default', label: '未决' },
}
const STATUS = {
  active: { color: 'processing', label: '进行中' },
  ended: { color: 'default', label: '已结束' },
}

export default function HistoryPage() {
  const isMobile = useIsMobile()
  const canManage = ['admin', 'trainer'].includes(auth.role())
  const isAdmin = auth.role() === 'admin'
  const [data, setData] = useState([])
  const [loading, setLoading] = useState(false)
  const [viewAll, setViewAll] = useState(false)
  const [statusFilter, setStatusFilter] = useState(undefined)
  const [outcomeFilter, setOutcomeFilter] = useState(undefined)
  const [studentFilter, setStudentFilter] = useState(undefined)
  const [users, setUsers] = useState([])
  const [drawer, setDrawer] = useState(false)
  const [report, setReport] = useState(null)
  const [current, setCurrent] = useState(null)
  const [repLoading, setRepLoading] = useState(false)
  const [turns, setTurns] = useState([])
  const [turnsLoading, setTurnsLoading] = useState(false)

  const load = async () => {
    setLoading(true)
    try {
      const params = { limit: 100 }
      if (canManage && viewAll) params.all = true
      if (statusFilter) params.status = statusFilter
      if (outcomeFilter) params.outcome = outcomeFilter
      if (isAdmin && viewAll && studentFilter) params.student = studentFilter
      const r = await api.listSessions(params)
      setData(r.items)
    } catch (e) {
      message.error('加载失败：' + e.message)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    load()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [viewAll, statusFilter, outcomeFilter, studentFilter])

  useEffect(() => {
    if (isAdmin && viewAll) {
      api
        .listUsers()
        .then((r) => setUsers(r.items || []))
        .catch(() => setUsers([]))
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [viewAll])

  const openReport = async (row) => {
    setCurrent(row)
    setReport(null)
    setTurns([])
    setDrawer(true)
    setRepLoading(true)
    setTurnsLoading(true)
    api
      .getReport(row.id)
      .then((rep) => setReport(rep))
      .catch(() => setReport(null))
      .finally(() => setRepLoading(false))
    api
      .getSessionTurns(row.id)
      .then((r) => setTurns(r.items || []))
      .catch(() => setTurns([]))
      .finally(() => setTurnsLoading(false))
  }

  const [review, setReview] = useState(true)
  const evaluate = async () => {
    if (!current) return
    setRepLoading(true)
    try {
      const rep = await api.evaluate(current.id, review)
      setReport(rep)
      message.success('战报已生成')
    } catch (e) {
      message.error('评估失败：' + e.message)
    } finally {
      setRepLoading(false)
    }
  }

  const columns = [
    {
      title: '序号',
      dataIndex: 'seq',
      width: 72,
      render: (seq, row) => (
        <Tooltip title={`真实编号 #${row.id}`}>
          <span>{seq || '-'}</span>
        </Tooltip>
      ),
    },
    ...(canManage && viewAll
      ? [{ title: '学员', dataIndex: 'user_id', width: 120, render: (u) => u || '-' }]
      : []),
    { title: '场景', dataIndex: 'scene_name', width: 120 },
    { title: '性格', dataIndex: 'personality_name', width: 120 },
    { title: '客户', dataIndex: 'display_name', width: 100 },
    { title: '轮次', dataIndex: 'turn_count', width: 70 },
    {
      title: '状态',
      dataIndex: 'status',
      width: 90,
      render: (s) => <Tag color={STATUS[s]?.color}>{STATUS[s]?.label || s}</Tag>,
    },
    {
      title: '结果',
      dataIndex: 'outcome',
      width: 90,
      render: (o) => <Tag color={OUTCOME[o || 'undecided']?.color}>{OUTCOME[o || 'undecided']?.label}</Tag>,
    },
    {
      title: '开始时间',
      dataIndex: 'created_at',
      render: (t) => (t ? new Date(t).toLocaleString() : '-'),
    },
    {
      title: '操作',
      width: 110,
      render: (_, row) => (
        <Button size="small" type="link" onClick={() => openReport(row)}>
          查看战报
        </Button>
      ),
    },
  ]

  return (
    <Card
      title="我的对练记录"
      extra={
        <Space>
          {canManage && (
            <span>
              查看全部用户：
              <Switch
                checked={viewAll}
                onChange={(v) => {
                  setViewAll(v)
                  if (!v) setStudentFilter(undefined)
                }}
              />
            </span>
          )}
          <Button onClick={load}>刷新</Button>
        </Space>
      }
    >
      <Space
        wrap
        direction={isMobile ? 'vertical' : 'horizontal'}
        style={{ marginBottom: 12, width: isMobile ? '100%' : undefined }}
      >
        <Select
          placeholder="状态"
          allowClear
          style={{ width: isMobile ? '100%' : 120 }}
          value={statusFilter}
          onChange={setStatusFilter}
          options={[
            { value: 'active', label: '进行中' },
            { value: 'ended', label: '已结束' },
          ]}
        />
        <Select
          placeholder="结果"
          allowClear
          style={{ width: isMobile ? '100%' : 140 }}
          value={outcomeFilter}
          onChange={setOutcomeFilter}
          options={[
            { value: 'deal', label: '成交' },
            { value: 'no_deal', label: '未成交' },
            { value: 'undecided', label: '未决/进行中' },
          ]}
        />
        {isAdmin && viewAll && (
          <Select
            placeholder="学员"
            allowClear
            showSearch
            style={{ width: isMobile ? '100%' : 160 }}
            value={studentFilter}
            onChange={setStudentFilter}
            options={users.map((u) => ({ value: u.username, label: u.username }))}
          />
        )}
      </Space>

      <ResponsiveTable rowKey="id" loading={loading} dataSource={data} columns={columns} size="small" />

      <Drawer
        title={current ? `会话 #${current.id}` : '会话'}
        open={drawer}
        width={isMobile ? '100%' : 680}
        onClose={() => setDrawer(false)}
      >
        <Tabs
          defaultActiveKey="report"
          items={[
            {
              key: 'report',
              label: '战报',
              children: report ? (
                <ReportView report={report} />
              ) : repLoading ? (
                <Spin />
              ) : (
                <Space direction="vertical">
                  <span>该会话尚无战报。</span>
                  <Space>
                    <span>AI 教练点评：</span>
                    <Switch checked={review} onChange={setReview} />
                  </Space>
                  <Button type="primary" loading={repLoading} onClick={evaluate}>
                    生成战报
                  </Button>
                </Space>
              ),
            },
            {
              key: 'conversation',
              label: '对话过程',
              children: turnsLoading ? <Spin /> : <ConversationView turns={turns} showState />,
            },
          ]}
        />
      </Drawer>
    </Card>
  )
}
