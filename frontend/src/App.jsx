import { useEffect, useState } from 'react'
import { Button, Layout, Menu, Space, Tag, Typography } from 'antd'
import {
  CommentOutlined,
  QuestionCircleOutlined,
  DatabaseOutlined,
  DashboardOutlined,
  LogoutOutlined,
  HistoryOutlined,
  SettingOutlined,
  SlidersOutlined,
  AuditOutlined,
  SafetyOutlined,
  TeamOutlined,
} from '@ant-design/icons'
import { Routes, Route, useNavigate, useLocation, Navigate } from 'react-router-dom'
import PracticePage from './pages/PracticePage.jsx'
import QAPage from './pages/QAPage.jsx'
import KnowledgePage from './pages/KnowledgePage.jsx'
import MeteringPage from './pages/MeteringPage.jsx'
import HistoryPage from './pages/HistoryPage.jsx'
import ScoreConfigPage from './pages/ScoreConfigPage.jsx'
import AuditLogPage from './pages/AuditLogPage.jsx'
import SensitiveWordPage from './pages/SensitiveWordPage.jsx'
import UserAdminPage from './pages/UserAdminPage.jsx'
import LoginPage from './pages/LoginPage.jsx'
import { auth } from './api.js'

const { Header, Sider, Content } = Layout
const { Title } = Typography

// 用户端（全角色）
const USER_ITEMS = [
  { key: '/practice', icon: <CommentOutlined />, label: '销售陪练' },
  { key: '/qa', icon: <QuestionCircleOutlined />, label: '物料问答' },
  { key: '/history', icon: <HistoryOutlined />, label: '我的对练记录' },
]
// 管理后台（仅 admin/trainer）
const MANAGE_CHILDREN = [
  { key: '/knowledge', icon: <DatabaseOutlined />, label: '知识管理' },
  { key: '/score-config', icon: <SlidersOutlined />, label: '评分配置' },
  { key: '/audit', icon: <AuditOutlined />, label: '操作日志' },
  { key: '/sensitive', icon: <SafetyOutlined />, label: '敏感词' },
  { key: '/metering', icon: <DashboardOutlined />, label: '计量看板' },
]
// 仅 admin 的用户管理
const ADMIN_USER_CHILD = { key: '/users', icon: <TeamOutlined />, label: '用户管理' }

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
  const canManage = role === 'admin' || role === 'trainer'
  const isAdmin = role === 'admin'
  const manageChildren = isAdmin ? [...MANAGE_CHILDREN, ADMIN_USER_CHILD] : MANAGE_CHILDREN
  const menuItems = canManage
    ? [...USER_ITEMS, { key: 'manage', icon: <SettingOutlined />, label: '管理后台', children: manageChildren }]
    : USER_ITEMS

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
          defaultOpenKeys={['manage']}
          items={menuItems}
          onClick={({ key }) => {
            if (key.startsWith('/')) navigate(key)
          }}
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
            <Route path="/history" element={<HistoryPage />} />
            {canManage && <Route path="/knowledge" element={<KnowledgePage />} />}
            {canManage && <Route path="/score-config" element={<ScoreConfigPage />} />}
            {canManage && <Route path="/audit" element={<AuditLogPage />} />}
            {canManage && <Route path="/sensitive" element={<SensitiveWordPage />} />}
            {canManage && <Route path="/metering" element={<MeteringPage />} />}
            {isAdmin && <Route path="/users" element={<UserAdminPage />} />}
            <Route path="*" element={<Navigate to="/practice" replace />} />
          </Routes>
        </Content>
      </Layout>
    </Layout>
  )
}
