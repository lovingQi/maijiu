import { useEffect, useState } from 'react'
import { Card, Tag, Button, Space, Modal, Form, Input, Select, Switch, Upload, message, Popconfirm, Tooltip } from 'antd'
import { api, auth } from '../api.js'
import ResponsiveTable from '../components/ResponsiveTable.jsx'
import UserBadge from '../components/UserBadge.jsx'
import useIsMobile from '../hooks/useIsMobile.js'
import { fileToAvatarDataUrl } from '../avatarCrop.js'
import { setAvatar as setCacheAvatar } from '../avatars.js'

const ROLES = [
  { value: 'admin', label: '管理员 admin' },
  { value: 'trainer', label: '培训部 trainer' },
  { value: 'sales', label: '销售 sales' },
]

export default function UserAdminPage() {
  const isMobile = useIsMobile()
  const me = auth.username()
  const [data, setData] = useState([])
  const [loading, setLoading] = useState(false)
  const [createOpen, setCreateOpen] = useState(false)
  const [pwdOpen, setPwdOpen] = useState(false)
  const [current, setCurrent] = useState(null)
  const [createForm] = Form.useForm()
  const [pwdForm] = Form.useForm()

  const load = async () => {
    setLoading(true)
    try {
      const r = await api.listUsers()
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

  const doCreate = async () => {
    try {
      const v = await createForm.validateFields()
      await api.createUser(v)
      message.success('已新增用户')
      setCreateOpen(false)
      createForm.resetFields()
      load()
    } catch (e) {
      if (e?.errorFields) return
      message.error('新增失败：' + e.message)
    }
  }

  const doResetPwd = async () => {
    try {
      const v = await pwdForm.validateFields()
      await api.setUserPassword(current.id, v.password)
      message.success('密码已重置')
      setPwdOpen(false)
      pwdForm.resetFields()
    } catch (e) {
      if (e?.errorFields) return
      message.error('重置失败：' + e.message)
    }
  }

  const changeRole = async (row, role) => {
    try {
      await api.setUserRole(row.id, role)
      message.success('角色已更新')
      load()
    } catch (e) {
      message.error('修改失败：' + e.message)
    }
  }

  const toggleActive = async (row) => {
    try {
      await api.setUserActive(row.id, !row.active)
      message.success(row.active ? '已停用' : '已启用')
      load()
    } catch (e) {
      message.error('操作失败：' + e.message)
    }
  }

  const toggleFeature = async (row, enabled) => {
    try {
      await api.setUserFeature(row.id, 'ai_coach', enabled)
      message.success(enabled ? '已开启 AI 销售建议' : '已关闭 AI 销售建议')
      load()
    } catch (e) {
      message.error('操作失败：' + e.message)
    }
  }

  const doDelete = async (row) => {
    try {
      await api.deleteUser(row.id)
      message.success('已删除用户')
      load()
    } catch (e) {
      message.error('删除失败：' + e.message)
    }
  }

  const uploadAvatar = (row) => (file) => {
    fileToAvatarDataUrl(file)
      .then((dataurl) =>
        api.setUserAvatar(row.id, dataurl).then(() => {
          setCacheAvatar(row.username, dataurl)
          if (row.username === me) auth.setAvatar(dataurl)
          message.success(`已更新 ${row.username} 的头像`)
          load()
        }),
      )
      .catch((e) => message.error(e.message || '上传失败'))
    return false
  }

  const columns = [
    { title: 'ID', dataIndex: 'id', width: 64 },
    {
      title: '用户名',
      dataIndex: 'username',
      render: (u, row) => (
        <Space>
          <UserBadge username={u} avatar={row.avatar} size={22} />
          {u === me && <Tag color="purple">我</Tag>}
        </Space>
      ),
    },
    {
      title: '角色',
      dataIndex: 'role',
      width: 180,
      render: (role, row) => (
        <Select
          size="small"
          value={role}
          options={ROLES}
          style={{ width: 150 }}
          onChange={(v) => changeRole(row, v)}
        />
      ),
    },
    {
      title: '状态',
      dataIndex: 'active',
      width: 90,
      render: (a) => <Tag color={a ? 'success' : 'default'}>{a ? '启用' : '停用'}</Tag>,
    },
    {
      title: 'AI 建议',
      dataIndex: 'ai_coach',
      width: 100,
      render: (v, row) => (
        <Switch size="small" checked={!!v} onChange={(checked) => toggleFeature(row, checked)} />
      ),
    },
    {
      title: '操作',
      width: 300,
      render: (_, row) => {
        const otherActiveAdmins = data.filter(
          (u) => u.role === 'admin' && u.active && u.id !== row.id
        ).length
        const disabledDelete =
          row.username === me || (row.role === 'admin' && otherActiveAdmins === 0)
        const deleteBtn = (
          <Button size="small" danger disabled={disabledDelete}>
            删除
          </Button>
        )
        return (
          <Space>
            <Upload
              accept="image/png,image/jpeg,image/webp"
              showUploadList={false}
              beforeUpload={uploadAvatar(row)}
            >
              <Button size="small">头像</Button>
            </Upload>
            <Button
              size="small"
              onClick={() => {
                setCurrent(row)
                setPwdOpen(true)
              }}
            >
              改密码
            </Button>
            <Popconfirm
              title={row.active ? `确认停用 ${row.username}？` : `确认启用 ${row.username}？`}
              onConfirm={() => toggleActive(row)}
            >
              <Button size="small" danger={row.active}>
                {row.active ? '停用' : '启用'}
              </Button>
            </Popconfirm>
            {disabledDelete ? (
              <Tooltip title={row.username === me ? '不能删除自己' : '必须至少保留一个可用管理员'}>
                {deleteBtn}
              </Tooltip>
            ) : (
              <Popconfirm
                title={`确认彻底删除 ${row.username}？该用户的全部历史数据将一并删除且不可恢复`}
                onConfirm={() => doDelete(row)}
              >
                {deleteBtn}
              </Popconfirm>
            )}
          </Space>
        )
      },
    },
  ]

  return (
    <Card
      title="用户管理"
      extra={
        <Space>
          <Button type="primary" onClick={() => setCreateOpen(true)}>
            新增用户
          </Button>
          <Button onClick={load}>刷新</Button>
        </Space>
      }
    >
      <ResponsiveTable rowKey="id" loading={loading} dataSource={data} columns={columns} size="small" />

      <Modal title="新增用户" open={createOpen} onOk={doCreate} onCancel={() => setCreateOpen(false)} destroyOnClose width={isMobile ? '94vw' : undefined}>
        <Form form={createForm} layout="vertical" initialValues={{ role: 'sales' }}>
          <Form.Item name="username" label="用户名" rules={[{ required: true, message: '请输入用户名' }]}>
            <Input placeholder="登录用户名" />
          </Form.Item>
          <Form.Item
            name="password"
            label="初始密码"
            rules={[{ required: true, min: 6, message: '至少 6 位' }]}
          >
            <Input.Password placeholder="至少 6 位" />
          </Form.Item>
          <Form.Item name="role" label="角色" rules={[{ required: true }]}>
            <Select options={ROLES} />
          </Form.Item>
        </Form>
      </Modal>

      <Modal
        title={current ? `重置密码 · ${current.username}` : '重置密码'}
        open={pwdOpen}
        onOk={doResetPwd}
        onCancel={() => setPwdOpen(false)}
        destroyOnClose
        width={isMobile ? '94vw' : undefined}
      >
        <Form form={pwdForm} layout="vertical">
          <Form.Item
            name="password"
            label="新密码"
            rules={[{ required: true, min: 6, message: '至少 6 位' }]}
          >
            <Input.Password placeholder="至少 6 位" />
          </Form.Item>
        </Form>
      </Modal>
    </Card>
  )
}
