import { useEffect, useState } from 'react'
import {
  Card,
  Button,
  Modal,
  Form,
  Input,
  Select,
  Tag,
  Space,
  message,
  Popconfirm,
} from 'antd'
import { api } from '../api.js'
import ResponsiveTable from '../components/ResponsiveTable.jsx'
import useIsMobile from '../hooks/useIsMobile.js'

const CATEGORIES = [
  { value: 'product', label: '产品' },
  { value: 'material', label: '物料' },
  { value: 'objection', label: '话术异议' },
  { value: 'brand_history', label: '品牌史' },
  { value: 'customer_profile', label: '客户画像' },
]
const CAT_LABEL = Object.fromEntries(CATEGORIES.map((c) => [c.value, c.label]))
const STATUS = {
  draft: { color: 'default', label: '草稿' },
  review: { color: 'processing', label: '提审' },
  published: { color: 'success', label: '已发布' },
  archived: { color: 'warning', label: '归档' },
}

export default function KnowledgePage() {
  const isMobile = useIsMobile()
  const [data, setData] = useState([])
  const [loading, setLoading] = useState(false)
  const [open, setOpen] = useState(false)
  const [editing, setEditing] = useState(null)
  const [form] = Form.useForm()

  const load = async () => {
    setLoading(true)
    try {
      const r = await api.listKnowledge({ limit: 100 })
      setData(r.items)
    } catch (e) {
      message.error('加载失败：' + e.message)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    load()
  }, [])

  const openCreate = () => {
    setEditing(null)
    form.resetFields()
    setOpen(true)
  }

  const openEdit = (row) => {
    setEditing(row)
    form.setFieldsValue({
      category: row.category,
      title: row.title,
      product_ref: row.product_ref,
      body: row.body,
      tags: row.tags || [],
    })
    setOpen(true)
  }

  const save = async () => {
    const values = await form.validateFields()
    try {
      if (editing) {
        await api.updateKnowledge(editing.id, values)
        message.success('已保存（需重新发布生效）')
      } else {
        await api.createKnowledge(values)
        message.success('已创建草稿')
      }
      setOpen(false)
      form.resetFields()
      setEditing(null)
      load()
    } catch (e) {
      message.error('保存失败：' + e.message)
    }
  }

  const submit = async (id) => {
    try {
      await api.submitKnowledge(id)
      message.success('已提审')
      load()
    } catch (e) {
      message.error('提审失败：' + e.message)
    }
  }

  const publish = async (id) => {
    try {
      const r = await api.publishKnowledge(id)
      message.success(`已发布，生成 ${r.chunks} 个切片`)
      load()
    } catch (e) {
      message.error('发布失败：' + e.message)
    }
  }

  const remove = async (id) => {
    try {
      await api.deleteKnowledge(id)
      message.success('已删除')
      load()
    } catch (e) {
      message.error('删除失败：' + e.message)
    }
  }

  const columns = [
    { title: 'ID', dataIndex: 'id', width: 64 },
    { title: '类别', dataIndex: 'category', width: 100, render: (c) => CAT_LABEL[c] || c },
    { title: '标题', dataIndex: 'title' },
    { title: '酒款', dataIndex: 'product_ref', width: 120, render: (v) => v || '-' },
    { title: '版本', dataIndex: 'version', width: 70 },
    {
      title: '状态',
      dataIndex: 'status',
      width: 100,
      render: (s) => <Tag color={STATUS[s]?.color}>{STATUS[s]?.label || s}</Tag>,
    },
    {
      title: '操作',
      width: 240,
      render: (_, row) => (
        <Space>
          <Button size="small" type="link" onClick={() => openEdit(row)}>
            编辑
          </Button>
          <Button size="small" type="link" onClick={() => submit(row.id)}>
            提审
          </Button>
          <Button size="small" type="link" onClick={() => publish(row.id)}>
            发布
          </Button>
          <Popconfirm title="确认删除？" onConfirm={() => remove(row.id)}>
            <Button size="small" type="link" danger>
              删除
            </Button>
          </Popconfirm>
        </Space>
      ),
    },
  ]

  return (
    <Card
      title="知识管理"
      extra={
        <Space>
          <Button onClick={load}>刷新</Button>
          <Button type="primary" onClick={openCreate}>
            新建知识
          </Button>
        </Space>
      }
    >
      <ResponsiveTable rowKey="id" loading={loading} dataSource={data} columns={columns} size="small" />

      <Modal
        title={editing ? `编辑知识条目 #${editing.id}` : '新建知识条目'}
        open={open}
        width={isMobile ? '94vw' : undefined}
        onCancel={() => {
          setOpen(false)
          setEditing(null)
        }}
        onOk={save}
      >
        <Form form={form} layout="vertical" initialValues={{ category: 'product' }}>
          <Form.Item name="category" label="类别" rules={[{ required: true }]}>
            <Select options={CATEGORIES} />
          </Form.Item>
          <Form.Item name="title" label="标题" rules={[{ required: true }]}>
            <Input placeholder="如：飞天茅台 53 度" />
          </Form.Item>
          <Form.Item name="product_ref" label="关联酒款">
            <Input placeholder="如：飞天茅台" />
          </Form.Item>
          <Form.Item name="tags" label="标签">
            <Select mode="tags" placeholder="回车添加标签" />
          </Form.Item>
          <Form.Item name="body" label="正文">
            <Input.TextArea rows={5} placeholder="产品参数 / 卖点 / 话术 / 客户画像等" />
          </Form.Item>
        </Form>
      </Modal>
    </Card>
  )
}
