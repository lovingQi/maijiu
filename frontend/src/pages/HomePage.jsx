import { useEffect, useMemo, useState } from 'react'
import { Card, Row, Col, Statistic, Tag, Empty, Spin, Typography, Button, message } from 'antd'
import { useNavigate } from 'react-router-dom'
import { api, auth } from '../api.js'
import RadarChart from '../components/RadarChart.jsx'
import ResponsiveTable from '../components/ResponsiveTable.jsx'
import useIsMobile from '../hooks/useIsMobile.js'
import { palette } from '../theme/tokens.js'

const { Title, Text } = Typography

const ROLE_LABEL = { admin: '管理员', trainer: '培训师', sales: '销售' }

// 轻量 14 日趋势柱状（div 实现，避免引入图表库）
function TrendBars({ trend = [] }) {
  const max = Math.max(1, ...trend.map((d) => d.count))
  return (
    <div style={{ display: 'flex', alignItems: 'flex-end', gap: 4, height: 140, paddingTop: 8 }}>
      {trend.map((d) => {
        const h = Math.round((d.count / max) * 120)
        return (
          <div key={d.date} style={{ flex: 1, textAlign: 'center', minWidth: 0 }}>
            <div style={{ fontSize: 11, color: '#999', height: 14 }}>{d.count || ''}</div>
            <div
              title={`${d.date}：${d.count} 局`}
              style={{
                height: Math.max(2, h),
                background: `linear-gradient(180deg, ${palette.wineBright}, ${palette.wine})`,
                borderRadius: 3,
              }}
            />
            <div style={{ fontSize: 10, color: '#aaa', marginTop: 2, whiteSpace: 'nowrap' }}>
              {d.date.slice(5)}
            </div>
          </div>
        )
      })}
    </div>
  )
}

export default function HomePage() {
  const isMobile = useIsMobile()
  const navigate = useNavigate()
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    api
      .overview()
      .then((d) => setData(d))
      .catch((e) => message.error('加载概览失败：' + e.message))
      .finally(() => setLoading(false))
  }, [])

  const isTeam = data?.scope === 'team'

  const recentColumns = useMemo(() => {
    const cols = [
      {
        title: '时间',
        dataIndex: 'created_at',
        width: 160,
        render: (v) => (v ? new Date(v).toLocaleString() : '-'),
      },
    ]
    if (isTeam) cols.push({ title: '销售', dataIndex: 'username', width: 110 })
    cols.push(
      { title: '场景', dataIndex: 'scene_name', width: 120 },
      { title: '客户性格', dataIndex: 'personality_name', width: 120 },
      {
        title: '结果',
        dataIndex: 'outcome',
        width: 90,
        render: (v) =>
          v === 'deal' ? <Tag color="success">成交</Tag> : <Tag color="default">未成交</Tag>,
      },
      {
        title: '综合分',
        dataIndex: 'overall',
        width: 90,
        render: (v) => <strong style={{ color: v >= 80 ? palette.wine : undefined }}>{v}</strong>,
      },
    )
    return cols
  }, [isTeam])

  if (loading) {
    return (
      <div style={{ textAlign: 'center', padding: 64 }}>
        <Spin />
      </div>
    )
  }
  if (!data) return <Empty description="暂无数据" />

  return (
    <div>
      <div style={{ marginBottom: 16 }}>
        <Title level={4} className="brand-title" style={{ marginBottom: 4 }}>
          你好，{auth.username()}
        </Title>
        <Text type="secondary">
          {ROLE_LABEL[data.role] || data.role} ·{' '}
          {isTeam ? `团队概览（${data.member_count} 名销售）` : '我的训练概览'}
        </Text>
      </div>

      <Row gutter={[16, 16]}>
        <Col xs={12} md={isTeam ? 4 : 6}>
          <Card size="small">
            <Statistic title="今日练习" value={data.today_sessions} suffix="局" />
          </Card>
        </Col>
        <Col xs={12} md={isTeam ? 4 : 6}>
          <Card size="small">
            <Statistic title="本月练习" value={data.month_sessions} suffix="局" />
          </Card>
        </Col>
        <Col xs={12} md={isTeam ? 4 : 6}>
          <Card size="small">
            <Statistic title="已完成任务" value={data.completed_tasks} />
          </Card>
        </Col>
        <Col xs={12} md={isTeam ? 4 : 6}>
          <Card size="small">
            <Statistic title="已完成课程" value={data.completed_courses} />
          </Card>
        </Col>
        <Col xs={12} md={isTeam ? 4 : 12}>
          <Card size="small">
            <Statistic
              title="优秀率（综合分≥80）"
              value={Math.round((data.excellence_rate || 0) * 100)}
              suffix="%"
              valueStyle={{ color: palette.wine }}
            />
          </Card>
        </Col>
        {isTeam && (
          <Col xs={12} md={4}>
            <Card size="small">
              <Statistic title="团队成员" value={data.member_count} suffix="人" />
            </Card>
          </Col>
        )}
      </Row>

      <Row gutter={[16, 16]} style={{ marginTop: 16 }}>
        <Col xs={24} md={10}>
          <Card title="能力雷达" size="small" style={{ height: '100%' }}>
            <div style={{ display: 'flex', justifyContent: 'center' }}>
              <RadarChart data={data.radar || []} />
            </div>
          </Card>
        </Col>
        <Col xs={24} md={14}>
          <Card
            title="近 14 日练习趋势"
            size="small"
            extra={
              <Button type="link" size="small" onClick={() => navigate('/training')}>
                去训练
              </Button>
            }
          >
            <TrendBars trend={data.trend || []} />
          </Card>
        </Col>
      </Row>

      <Card title="最近练习记录" size="small" style={{ marginTop: 16 }}>
        {data.recent && data.recent.length ? (
          <ResponsiveTable
            rowKey="session_id"
            dataSource={data.recent}
            columns={recentColumns}
            size="small"
            pagination={false}
          />
        ) : (
          <Empty description="还没有练习记录" />
        )}
      </Card>
    </div>
  )
}
