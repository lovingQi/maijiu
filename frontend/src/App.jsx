import { useEffect, useRef, useState } from 'react'
import { Button, Drawer, Grid, Layout, Menu, Space, Tag, Tooltip, Tour, Typography } from 'antd'
import {
  MenuOutlined,
  BulbOutlined,
  BulbFilled,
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
  ReadOutlined,
  KeyOutlined,
  RadarChartOutlined,
  TrophyOutlined,
  FileSearchOutlined,
  HomeOutlined,
  ThunderboltOutlined,
  AppstoreOutlined,
  UserSwitchOutlined,
  ScheduleOutlined,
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
import KeyAdminPage from './pages/KeyAdminPage.jsx'
import SysLogPage from './pages/SysLogPage.jsx'
import HelpPage from './pages/HelpPage.jsx'
import CapabilityPage from './pages/CapabilityPage.jsx'
import TeamCapabilityPage from './pages/TeamCapabilityPage.jsx'
import HomePage from './pages/HomePage.jsx'
import TrainingCenterPage from './pages/TrainingCenterPage.jsx'
import SceneLibraryPage from './pages/SceneLibraryPage.jsx'
import RoleLibraryPage from './pages/RoleLibraryPage.jsx'
import CourseAdminPage from './pages/CourseAdminPage.jsx'
import ProfilePage from './pages/ProfilePage.jsx'
import LoginPage from './pages/LoginPage.jsx'
import UserBadge from './components/UserBadge.jsx'
import { api, auth } from './api.js'
import { useThemeMode } from './theme/ThemeProvider.jsx'
import logo from './assets/logo.png'

const { Header, Sider, Content } = Layout
const { Title } = Typography

export default function App() {
  const navigate = useNavigate()
  const location = useLocation()
  const [loggedIn, setLoggedIn] = useState(auth.isLoggedIn())
  const [tourOpen, setTourOpen] = useState(false)
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false)
  const { mode, toggle } = useThemeMode()
  const screens = Grid.useBreakpoint()
  const showHamburger = !screens.lg
  const selected = '/' + (location.pathname.split('/')[1] || 'home')

  // 新手引导高亮目标
  const practiceRef = useRef(null)
  const qaRef = useRef(null)
  const historyRef = useRef(null)
  const helpRef = useRef(null)
  const manageRef = useRef(null)
  const usersRef = useRef(null)

  useEffect(() => {
    const onUnauth = () => setLoggedIn(false)
    window.addEventListener('coach-unauthorized', onUnauth)
    return () => window.removeEventListener('coach-unauthorized', onUnauth)
  }, [])

  // 首次登录自动引导（按账号，跨设备只一次）
  useEffect(() => {
    if (loggedIn && !auth.onboarded()) setTourOpen(true)
  }, [loggedIn])

  // 帮助中心「重新观看」入口
  useEffect(() => {
    const replay = () => setTourOpen(true)
    window.addEventListener('coach-replay-tour', replay)
    return () => window.removeEventListener('coach-replay-tour', replay)
  }, [])

  if (!loggedIn) {
    return <LoginPage onSuccess={() => setLoggedIn(true)} />
  }

  const role = auth.role()
  const canManage = role === 'admin' || role === 'trainer'
  const isAdmin = role === 'admin'

  const userItems = [
    { key: '/home', icon: <HomeOutlined />, label: '首页概览' },
    { key: '/practice', icon: <CommentOutlined />, label: <span ref={practiceRef}>陪练实战</span> },
    { key: '/training', icon: <ThunderboltOutlined />, label: '训练中心' },
    { key: '/qa', icon: <QuestionCircleOutlined />, label: <span ref={qaRef}>物料问答</span> },
    { key: '/history', icon: <HistoryOutlined />, label: <span ref={historyRef}>对练记录</span> },
    { key: '/capability', icon: <RadarChartOutlined />, label: '能力档案' },
    { key: '/help', icon: <ReadOutlined />, label: <span ref={helpRef}>帮助中心</span> },
  ]
  const manageChildren = [
    {
      type: 'group',
      label: '内容与训练',
      children: [
        { key: '/scenes', icon: <AppstoreOutlined />, label: '场景库' },
        { key: '/roles', icon: <UserSwitchOutlined />, label: '角色库' },
        { key: '/knowledge', icon: <DatabaseOutlined />, label: '知识管理' },
        { key: '/courses', icon: <ScheduleOutlined />, label: '课程管理' },
        { key: '/score-config', icon: <SlidersOutlined />, label: '评分配置' },
        { key: '/team-capability', icon: <TrophyOutlined />, label: '团队能力' },
      ],
    },
    {
      type: 'group',
      label: '安全合规',
      children: [
        { key: '/sensitive', icon: <SafetyOutlined />, label: '敏感词' },
        { key: '/audit', icon: <AuditOutlined />, label: '操作日志' },
      ],
    },
    {
      type: 'group',
      label: '系统',
      children: [
        { key: '/metering', icon: <DashboardOutlined />, label: '计量看板' },
        ...(isAdmin
          ? [
              { key: '/users', icon: <TeamOutlined />, label: <span ref={usersRef}>用户管理</span> },
              { key: '/keys', icon: <KeyOutlined />, label: '密钥管理' },
              { key: '/syslog', icon: <FileSearchOutlined />, label: '系统日志' },
            ]
          : []),
      ],
    },
  ]
  const menuItems = canManage
    ? [
        ...userItems,
        {
          key: 'manage',
          icon: <SettingOutlined />,
          label: <span ref={manageRef}>管理后台</span>,
          children: manageChildren,
        },
      ]
    : userItems

  const tourSteps = [
    { title: '销售陪练', description: '点此开始与 AI 客户进行销售对练，可选场景、模型与语音。', target: () => practiceRef.current },
    { title: '物料问答', description: '就产品/物料知识向 AI 提问，答案会标注来源。', target: () => qaRef.current },
    { title: '我的对练记录', description: '查看历史对练、生成战报、回放对话过程，并可按状态/结果筛选。', target: () => historyRef.current },
    { title: '帮助中心', description: '随时回到这里查看分步使用说明，或重看本引导。', target: () => helpRef.current },
    ...(canManage
      ? [{ title: '管理后台', description: '维护知识库、评分配置，查看操作日志/敏感词/计量看板。', target: () => manageRef.current }]
      : []),
    ...(isAdmin
      ? [{ title: '用户管理', description: '新增/停用用户、重置密码、调整角色。', target: () => usersRef.current }]
      : []),
  ]

  const closeTour = () => {
    setTourOpen(false)
    if (!auth.onboarded()) {
      api
        .markOnboarded()
        .then(() => auth.setOnboarded(true))
        .catch(() => {})
    }
  }

  const logout = () => {
    auth.clear()
    setLoggedIn(false)
    navigate('/home')
  }

  return (
    <Layout style={{ minHeight: '100vh' }}>
      <Sider className="brand-sider" breakpoint="lg" collapsedWidth="0">
        <div className="brand-logo-wrap">
          <img className="brand-logo" src={logo} alt="销售 AI 陪练" />
          <span className="brand-title">销售 AI 陪练</span>
        </div>
        <Menu
          theme="dark"
          mode="inline"
          style={{ background: 'transparent' }}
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
          className="brand-header"
          style={{
            paddingInline: showHamburger ? 12 : 24,
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
          }}
        >
          <Space>
            {showHamburger && (
              <Button
                type="text"
                aria-label="菜单"
                icon={<MenuOutlined />}
                onClick={() => setMobileMenuOpen(true)}
              />
            )}
            <Title level={4} style={{ margin: '16px 0' }}>
              {showHamburger ? 'AI 陪练' : '销售 AI 陪练系统 · 一期'}
            </Title>
          </Space>
          <Space>
            <Tooltip title={mode === 'dark' ? '切换到浅色' : '切换到暗色'}>
              <Button
                type="text"
                aria-label="切换明暗主题"
                icon={mode === 'dark' ? <BulbFilled /> : <BulbOutlined />}
                onClick={toggle}
              />
            </Tooltip>
            <UserBadge
              username={auth.username()}
              avatar={auth.avatar()}
              size={28}
              onClick={() => navigate('/profile')}
            />
            <Tag color={canManage ? 'gold' : 'blue'}>{role}</Tag>
            <Button icon={<LogoutOutlined />} size="small" onClick={logout}>
              退出
            </Button>
          </Space>
        </Header>
        <Content style={{ margin: 16 }}>
          <Routes>
            <Route path="/" element={<Navigate to="/home" replace />} />
            <Route path="/home" element={<HomePage />} />
            <Route path="/practice" element={<PracticePage />} />
            <Route path="/training" element={<TrainingCenterPage />} />
            <Route path="/qa" element={<QAPage />} />
            <Route path="/history" element={<HistoryPage />} />
            <Route path="/capability" element={<CapabilityPage />} />
            <Route path="/profile" element={<ProfilePage />} />
            {canManage && <Route path="/scenes" element={<SceneLibraryPage />} />}
            {canManage && <Route path="/roles" element={<RoleLibraryPage />} />}
            <Route path="/help" element={<HelpPage />} />
            {canManage && <Route path="/courses" element={<CourseAdminPage />} />}
            {canManage && <Route path="/team-capability" element={<TeamCapabilityPage />} />}
            {canManage && <Route path="/knowledge" element={<KnowledgePage />} />}
            {canManage && <Route path="/score-config" element={<ScoreConfigPage />} />}
            {canManage && <Route path="/audit" element={<AuditLogPage />} />}
            {canManage && <Route path="/sensitive" element={<SensitiveWordPage />} />}
            {canManage && <Route path="/metering" element={<MeteringPage />} />}
            {isAdmin && <Route path="/users" element={<UserAdminPage />} />}
            {isAdmin && <Route path="/keys" element={<KeyAdminPage />} />}
            {isAdmin && <Route path="/syslog" element={<SysLogPage />} />}
            <Route path="*" element={<Navigate to="/home" replace />} />
          </Routes>
        </Content>
      </Layout>
      <Drawer
        className="brand-drawer"
        placement="left"
        open={mobileMenuOpen}
        onClose={() => setMobileMenuOpen(false)}
        width={240}
        title={<span style={{ color: '#fff' }}>销售 AI 陪练</span>}
        closeIcon={<span style={{ color: '#fff', fontSize: 18 }}>×</span>}
      >
        <Menu
          theme="dark"
          mode="inline"
          style={{ background: 'transparent' }}
          selectedKeys={[selected]}
          defaultOpenKeys={['manage']}
          items={menuItems}
          onClick={({ key }) => {
            if (key.startsWith('/')) {
              navigate(key)
              setMobileMenuOpen(false)
            }
          }}
        />
      </Drawer>
      <Tour open={tourOpen} onClose={closeTour} onFinish={closeTour} steps={tourSteps} />
    </Layout>
  )
}
