import { useEffect, useState } from 'react'
import { Button, Layout, Menu, Space, Tag, Typography } from 'antd'
import {
  CommentOutlined,
  QuestionCircleOutlined,
  DatabaseOutlined,
  DashboardOutlined,
  LogoutOutlined,
} from '@ant-design/icons'
import { Routes, Route, useNavigate, useLocation, Navigate } from 'react-router-dom'
import PracticePage from './pages/PracticePage.jsx'
import QAPage from './pages/QAPage.jsx'
import KnowledgePage from './pages/KnowledgePage.jsx'
import MeteringPage from './pages/MeteringPage.jsx'
import LoginPage from './pages/LoginPage.jsx'
import { auth } from './api.js'

const { Header, Sider, Content } = Layout
const { Title } = Typography

// 角色可见性：knowledge/metering 仅 admin/trainer
const ALL_ITEMS = [
  { key: '/practice', icon: <CommentOutlined />, label: '销售陪练', roles: ['admin', 'trainer', 'sales'] },
  { key: '/qa', icon: <QuestionCircleOutlined />, label: '物料问答', roles: ['admin', 'trainer', 'sales'] },
  { key: '/knowledge', icon: <DatabaseOutlined />, label: '知识管理', roles: ['admin', 'trainer'] },
  { key: '/metering', icon: <DashboardOutlined />, label: '计量看板', roles: ['admin', 'trainer'] },
]

export default function App() {
  const navigate = useNavigate()
  const location = useLocation()
  const [loggedIn, setLoggedIn] = useState(auth.isLoggedIn())
  const selected = '/' + (location.pathname.split('/')[1] || 'practice')

  useEffect(() => {
    const onUnauth = () => setLoggedIn(false)
    window.addEventListener('coach-unauthorized', onUnauth)
    return () => window.removeEventListener('coach-unauthorized', onUnauth)
  }, [])

  if (!loggedIn) {
    return <LoginPage onSuccess={() => setLoggedIn(true)} />
  }

  const role = auth.role()
  const items = ALL_ITEMS.filter((it) => it.roles.includes(role))
  const canManage = role === 'admin' || role === 'trainer'

  const logout = () => {
    auth.clear()
    setLoggedIn(false)
    navigate('/practice')
  }

  return (
    <Layout style={{ minHeight: '100vh' }}>
      <Sider breakpoint="lg" collapsedWidth="0">
        <div style={{ color: '#fff', padding: 16, fontWeight: 600, fontSize: 15 }}>
          销售 AI 陪练
        </div>
        <Menu
          theme="dark"
          mode="inline"
          selectedKeys={[selected]}
          items={items.map(({ key, icon, label }) => ({ key, icon, label }))}
          onClick={({ key }) => navigate(key)}
        />
      </Sider>
      <Layout>
        <Header
          style={{
            background: '#fff',
            paddingInline: 24,
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
          }}
        >
          <Title level={4} style={{ margin: '16px 0' }}>
            销售 AI 陪练系统 · 一期
          </Title>
          <Space>
            <span>{auth.username()}</span>
            <Tag color={canManage ? 'gold' : 'blue'}>{role}</Tag>
            <Button icon={<LogoutOutlined />} size="small" onClick={logout}>
              退出
            </Button>
          </Space>
        </Header>
        <Content style={{ margin: 16 }}>
          <Routes>
            <Route path="/" element={<Navigate to="/practice" replace />} />
            <Route path="/practice" element={<PracticePage />} />
            <Route path="/qa" element={<QAPage />} />
            {canManage && <Route path="/knowledge" element={<KnowledgePage />} />}
            {canManage && <Route path="/metering" element={<MeteringPage />} />}
            <Route path="*" element={<Navigate to="/practice" replace />} />
          </Routes>
        </Content>
      </Layout>
    </Layout>
  )
}
