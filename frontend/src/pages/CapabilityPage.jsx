import { useEffect, useState } from 'react'
import { Card, Col, Row, Statistic, Tag, Button, Progress, message, Empty } from 'antd'
import { useNavigate } from 'react-router-dom'
import { api } from '../api.js'
import RadarChart from '../components/RadarChart.jsx'
import CapabilityTrend from '../components/CapabilityTrend.jsx'
import ResponsiveTable from '../components/ResponsiveTable.jsx'

const STATUS = {
  open: { color: 'processing', label: '进行中' },
  completed: { color: 'success', label: '已完成' },
  cancelled: { color: 'default', label: '已取消' },
}

export default function CapabilityPage() {
  const navigate = useNavigate()
  const [profile, setProfile] = useState(null)
  const [teamMap, setTeamMap] = useState(null)
  const [assignments, setAssignments] = useState([])
  const [loading, setLoading] = useState(false)

  const load = async () => {
    setLoading(true)
    try {
      const [p, a] = await Promise.all([api.getCapabilityProfile(), api.listAssignments()])
      setProfile(p)
      setAssignments(a.items || [])
    } catch (e) {
      message.error('加载失败：' + e.message)
    } finally {
      setLoading(false)
    }
    // 团队平均仅 admin/trainer 有权限，失败则不叠加对照层
    api
      .getTeamCapability()
      .then((t) => {
        const m = {}
        ;(t.distribution || []).forEach((d) => (m[d.key] = d.avg))
        setTeamMap(m)
      })
      .catch(() => setTeamMap(null))
  }

  useEffect(() => {
    load()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  const startAssignment = (row) => {
    const q = new URLSearchParams({
      scene: row.scene,
      personality: row.personality,
      lang: row.language || 'zh',
      assignment: String(row.id),
    }).toString()
    navigate(`/practice?${q}`)
  }

  const columns = [
    { title: '场景', dataIndex: 'scene_name', width: 110 },
    { title: '性格', dataIndex: 'personality_name', width: 110 },
    {
      title: '目标维度',
      dataIndex: 'target_dim_scores',
      render: (_, row) =>
        (row.target_dim_scores && row.target_dim_scores.length
          ? row.target_dim_scores.map((d) => (
              <Tag key={d.key} color="blue">
                {d.name} {d.score}
              </Tag>
            ))
          : (row.target_dims || []).map((k) => <Tag key={k}>{k}</Tag>)),
    },
    {
      title: '进度',
      width: 130,
      render: (_, row) => (
        <span>
          {row.progress}/{row.required_count}
          <Progress
            percent={Math.min(100, Math.round((row.progress / row.required_count) * 100))}
            size="small"
            showInfo={false}
          />
        </span>
      ),
    },
    {
      title: '状态',
      dataIndex: 'status',
      width: 90,
      render: (s) => <Tag color={STATUS[s]?.color}>{STATUS[s]?.label || s}</Tag>,
    },
    { title: '备注', dataIndex: 'note', ellipsis: true },
    {
      title: '操作',
      width: 110,
      render: (_, row) =>
        row.status === 'open' ? (
          <Button size="small" type="primary" onClick={() => startAssignment(row)}>
            一键开练
          </Button>
        ) : (
          '-'
        ),
    },
  ]

  return (
    <div>
      <Card title="我的能力档案" loading={loading} extra={<Button onClick={load}>刷新</Button>}>
        {profile ? (
          <>
            <Row gutter={16}>
              <Col xs={12} md={4}>
                <Statistic title="练习局数" value={profile.sessions} />
              </Col>
              <Col xs={12} md={4}>
                <Statistic title="成交率" value={Math.round((profile.deal_rate || 0) * 100)} suffix="%" />
              </Col>
              <Col xs={12} md={5}>
                <Statistic title="过程力" value={profile.process_avg} suffix="分" />
              </Col>
              <Col xs={12} md={5}>
                <Statistic title="软实力" value={profile.soft_avg} suffix="分" />
              </Col>
              <Col xs={12} md={5}>
                <Statistic title="成交分" value={profile.deal_avg} suffix="分" />
              </Col>
            </Row>
            <Row gutter={16} style={{ marginTop: 16 }}>
              <Col xs={24} md={10}>
                <Card size="small" title="能力雷达（对照团队平均）">
                  <RadarChart data={profile.dimensions || []} compareMap={teamMap} />
                </Card>
              </Col>
              <Col xs={24} md={14}>
                <Card size="small" title="能力趋势（最近 20 局）">
                  <CapabilityTrend trend={profile.trend || []} />
                </Card>
              </Col>
            </Row>
          </>
        ) : (
          <Empty description="暂无档案数据，完成对练并生成战报后即可查看" />
        )}
      </Card>

      <Card title="我的训练任务" style={{ marginTop: 16 }}>
        <ResponsiveTable
          rowKey="id"
          dataSource={assignments}
          columns={columns}
          size="small"
          pagination={false}
          locale={{ emptyText: '暂无指派的定向训练' }}
        />
      </Card>
    </div>
  )
}
