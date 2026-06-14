import { useEffect, useState } from 'react'
import {
  Card,
  Button,
  Space,
  Tag,
  Modal,
  Form,
  Input,
  InputNumber,
  Select,
  Popconfirm,
  Empty,
  Divider,
  Typography,
  message,
} from 'antd'
import { PlusOutlined, ArrowUpOutlined, ArrowDownOutlined, DeleteOutlined } from '@ant-design/icons'
import { api } from '../api.js'
import ResponsiveTable from '../components/ResponsiveTable.jsx'
import UserBadge from '../components/UserBadge.jsx'
import useIsMobile from '../hooks/useIsMobile.js'

const { Text } = Typography

const emptyTask = () => ({
  scene_key: undefined,
  personality_key: undefined,
  target_dims: [],
  required_count: 3,
  language: 'zh',
  note: '',
})

export default function CourseAdminPage() {
  const isMobile = useIsMobile()
  const [courses, setCourses] = useState([])
  const [loading, setLoading] = useState(false)
  const [scenes, setScenes] = useState([])
  const [pers, setPers] = useState([])
  const [dims, setDims] = useState([])
  const [sales, setSales] = useState([])

  // 课程编辑
  const [courseModal, setCourseModal] = useState(false)
  const [editing, setEditing] = useState(null)
  const [tasks, setTasks] = useState([])
  const [form] = Form.useForm()
  const [saving, setSaving] = useState(false)

  // 指派
  const [assignModal, setAssignModal] = useState(false)
  const [assignCourse, setAssignCourse] = useState(null)
  const [assignSales, setAssignSales] = useState([])

  // 进度
  const [enrollModal, setEnrollModal] = useState(false)
  const [enrollments, setEnrollments] = useState([])
  const [enrollCourse, setEnrollCourse] = useState(null)

  const load = async () => {
    setLoading(true)
    try {
      const list = await api.listCourses()
      setCourses(list || [])
    } catch (e) {
      message.error('加载课程失败：' + e.message)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    load()
    api.scenes().then((r) => setScenes(r || [])).catch(() => {})
    api.listPersonalityDefs().then((r) => setPers(r || [])).catch(() => {})
    api.listDimensions().then((r) => setDims(r || [])).catch(() => {})
    api.getCapabilitySales().then((r) => setSales(r.items || [])).catch(() => {})
  }, [])

  const openCreate = () => {
    setEditing(null)
    form.resetFields()
    setTasks([emptyTask()])
    setCourseModal(true)
  }

  const openEdit = async (row) => {
    setEditing(row)
    form.setFieldsValue({ title: row.title, description: row.description })
    // row.tasks 已含完整字段
    setTasks(
      (row.tasks || []).map((t) => ({
        scene_key: t.scene_key,
        personality_key: t.personality_key,
        target_dims: t.target_dims || [],
        required_count: t.required_count,
        language: t.language,
        note: t.note,
      })),
    )
    setCourseModal(true)
  }

  const updateTask = (idx, patch) =>
    setTasks((prev) => prev.map((t, i) => (i === idx ? { ...t, ...patch } : t)))

  const moveTask = (idx, dir) =>
    setTasks((prev) => {
      const next = [...prev]
      const j = idx + dir
      if (j < 0 || j >= next.length) return prev
      ;[next[idx], next[j]] = [next[j], next[idx]]
      return next
    })

  const removeTask = (idx) => setTasks((prev) => prev.filter((_, i) => i !== idx))

  const submitCourse = async () => {
    const values = await form.validateFields()
    const cleanTasks = tasks.filter((t) => t.scene_key && t.personality_key)
    if (!cleanTasks.length) {
      message.warning('请至少配置一个有效任务（含场景与性格）')
      return
    }
    setSaving(true)
    try {
      const body = { title: values.title, description: values.description || '', tasks: cleanTasks }
      if (editing) {
        await api.updateCourse(editing.id, body)
        message.success('已更新课程')
      } else {
        await api.createCourse(body)
        message.success('已创建课程')
      }
      setCourseModal(false)
      load()
    } catch (e) {
      message.error('保存失败：' + e.message)
    } finally {
      setSaving(false)
    }
  }

  const disableCourse = async (row) => {
    try {
      await api.deleteCourse(row.id)
      message.success('已停用课程')
      load()
    } catch (e) {
      message.error('停用失败：' + e.message)
    }
  }

  const openAssign = (row) => {
    setAssignCourse(row)
    setAssignSales([])
    setAssignModal(true)
  }

  const submitAssign = async () => {
    if (!assignSales.length) {
      message.warning('请选择至少一名销售')
      return
    }
    try {
      const res = await api.assignCourse(assignCourse.id, assignSales)
      message.success(`已指派给 ${res.enrollments_created} 人，生成 ${res.assignments_created} 个任务`)
      setAssignModal(false)
    } catch (e) {
      message.error('指派失败：' + e.message)
    }
  }

  const openEnrollments = async (row) => {
    setEnrollCourse(row)
    setEnrollments([])
    setEnrollModal(true)
    try {
      const list = await api.listCourseEnrollments(row.id)
      setEnrollments(list || [])
    } catch (e) {
      message.error('加载进度失败：' + e.message)
    }
  }

  const columns = [
    { title: '课程名称', dataIndex: 'title' },
    { title: '任务数', dataIndex: 'task_count', width: 80 },
    {
      title: '状态',
      dataIndex: 'active',
      width: 80,
      render: (v) => (v ? <Tag color="success">启用</Tag> : <Tag>停用</Tag>),
    },
    {
      title: '操作',
      width: 260,
      render: (_, row) => (
        <Space wrap>
          <Button size="small" onClick={() => openEdit(row)}>
            编辑
          </Button>
          <Button size="small" type="primary" onClick={() => openAssign(row)}>
            指派
          </Button>
          <Button size="small" onClick={() => openEnrollments(row)}>
            进度
          </Button>
          {row.active && (
            <Popconfirm title="停用该课程？" onConfirm={() => disableCourse(row)}>
              <Button size="small" danger>
                停用
              </Button>
            </Popconfirm>
          )}
        </Space>
      ),
    },
  ]

  const sceneOpts = scenes.map((s) => ({ value: s.key, label: s.name }))
  const persOpts = pers.map((p) => ({ value: p.key, label: p.name }))
  const dimOpts = dims.map((d) => ({ value: d.key, label: d.name }))

  const enrollColumns = [
    { title: '销售', dataIndex: 'sales_username', width: 140, render: (u) => <UserBadge username={u} size={22} /> },
    {
      title: '进度',
      width: 120,
      render: (_, r) => `${r.completed_tasks}/${r.total_tasks}`,
    },
    {
      title: '状态',
      dataIndex: 'status',
      width: 90,
      render: (s) =>
        s === 'completed' ? <Tag color="success">已完成</Tag> : <Tag color="processing">进行中</Tag>,
    },
    {
      title: '指派时间',
      dataIndex: 'created_at',
      render: (v) => (v ? new Date(v).toLocaleString() : '-'),
    },
  ]

  return (
    <Card
      title="课程管理"
      loading={loading}
      extra={
        <Button type="primary" icon={<PlusOutlined />} onClick={openCreate}>
          新建课程
        </Button>
      }
    >
      <ResponsiveTable rowKey="id" dataSource={courses} columns={columns} size="small" pagination={false} />

      {/* 课程编辑 */}
      <Modal
        title={editing ? `编辑课程 · ${editing.title}` : '新建课程'}
        open={courseModal}
        onOk={submitCourse}
        confirmLoading={saving}
        onCancel={() => setCourseModal(false)}
        width={isMobile ? '100%' : 820}
        destroyOnClose
      >
        <Form form={form} layout="vertical" preserve={false}>
          <Form.Item name="title" label="课程名称" rules={[{ required: true, message: '请输入课程名称' }]}>
            <Input placeholder="如 新人开局训练营" />
          </Form.Item>
          <Form.Item name="description" label="课程简介">
            <Input.TextArea rows={2} placeholder="课程目标与说明（可选）" />
          </Form.Item>
        </Form>

        <Divider orientation="left">训练任务（有序，仅展示顺序）</Divider>
        {tasks.map((t, idx) => (
          <Card
            key={idx}
            size="small"
            style={{ marginBottom: 12 }}
            title={`任务 ${idx + 1}`}
            extra={
              <Space>
                <Button
                  size="small"
                  icon={<ArrowUpOutlined />}
                  disabled={idx === 0}
                  onClick={() => moveTask(idx, -1)}
                />
                <Button
                  size="small"
                  icon={<ArrowDownOutlined />}
                  disabled={idx === tasks.length - 1}
                  onClick={() => moveTask(idx, 1)}
                />
                <Button
                  size="small"
                  danger
                  icon={<DeleteOutlined />}
                  onClick={() => removeTask(idx)}
                />
              </Space>
            }
          >
            <Space
              direction={isMobile ? 'vertical' : 'horizontal'}
              wrap
              style={isMobile ? { width: '100%' } : undefined}
            >
              <Select
                placeholder="场景"
                style={{ width: isMobile ? '100%' : 150 }}
                value={t.scene_key}
                onChange={(v) => updateTask(idx, { scene_key: v })}
                options={sceneOpts}
              />
              <Select
                placeholder="客户性格"
                style={{ width: isMobile ? '100%' : 150 }}
                value={t.personality_key}
                onChange={(v) => updateTask(idx, { personality_key: v })}
                options={persOpts}
              />
              <Select
                mode="multiple"
                placeholder="目标维度"
                style={{ width: isMobile ? '100%' : 220 }}
                value={t.target_dims}
                onChange={(v) => updateTask(idx, { target_dims: v })}
                options={dimOpts}
              />
              <InputNumber
                addonBefore="局数"
                min={1}
                max={50}
                value={t.required_count}
                onChange={(v) => updateTask(idx, { required_count: v || 1 })}
                style={{ width: isMobile ? '100%' : 130 }}
              />
              <Select
                style={{ width: isMobile ? '100%' : 110 }}
                value={t.language}
                onChange={(v) => updateTask(idx, { language: v })}
                options={[
                  { value: 'zh', label: '中文' },
                  { value: 'es', label: '西班牙语' },
                ]}
              />
              <Input
                placeholder="备注（可选）"
                style={{ width: isMobile ? '100%' : 200 }}
                value={t.note}
                onChange={(e) => updateTask(idx, { note: e.target.value })}
              />
            </Space>
          </Card>
        ))}
        <Button type="dashed" block icon={<PlusOutlined />} onClick={() => setTasks((p) => [...p, emptyTask()])}>
          添加任务
        </Button>
      </Modal>

      {/* 指派 */}
      <Modal
        title={assignCourse ? `指派课程 · ${assignCourse.title}` : '指派课程'}
        open={assignModal}
        onOk={submitAssign}
        onCancel={() => setAssignModal(false)}
        width={isMobile ? '100%' : 480}
        destroyOnClose
      >
        <Text type="secondary">将为每位销售生成该课程下全部任务的定向训练。</Text>
        <Select
          mode="multiple"
          placeholder="选择销售（可多选）"
          style={{ width: '100%', marginTop: 12 }}
          value={assignSales}
          onChange={setAssignSales}
          options={sales.map((s) => ({ value: s, label: s }))}
          showSearch
        />
      </Modal>

      {/* 进度 */}
      <Modal
        title={enrollCourse ? `课程进度 · ${enrollCourse.title}` : '课程进度'}
        open={enrollModal}
        footer={null}
        onCancel={() => setEnrollModal(false)}
        width={isMobile ? '100%' : 640}
        destroyOnClose
      >
        {enrollments.length ? (
          <ResponsiveTable
            rowKey="id"
            dataSource={enrollments}
            columns={enrollColumns}
            size="small"
            pagination={false}
          />
        ) : (
          <Empty description="尚未指派" />
        )}
      </Modal>
    </Card>
  )
}
