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
  Typography,
  message,
} from 'antd'
import { PlusOutlined } from '@ant-design/icons'
import { api, auth } from '../api.js'
import ResponsiveTable from '../components/ResponsiveTable.jsx'
import useIsMobile from '../hooks/useIsMobile.js'

const { Paragraph } = Typography

export default function SceneLibraryPage() {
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
      const list = await api.listScenes(canManage && showInactive)
      setRows(list || [])
    } catch (e) {
      message.error('加载场景失败：' + e.message)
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
    form.setFieldsValue({ sort_order: 0, active: true })
    setModalOpen(true)
  }

  const openEdit = (row) => {
    setEditing(row)
    form.setFieldsValue(row)
    setModalOpen(true)
  }

  const submit = async () => {
    const values = await form.validateFields()
    try {
      if (editing) {
        await api.updateScene(editing.key, values)
        message.success('已更新场景')
      } else {
        await api.createScene(values)
        message.success('已新增场景')
      }
      setModalOpen(false)
      load()
    } catch (e) {
      message.error('保存失败：' + e.message)
    }
  }

  const disable = async (row) => {
    try {
      await api.deleteScene(row.key)
      message.success('已停用')
      load()
    } catch (e) {
      message.error('停用失败：' + e.message)
    }
  }

  const enable = async (row) => {
    try {
      await api.updateScene(row.key, { active: true })
      message.success('已启用')
      load()
    } catch (e) {
      message.error('启用失败：' + e.message)
    }
  }

  const columns = [
    { title: '标识', dataIndex: 'key', width: 140 },
    { title: '名称', dataIndex: 'name', width: 160 },
    {
      title: '场景背景',
      dataIndex: 'context',
      render: (v) => (
        <Paragraph style={{ margin: 0 }} ellipsis={{ rows: 2, tooltip: v }}>
          {v}
        </Paragraph>
      ),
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
            <Popconfirm title="停用该场景？" onConfirm={() => disable(row)}>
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
      title="场景库"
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
              新增场景
            </Button>
          )}
        </Space>
      }
    >
      <ResponsiveTable rowKey="key" dataSource={rows} columns={columns} size="small" pagination={false} />

      <Modal
        title={editing ? `编辑场景 · ${editing.name}` : '新增场景'}
        open={modalOpen}
        onOk={submit}
        onCancel={() => setModalOpen(false)}
        width={isMobile ? '100%' : 560}
        destroyOnClose
      >
        <Form form={form} layout="vertical" preserve={false}>
          <Form.Item
            name="key"
            label="标识(key)"
            rules={[{ required: true, message: '请输入唯一标识' }]}
            extra="创建后不可修改，用于历史会话引用"
          >
            <Input disabled={!!editing} placeholder="如 retail_store" />
          </Form.Item>
          <Form.Item name="name" label="名称" rules={[{ required: true, message: '请输入名称' }]}>
            <Input placeholder="如 烟酒零售店" />
          </Form.Item>
          <Form.Item name="context" label="场景背景">
            <Input.TextArea rows={4} placeholder="描述客户所处的销售场景情境" />
          </Form.Item>
          <Form.Item name="sort_order" label="排序值" extra="数值越小越靠前">
            <InputNumber min={0} style={{ width: 160 }} />
          </Form.Item>
          <Form.Item name="active" label="启用" valuePropName="checked">
            <Switch />
          </Form.Item>
        </Form>
      </Modal>
    </Card>
  )
}
