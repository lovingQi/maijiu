import { useEffect, useState } from 'react'
import { Card, Row, Col, Statistic, Button, message, Tag } from 'antd'
import { api } from '../api.js'
import ResponsiveTable from '../components/ResponsiveTable.jsx'

export default function MeteringPage() {
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(false)

  const load = async () => {
    setLoading(true)
    try {
      setData(await api.metering())
    } catch (e) {
      message.error('加载失败：' + e.message)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    load()
  }, [])

  const t = data?.totals || {}

  return (
    <div>
      <Card
        title="Token / 成本计量看板"
        extra={
          <Button onClick={load} loading={loading}>
            刷新
          </Button>
        }
      >
        <Row gutter={16}>
          <Col xs={12} md={6}>
            <Statistic title="调用次数" value={t.calls || 0} />
          </Col>
          <Col xs={12} md={6}>
            <Statistic title="总 Token" value={t.total_tokens || 0} />
          </Col>
          <Col xs={12} md={6}>
            <Statistic title="输入 / 输出" value={`${t.prompt_tokens || 0} / ${t.completion_tokens || 0}`} />
          </Col>
          <Col xs={12} md={6}>
            <Statistic title="累计成本(元)" value={t.cost || 0} precision={4} />
          </Col>
        </Row>
      </Card>

      <Row gutter={16} style={{ marginTop: 16 }}>
        <Col xs={24} md={12}>
          <Card title="按模型">
            <ResponsiveTable
              rowKey="model"
              size="small"
              pagination={false}
              dataSource={data?.by_model || []}
              columns={[
                { title: '模型', dataIndex: 'model' },
                { title: '调用', dataIndex: 'calls', width: 80 },
                { title: 'Token', dataIndex: 'total_tokens', width: 100 },
                { title: '成本', dataIndex: 'cost', width: 90 },
              ]}
            />
          </Card>
        </Col>
        <Col xs={24} md={12}>
          <Card title="按应用">
            <ResponsiveTable
              rowKey="app"
              size="small"
              pagination={false}
              dataSource={data?.by_app || []}
              columns={[
                { title: '应用', dataIndex: 'app' },
                { title: '调用', dataIndex: 'calls', width: 80 },
                { title: 'Token', dataIndex: 'total_tokens', width: 100 },
                { title: '成本', dataIndex: 'cost', width: 90 },
              ]}
            />
          </Card>
        </Col>
      </Row>

      <Card title="最近调用" style={{ marginTop: 16 }}>
        <ResponsiveTable
          rowKey={(r, i) => i}
          size="small"
          dataSource={data?.recent || []}
          columns={[
            { title: '时间', dataIndex: 'ts', render: (v) => (v ? v.replace('T', ' ').slice(0, 19) : '-') },
            { title: '应用', dataIndex: 'app', width: 130 },
            { title: '模型', dataIndex: 'model', width: 120 },
            { title: 'Token', dataIndex: 'total_tokens', width: 90 },
            { title: '延迟(ms)', dataIndex: 'latency_ms', width: 90 },
            {
              title: '类型',
              dataIndex: 'placeholder',
              width: 90,
              render: (p) => (p ? <Tag>占位</Tag> : <Tag color="green">真实</Tag>),
            },
          ]}
        />
      </Card>
    </div>
  )
}
