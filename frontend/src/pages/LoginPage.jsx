import { useState } from 'react'
import { Button, Card, Form, Input, Typography, message } from 'antd'
import { LockOutlined, UserOutlined } from '@ant-design/icons'
import { api, auth } from '../api.js'
import logo from '../assets/logo.png'

const { Title, Paragraph } = Typography

export default function LoginPage({ onSuccess }) {
  const [loading, setLoading] = useState(false)

  const onFinish = async (values) => {
    setLoading(true)
    try {
      const res = await api.login(values.username, values.password)
      auth.save(res)
      message.success(`欢迎，${res.username}（${res.role}）`)
      onSuccess?.()
    } catch (e) {
      message.error(e.message || '登录失败')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="brand-login">
      <Card style={{ width: 360 }}>
        <div style={{ textAlign: 'center', marginBottom: 8 }}>
          <img src={logo} alt="销售 AI 陪练" style={{ width: 56, height: 56, objectFit: 'contain' }} />
        </div>
        <Title level={3} className="brand-title" style={{ textAlign: 'center', marginBottom: 4 }}>
          销售 AI 陪练系统
        </Title>
        <Paragraph type="secondary" style={{ textAlign: 'center' }}>
          请登录以继续
        </Paragraph>
        <Form layout="vertical" onFinish={onFinish}>
          <Form.Item name="username" rules={[{ required: true, message: '请输入用户名' }]}>
            <Input prefix={<UserOutlined />} placeholder="用户名" size="large" />
          </Form.Item>
          <Form.Item name="password" rules={[{ required: true, message: '请输入密码' }]}>
            <Input.Password prefix={<LockOutlined />} placeholder="密码" size="large" />
          </Form.Item>
          <Button type="primary" htmlType="submit" block size="large" loading={loading}>
            登录
          </Button>
        </Form>
      </Card>
    </div>
  )
}
