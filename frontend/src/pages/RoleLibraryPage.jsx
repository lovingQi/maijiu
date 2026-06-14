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
  Switch,
  Popconfirm,
  Collapse,
  Row,
  Col,
  Typography,
  message,
} from 'antd'
import { PlusOutlined } from '@ant-design/icons'
import { api, auth } from '../api.js'
import ResponsiveTable from '../components/ResponsiveTable.jsx'
import useIsMobile from '../hooks/useIsMobile.js'

const { Paragraph } = Typography

export default function RoleLibraryPage() {
  const isMobile = useIsMobile()
  const canManage = ['admin', 'trainer'].includes(auth.role())
  const [rows, setRows] = useState([])
  const [loading, setLoading] = useState(false)
  const [showInactive, setShowInactive] = useState(false)
  const [modalOpen, setModalOpen] = useState(false)
  const [editing, setEditing] = useState(null)
  const [form] = Form.useForm()

  const load = async () => {
    setLoading(true)
    try {
      const list = await api.listPersonalityDefs(canManage && showInactive)
      setRows(list || [])
    } catch (e) {
      message.error('加载角色失败：' + e.message)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    load()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [showInactive])

  const openCreate = () => {
    setEditing(null)
    form.resetFields()
    form.setFieldsValue({
      sample_weight: 1,
      init_trust: 30,
      init_emotion: 50,
      init_purchase_intent: 25,
      sort_order: 0,
      active: true,
      dynamics_json: '{}',
    })
    setModalOpen(true)
  }

  const openEdit = (row) => {
    setEditing(row)
    form.setFieldsValue({
      ...row,
      dynamics_json: JSON.stringify(row.dynamics || {}, null, 2),
    })
    setModalOpen(true)
  }

  const submit = async () => {
    const values = await form.validateFields()
    let dynamics = {}
    try {
      dynamics = values.dynamics_json ? JSON.parse(values.dynamics_json) : {}
    } catch (e) {
      message.error('动态参数 JSON 格式有误：' + e.message)
      return
    }
    const { dynamics_json, ...rest } = values
    const body = { ...rest, dynamics }
    try {
      if (editing) {
        await api.updatePersonality(editing.key, body)
        message.success('已更新角色')
      } else {
        await api.createPersonality(body)
        message.success('已新增角色')
      }
      setModalOpen(false)
      load()
    } catch (e) {
      message.error('保存失败：' + e.message)
    }
  }

  const disable = async (row) => {
    try {
      await api.deletePersonality(row.key)
      message.success('已停用')
      load()
    } catch (e) {
      message.error('停用失败：' + e.message)
    }
  }

  const enable = async (row) => {
    try {
      await api.updatePersonality(row.key, { active: true })
      message.success('已启用')
      load()
    } catch (e) {
      message.error('启用失败：' + e.message)
    }
  }

  const columns = [
    { title: '标识', dataIndex: 'key', width: 150 },
    { title: '名称', dataIndex: 'name', width: 130 },
    {
      title: '描述',
      dataIndex: 'description',
      render: (v) => (
        <Paragraph style={{ margin: 0 }} ellipsis={{ rows: 2, tooltip: v }}>
          {v}
        </Paragraph>
      ),
    },
    { title: '抽样权重', dataIndex: 'sample_weight', width: 90 },
    {
      title: '初始(信任/情绪/意愿)',
      width: 150,
      render: (_, r) => `${r.init_trust}/${r.init_emotion}/${r.init_purchase_intent}`,
    },
    {
      title: '状态',
      dataIndex: 'active',
      width: 80,
      render: (v) => (v ? <Tag color="success">启用</Tag> : <Tag>停用</Tag>),
    },
  ]
  if (canManage) {
    columns.push({
      title: '操作',
      width: 150,
      render: (_, row) => (
        <Space>
          <Button size="small" onClick={() => openEdit(row)}>
            编辑
          </Button>
          {row.active ? (
            <Popconfirm title="停用该角色？" onConfirm={() => disable(row)}>
              <Button size="small" danger>
                停用
              </Button>
            </Popconfirm>
          ) : (
            <Button size="small" type="link" onClick={() => enable(row)}>
              启用
            </Button>
          )}
        </Space>
      ),
    })
  }

  return (
    <Card
      title="角色库（客户性格）"
      loading={loading}
      extra={
        <Space>
          {canManage && (
            <Space size={4}>
              <span style={{ fontSize: 12 }}>含停用</span>
              <Switch size="small" checked={showInactive} onChange={setShowInactive} />
            </Space>
          )}
          {canManage && (
            <Button type="primary" icon={<PlusOutlined />} onClick={openCreate}>
              新增角色
            </Button>
          )}
        </Space>
      }
    >
      <ResponsiveTable rowKey="key" dataSource={rows} columns={columns} size="small" pagination={false} />

      <Modal
        title={editing ? `编辑角色 · ${editing.name}` : '新增角色'}
        open={modalOpen}
        onOk={submit}
        onCancel={() => setModalOpen(false)}
        width={isMobile ? '100%' : 640}
        destroyOnClose
      >
        <Form form={form} layout="vertical" preserve={false}>
          <Form.Item
            name="key"
            label="标识(key)"
            rules={[{ required: true, message: '请输入唯一标识' }]}
            extra="创建后不可修改，用于历史会话/任务引用"
          >
            <Input disabled={!!editing} placeholder="如 hesitant" />
          </Form.Item>
          <Form.Item name="name" label="名称" rules={[{ required: true, message: '请输入名称' }]}>
            <Input placeholder="如 犹豫纠结型" />
          </Form.Item>
          <Form.Item name="description" label="性格描述">
            <Input.TextArea rows={2} placeholder="该客户性格的整体特征" />
          </Form.Item>
          <Form.Item name="style" label="说话风格">
            <Input.TextArea rows={2} placeholder="语气、口头禅、表达习惯等" />
          </Form.Item>
          <Row gutter={12}>
            <Col xs={12} md={6}>
              <Form.Item name="sample_weight" label="抽样权重">
                <InputNumber min={0} step={0.1} style={{ width: '100%' }} />
              </Form.Item>
            </Col>
            <Col xs={12} md={6}>
              <Form.Item name="init_trust" label="初始信任">
                <InputNumber min={0} max={100} style={{ width: '100%' }} />
              </Form.Item>
            </Col>
            <Col xs={12} md={6}>
              <Form.Item name="init_emotion" label="初始情绪">
                <InputNumber min={0} max={100} style={{ width: '100%' }} />
              </Form.Item>
            </Col>
            <Col xs={12} md={6}>
              <Form.Item name="init_purchase_intent" label="初始意愿">
                <InputNumber min={0} max={100} style={{ width: '100%' }} />
              </Form.Item>
            </Col>
          </Row>
          <Row gutter={12}>
            <Col xs={12} md={6}>
              <Form.Item name="sort_order" label="排序值">
                <InputNumber min={0} style={{ width: '100%' }} />
              </Form.Item>
            </Col>
            <Col xs={12} md={6}>
              <Form.Item name="active" label="启用" valuePropName="checked">
                <Switch />
              </Form.Item>
            </Col>
          </Row>
          <Collapse
            ghost
            items={[
              {
                key: 'adv',
                label: '高级：动态参数(dynamics, JSON)',
                children: (
                  <Form.Item
                    name="dynamics_json"
                    extra="状态机/异议动态等高级配置，需为合法 JSON 对象"
                    style={{ marginBottom: 0 }}
                  >
                    <Input.TextArea rows={6} style={{ fontFamily: 'monospace' }} />
                  </Form.Item>
                ),
              },
            ]}
          />
        </Form>
      </Modal>
    </Card>
  )
}
