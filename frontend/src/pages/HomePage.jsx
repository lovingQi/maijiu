import { useEffect, useMemo, useState } from 'react'
import { Card, Row, Col, Statistic, Tag, Empty, Spin, Typography, Button, Select, Space, message } from 'antd'
import { useNavigate } from 'react-router-dom'
import { api, auth } from '../api.js'
import RadarChart from '../components/RadarChart.jsx'
import OverviewTrend from '../components/OverviewTrend.jsx'
import ResponsiveTable from '../components/ResponsiveTable.jsx'
import UserBadge from '../components/UserBadge.jsx'
import { palette } from '../theme/tokens.js'

const { Title, Text } = Typography

const ROLE_LABEL = { admin: '管理员', trainer: '培训师', sales: '销售' }
const PERIOD_OPTIONS = [
  { value: 'year', label: '本年' },
  { value: 'month', label: '本月' },
  { value: 'week', label: '本周' },
  { value: 'day', label: '本日' },
  { value: 'all', label: '全部' },
]
const TREND_OPTIONS = [
  { value: 7, label: '近 7 天' },
  { value: 14, label: '近 14 天' },
  { value: 30, label: '近 30 天' },
]

export default function HomePage() {
  const navigate = useNavigate()
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [period, setPeriod] = useState('month')
  const [trend, setTrend] = useState([])
  const [trendDays, setTrendDays] = useState(7)

  useEffect(() => {
    setLoading(true)
    api
      .overview(period)
      .then((d) => setData(d))
      .catch((e) => message.error('加载概览失败：' + e.message))
      .finally(() => setLoading(false))
  }, [period])

  useEffect(() => {
    api
      .overviewTrend(trendDays)
      .then((r) => setTrend(r.items || []))
      .catch(() => setTrend([]))
  }, [trendDays])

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
    if (isTeam)
      cols.push({
        title: '销售',
        dataIndex: 'username',
        width: 130,
        render: (v) => <UserBadge username={v} size={22} />,
      })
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

  const cards = useMemo(() => {
    if (!data) return []
    const list = [
      { title: '今日练习', value: data.today_sessions, suffix: '局' },
      { title: `${data.period_label}训练`, value: data.period_sessions, suffix: '局' },
      { title: '平均综合得分', value: data.avg_overall },
      {
        title: '优秀率',
        value: Math.round((data.excellence_rate || 0) * 100),
        suffix: '%',
        color: palette.wine,
      },
      { title: '已完成任务', value: data.completed_tasks },
      { title: '已完成课程', value: data.completed_courses },
    ]
    if (isTeam) list.push({ title: '团队成员', value: data.member_count, suffix: '人' })
    return list
  }, [data, isTeam])

  if (loading && !data) {
    return (
      <div style={{ textAlign: 'center', padding: 64 }}>
        <Spin />
      </div>
    )
  }
  if (!data) return <Empty description="暂无数据" />

  return (
    <div>
      <div
        style={{
          marginBottom: 16,
          display: 'flex',
          flexWrap: 'wrap',
          gap: 12,
          alignItems: 'center',
          justifyContent: 'space-between',
        }}
      >
        <div>
          <Title level={4} className="brand-title" style={{ marginBottom: 4 }}>
            <UserBadge username={auth.username()} avatar={auth.avatar()} size={30} showName={false} />
            <span style={{ marginLeft: 8 }}>你好，{auth.username()}</span>
          </Title>
          <Text type="secondary">
            {ROLE_LABEL[data.role] || data.role} ·{' '}
            {isTeam ? `团队概览（${data.member_count} 名销售）` : '我的训练概览'}
          </Text>
        </div>
        <Space>
          <Text type="secondary">统计周期</Text>
          <Select value={period} onChange={setPeriod} options={PERIOD_OPTIONS} style={{ width: 110 }} />
        </Space>
      </div>

      <Row gutter={[16, 16]}>
        {cards.map((c) => (
          <Col key={c.title} xs={12} sm={8} md={6}>
            <Card size="small">
              <Statistic
                title={c.title}
                value={c.value}
                suffix={c.suffix}
                valueStyle={c.color ? { color: c.color } : undefined}
              />
            </Card>
          </Col>
        ))}
      </Row>

      <Row gutter={[16, 16]} style={{ marginTop: 16 }}>
        <Col xs={24} md={10}>
          <Card title={`能力雷达 · ${data.period_label}`} size="small" style={{ height: '100%' }}>
            <div style={{ display: 'flex', justifyContent: 'center' }}>
              <RadarChart
                data={data.radar || []}
                compareMap={data.radar_compare}
                valueLabel={data.period_label}
                compareLabel={data.compare_label || '对照'}
              />
            </div>
          </Card>
        </Col>
        <Col xs={24} md={14}>
          <Card
            title="训练趋势"
            size="small"
            extra={
              <Space>
                <Select
                  value={trendDays}
                  onChange={setTrendDays}
                  options={TREND_OPTIONS}
                  size="small"
                  style={{ width: 100 }}
                />
                <Button type="link" size="small" onClick={() => navigate('/training')}>
                  去训练
                </Button>
              </Space>
            }
          >
            <OverviewTrend data={trend} />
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
