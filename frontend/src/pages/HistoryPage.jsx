import { useEffect, useState } from 'react'
import { Card, Table, Tag, Button, Drawer, Space, Switch, Tabs, Spin, Tooltip, message } from 'antd'
import { api, auth } from '../api.js'
import ReportView from '../components/ReportView.jsx'
import ConversationView from '../components/ConversationView.jsx'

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
  const canManage = ['admin', 'trainer'].includes(auth.role())
  const [data, setData] = useState([])
  const [loading, setLoading] = useState(false)
  const [viewAll, setViewAll] = useState(false)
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

  const evaluate = async () => {
    if (!current) return
    setRepLoading(true)
    try {
      const rep = await api.evaluate(current.id)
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
              查看全部用户：<Switch checked={viewAll} onChange={setViewAll} />
            </span>
          )}
          <Button onClick={load}>刷新</Button>
        </Space>
      }
    >
      <Table rowKey="id" loading={loading} dataSource={data} columns={columns} size="small" />

      <Drawer
        title={current ? `会话 #${current.id}` : '会话'}
        open={drawer}
        width={680}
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
