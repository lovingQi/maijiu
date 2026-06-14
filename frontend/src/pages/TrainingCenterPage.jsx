import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  Card,
  Button,
  Space,
  Tag,
  Progress,
  Empty,
  Collapse,
  Typography,
  Row,
  Col,
  message,
} from 'antd'
import { ThunderboltOutlined, PlayCircleOutlined } from '@ant-design/icons'
import { api } from '../api.js'
import ResponsiveTable from '../components/ResponsiveTable.jsx'
import useIsMobile from '../hooks/useIsMobile.js'

const { Text, Title } = Typography

const STATUS = {
  open: { color: 'processing', label: '进行中' },
  completed: { color: 'success', label: '已完成' },
  cancelled: { color: 'default', label: '已取消' },
}

export default function TrainingCenterPage() {
  const isMobile = useIsMobile()
  const navigate = useNavigate()
  const [assignments, setAssignments] = useState([])
  const [courses, setCourses] = useState([])
  const [loading, setLoading] = useState(true)

  const load = async () => {
    setLoading(true)
    try {
      const [a, c] = await Promise.all([api.listAssignments(), api.myCourses()])
      setAssignments(a.items || [])
      setCourses(c || [])
    } catch (e) {
      message.error('加载训练数据失败：' + e.message)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    load()
  }, [])

  const goPractice = (sceneKey, persKey, language) => {
    if (sceneKey && persKey) {
      navigate(
        `/practice?scene=${encodeURIComponent(sceneKey)}&personality=${encodeURIComponent(
          persKey,
        )}&lang=${language || 'zh'}`,
      )
    } else {
      navigate('/practice')
    }
  }

  const nextOpen = assignments.find((a) => a.status === 'open' && !a.completed)

  const assignColumns = [
    { title: '场景', dataIndex: 'scene_name', width: 120 },
    { title: '客户性格', dataIndex: 'personality_name', width: 120 },
    {
      title: '进度',
      width: 160,
      render: (_, r) => (
        <Progress
          percent={Math.min(100, Math.round((r.progress / Math.max(1, r.required_count)) * 100))}
          format={() => `${r.progress}/${r.required_count}`}
          size="small"
        />
      ),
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
      render: (_, r) =>
        r.status === 'open' && !r.completed ? (
          <Button
            type="primary"
            size="small"
            icon={<PlayCircleOutlined />}
            onClick={() => goPractice(r.scene, r.personality, r.language)}
          >
            去练
          </Button>
        ) : (
          <Text type="secondary">已完成</Text>
        ),
    },
  ]

  return (
    <div>
      <Card style={{ marginBottom: 16 }}>
        <Row align="middle" gutter={[16, 16]}>
          <Col xs={24} md={16}>
            <Title level={4} className="brand-title" style={{ marginBottom: 4 }}>
              训练中心
            </Title>
            <Text type="secondary">自由开练，或按下发的定向任务 / 课程逐项完成。</Text>
          </Col>
          <Col xs={24} md={8} style={{ textAlign: isMobile ? 'left' : 'right' }}>
            <Space wrap>
              <Button
                type="primary"
                icon={<ThunderboltOutlined />}
                onClick={() => navigate('/practice')}
              >
                快速开始陪练
              </Button>
              {nextOpen && (
                <Button
                  icon={<PlayCircleOutlined />}
                  onClick={() => goPractice(nextOpen.scene, nextOpen.personality, nextOpen.language)}
                >
                  继续训练
                </Button>
              )}
            </Space>
          </Col>
        </Row>
      </Card>

      <Card title="我的定向任务" loading={loading} style={{ marginBottom: 16 }} extra={<Button size="small" onClick={load}>刷新</Button>}>
        {assignments.length ? (
          <ResponsiveTable
            rowKey="id"
            dataSource={assignments}
            columns={assignColumns}
            size="small"
            pagination={false}
          />
        ) : (
          <Empty description="暂无定向任务" />
        )}
      </Card>

      <Card title="我的课程" loading={loading}>
        {courses.length ? (
          <Collapse
            items={courses.map((c) => ({
              key: String(c.id),
              label: (
                <Space wrap>
                  <strong>{c.course_title}</strong>
                  <Tag color={STATUS[c.status]?.color}>{STATUS[c.status]?.label || c.status}</Tag>
                  <Text type="secondary">
                    {c.completed_tasks}/{c.total_tasks} 任务
                  </Text>
                </Space>
              ),
              children: (
                <>
                  {c.course_description && (
                    <Text type="secondary" style={{ display: 'block', marginBottom: 8 }}>
                      {c.course_description}
                    </Text>
                  )}
                  <ResponsiveTable
                    rowKey="assignment_id"
                    dataSource={c.tasks}
                    size="small"
                    pagination={false}
                    columns={[
                      { title: '#', dataIndex: 'order_index', width: 50, render: (v) => v + 1 },
                      { title: '场景', dataIndex: 'scene_name', width: 120 },
                      { title: '客户性格', dataIndex: 'personality_name', width: 120 },
                      {
                        title: '进度',
                        width: 160,
                        render: (_, t) => (
                          <Progress
                            percent={Math.min(
                              100,
                              Math.round((t.progress / Math.max(1, t.required_count)) * 100),
                            )}
                            format={() => `${t.progress}/${t.required_count}`}
                            size="small"
                          />
                        ),
                      },
                      {
                        title: '操作',
                        width: 90,
                        render: (_, t) =>
                          t.completed ? (
                            <Text type="secondary">已完成</Text>
                          ) : (
                            <Button
                              type="primary"
                              size="small"
                              icon={<PlayCircleOutlined />}
                              onClick={() => goPractice(t.scene_key, t.personality_key, t.language)}
                            >
                              去练
                            </Button>
                          ),
                      },
                    ]}
                  />
                </>
              ),
            }))}
          />
        ) : (
          <Empty description="暂无课程" />
        )}
      </Card>
    </div>
  )
}
