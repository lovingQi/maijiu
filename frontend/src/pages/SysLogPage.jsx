import { useEffect, useState } from 'react'
import { Card, Select, Space, Button, Input, Switch, Tag, Typography, message } from 'antd'
import { api } from '../api.js'
import ResponsiveTable from '../components/ResponsiveTable.jsx'
import useIsMobile from '../hooks/useIsMobile.js'

const { Text, Paragraph } = Typography

const LEVELS = [
  { value: '', label: '全部级别' },
  { value: 'ERROR', label: 'ERROR' },
  { value: 'CRITICAL', label: 'CRITICAL' },
  { value: 'WARNING', label: 'WARNING' },
]

const LEVEL_COLOR = { ERROR: 'red', CRITICAL: 'magenta', WARNING: 'orange' }

const PAGE_SIZE = 20

export default function SysLogPage() {
  const isMobile = useIsMobile()
  const [enabled, setEnabled] = useState(true)
  const [switching, setSwitching] = useState(false)

  const [data, setData] = useState([])
  const [total, setTotal] = useState(0)
  const [page, setPage] = useState(1)
  const [level, setLevel] = useState('')
  const [requestId, setRequestId] = useState('')
  const [keyword, setKeyword] = useState('')
  const [loading, setLoading] = useState(false)

  const loadStatus = async () => {
    try {
      const r = await api.getLoggingStatus()
      setEnabled(!!r.enabled)
    } catch (e) {
      message.error('加载日志开关失败：' + e.message)
    }
  }

  const load = async (p = page) => {
    setLoading(true)
    try {
      const params = { limit: PAGE_SIZE, offset: (p - 1) * PAGE_SIZE }
      if (level) params.level = level
      if (requestId.trim()) params.request_id = requestId.trim()
      if (keyword.trim()) params.q = keyword.trim()
      const r = await api.listErrorLogs(params)
      setData(r.items)
      setTotal(r.total)
    } catch (e) {
      message.error('加载失败：' + e.message)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadStatus()
    load(1)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  const toggle = async (v) => {
    setSwitching(true)
    try {
      const r = await api.setLoggingStatus(v)
      setEnabled(!!r.enabled)
      message.success(r.enabled ? '日志记录已开启' : '日志记录已关闭')
    } catch (e) {
      message.error('切换失败：' + e.message)
    } finally {
      setSwitching(false)
    }
  }

  const onSearch = () => {
    setPage(1)
    load(1)
  }

  const columns = [
    {
      title: '时间',
      dataIndex: 'ts',
      width: 180,
      render: (t) => (t ? new Date(t).toLocaleString() : '-'),
    },
    {
      title: '级别',
      dataIndex: 'level',
      width: 100,
      render: (lv) => <Tag color={LEVEL_COLOR[lv] || 'default'}>{lv}</Tag>,
    },
    { title: '请求ID', dataIndex: 'request_id', width: 120, render: (v) => v || '-' },
    {
      title: '来源',
      width: 220,
      render: (_, row) => (
        <Text type="secondary" style={{ fontSize: 12 }}>
          {row.logger_name}:{row.line}
        </Text>
      ),
    },
    { title: '消息', dataIndex: 'message', ellipsis: true },
  ]

  return (
    <Space direction="vertical" size="middle" style={{ width: '100%' }}>
      <Card title="日志总开关" size="small">
        <Space>
          <Switch checked={enabled} loading={switching} onChange={toggle} />
          <Text>{enabled ? '记录中' : '已关闭'}</Text>
        </Space>
        <Paragraph type="secondary" style={{ marginTop: 8, marginBottom: 0, fontSize: 12 }}>
          关闭后停止写入日志文件与错误入库（容器 <Text code>docker logs</Text> 仍保留兜底）；
          切换即时生效并写回服务器 <Text code>.env</Text>，重启后保留。
        </Paragraph>
      </Card>

      <Card
        title="系统错误日志"
        extra={
          <Space
            wrap
            direction={isMobile ? 'vertical' : 'horizontal'}
            style={isMobile ? { width: '100%' } : undefined}
          >
            <Select value={level} onChange={setLevel} options={LEVELS} style={{ width: isMobile ? '100%' : 130 }} />
            <Input
              placeholder="请求ID"
              value={requestId}
              onChange={(e) => setRequestId(e.target.value)}
              style={{ width: isMobile ? '100%' : 140 }}
              allowClear
            />
            <Input
              placeholder="关键字（消息）"
              value={keyword}
              onChange={(e) => setKeyword(e.target.value)}
              onPressEnter={onSearch}
              style={{ width: isMobile ? '100%' : 180 }}
              allowClear
            />
            <Button type="primary" onClick={onSearch} block={isMobile}>
              查询
            </Button>
          </Space>
        }
      >
        <ResponsiveTable
          rowKey="id"
          loading={loading}
          dataSource={data}
          columns={columns}
          size="small"
          expandable={{
            expandedRowRender: (row) => (
              <pre style={{ whiteSpace: 'pre-wrap', fontSize: 12, margin: 0 }}>
                {row.traceback || '（无堆栈信息）'}
              </pre>
            ),
          }}
          pagination={{
            current: page,
            pageSize: PAGE_SIZE,
            total,
            showSizeChanger: false,
            onChange: (p) => {
              setPage(p)
              load(p)
            },
          }}
        />
      </Card>
    </Space>
  )
}
