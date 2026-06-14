import { useState } from 'react'
import { Card, Button, Upload, Space, Avatar, Tag, Typography, message } from 'antd'
import { UploadOutlined, DeleteOutlined } from '@ant-design/icons'
import { api, auth } from '../api.js'
import { fileToAvatarDataUrl } from '../avatarCrop.js'
import { setAvatar as setCacheAvatar } from '../avatars.js'

const { Title, Text } = Typography
const ROLE_LABEL = { admin: '管理员', trainer: '培训师', sales: '销售' }

export default function ProfilePage() {
  const username = auth.username()
  const role = auth.role()
  const [avatar, setAvatarState] = useState(auth.avatar() || '')
  const [saving, setSaving] = useState(false)

  const handleFile = async (file) => {
    setSaving(true)
    try {
      const dataurl = await fileToAvatarDataUrl(file)
      await api.setMyAvatar(dataurl)
      auth.setAvatar(dataurl)
      setCacheAvatar(username, dataurl)
      setAvatarState(dataurl)
      message.success('头像已更新')
    } catch (e) {
      message.error(e.message || '上传失败')
    } finally {
      setSaving(false)
    }
  }

  const beforeUpload = (file) => {
    handleFile(file)
    return false // 阻止 antd 自动上传，改由我们自行裁剪压缩后提交
  }

  const onRemove = async () => {
    setSaving(true)
    try {
      await api.setMyAvatar(null)
      auth.setAvatar(null)
      setCacheAvatar(username, null)
      setAvatarState('')
      message.success('已移除头像')
    } catch (e) {
      message.error(e.message || '操作失败')
    } finally {
      setSaving(false)
    }
  }

  return (
    <Card title="个人中心" style={{ maxWidth: 560 }}>
      <Space direction="vertical" size="large" style={{ width: '100%' }}>
        <Space align="center" size="large">
          <Avatar
            size={88}
            src={avatar || undefined}
            style={avatar ? undefined : { background: '#7c1f2b', fontSize: 32 }}
          >
            {avatar ? null : (username || '?').charAt(0).toUpperCase()}
          </Avatar>
          <div>
            <Title level={4} style={{ margin: 0 }}>
              {username}
            </Title>
            <Tag color={role === 'sales' ? 'blue' : 'gold'}>{ROLE_LABEL[role] || role}</Tag>
          </div>
        </Space>

        <div>
          <Space>
            <Upload accept="image/png,image/jpeg,image/webp" showUploadList={false} beforeUpload={beforeUpload}>
              <Button icon={<UploadOutlined />} loading={saving}>
                上传头像
              </Button>
            </Upload>
            {avatar && (
              <Button icon={<DeleteOutlined />} danger onClick={onRemove} disabled={saving}>
                移除头像
              </Button>
            )}
          </Space>
          <div style={{ marginTop: 8 }}>
            <Text type="secondary">支持 png / jpg / webp，将自动裁剪为正方形并压缩。</Text>
          </div>
        </div>
      </Space>
    </Card>
  )
}
