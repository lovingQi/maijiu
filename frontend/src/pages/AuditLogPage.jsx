import { useEffect, useState } from 'react'
import { Card, Select, Space, Button, Typography, message } from 'antd'
import { api } from '../api.js'
import ResponsiveTable from '../components/ResponsiveTable.jsx'
import UserBadge from '../components/UserBadge.jsx'
import useIsMobile from '../hooks/useIsMobile.js'

const { Text } = Typography

const ACTIONS = [
  { value: '', label: '全部动作' },
  { value: 'create', label: '创建' },
  { value: 'update', label: '更新' },
  { value: 'submit_review', label: '提审' },
  { value: 'publish', label: '发布' },
  { value: 'delete', label: '删除' },
]

const PAGE_SIZE = 20

export default function AuditLogPage() {
  const isMobile = useIsMobile()
  const [data, setData] = useState([])
  const [total, setTotal] = useState(0)
  const [page, setPage] = useState(1)
  const [action, setAction] = useState('')
  const [loading, setLoading] = useState(false)

  const load = async (p = page, act = action) => {
    setLoading(true)
    try {
      const params = { limit: PAGE_SIZE, offset: (p - 1) * PAGE_SIZE }
      if (act) params.action = act
      const r = await api.listAuditLogs(params)
      setData(r.items)
      setTotal(r.total)
    } catch (e) {
      message.error('加载失败：' + e.message)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    load(1, action)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  const onAction = (v) => {
    setAction(v)
    setPage(1)
    load(1, v)
  }

  const columns = [
    {
      title: '时间',
      dataIndex: 'ts',
      width: 180,
      render: (t) => (t ? new Date(t).toLocaleString() : '-'),
    },
    { title: '操作人', dataIndex: 'actor', width: 140, render: (u) => <UserBadge username={u} size={22} /> },
    { title: '动作', dataIndex: 'action', width: 110 },
    { title: '对象类型', dataIndex: 'target_type', width: 140 },
    { title: '对象ID', dataIndex: 'target_id', width: 100, render: (v) => v || '-' },
    {
      title: '变更摘要',
      render: (_, row) => (
        <Text type="secondary" style={{ fontSize: 12 }}>
          {row.after?.title || row.before?.title || row.before?.username || '-'}
          {row.after?.status ? `（${row.after.status}）` : ''}
        </Text>
      ),
    },
  ]

  return (
    <Card
      title="操作日志"
      extra={
        <Space>
          <Select value={action} onChange={onAction} options={ACTIONS} style={{ width: isMobile ? '100%' : 140 }} />
          <Button onClick={() => load(page, action)}>刷新</Button>
        </Space>
      }
    >
      <ResponsiveTable
        rowKey="id"
        loading={loading}
        dataSource={data}
        columns={columns}
        size="small"
        pagination={{
          current: page,
          pageSize: PAGE_SIZE,
          total,
          showSizeChanger: false,
          onChange: (p) => {
            setPage(p)
            load(p, action)
          },
        }}
      />
    </Card>
  )
}
