import { Layout, Menu, Typography } from 'antd'
import {
  CommentOutlined,
  QuestionCircleOutlined,
  DatabaseOutlined,
  DashboardOutlined,
} from '@ant-design/icons'
import { Routes, Route, useNavigate, useLocation, Navigate } from 'react-router-dom'
import PracticePage from './pages/PracticePage.jsx'
import QAPage from './pages/QAPage.jsx'
import KnowledgePage from './pages/KnowledgePage.jsx'
import MeteringPage from './pages/MeteringPage.jsx'

const { Header, Sider, Content } = Layout
const { Title } = Typography

const items = [
  { key: '/practice', icon: <CommentOutlined />, label: '销售陪练' },
  { key: '/qa', icon: <QuestionCircleOutlined />, label: '物料问答' },
  { key: '/knowledge', icon: <DatabaseOutlined />, label: '知识管理' },
  { key: '/metering', icon: <DashboardOutlined />, label: '计量看板' },
]

export default function App() {
  const navigate = useNavigate()
  const location = useLocation()
  const selected = '/' + (location.pathname.split('/')[1] || 'practice')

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
          items={items}
          onClick={({ key }) => navigate(key)}
        />
      </Sider>
      <Layout>
        <Header style={{ background: '#fff', paddingInline: 24 }}>
          <Title level={4} style={{ margin: '16px 0' }}>
            销售 AI 陪练系统 · 一期
          </Title>
        </Header>
        <Content style={{ margin: 16 }}>
          <Routes>
            <Route path="/" element={<Navigate to="/practice" replace />} />
            <Route path="/practice" element={<PracticePage />} />
            <Route path="/qa" element={<QAPage />} />
            <Route path="/knowledge" element={<KnowledgePage />} />
            <Route path="/metering" element={<MeteringPage />} />
          </Routes>
        </Content>
      </Layout>
    </Layout>
  )
}
