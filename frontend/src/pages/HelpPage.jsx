import { Card, Typography, List, Button, Space, Divider } from 'antd'
import { ReadOutlined, PlayCircleOutlined } from '@ant-design/icons'
import { auth } from '../api.js'
import { HELP_CONTENT, ROLE_TITLE } from '../helpContent.js'

const { Title, Paragraph } = Typography

export default function HelpPage() {
  const role = auth.role() || 'sales'
  const sections = HELP_CONTENT[role] || HELP_CONTENT.sales
  const title = ROLE_TITLE[role] || ROLE_TITLE.sales

  const replayTour = () => {
    window.dispatchEvent(new Event('coach-replay-tour'))
  }

  return (
    <Card
      title={
        <Space>
          <ReadOutlined />
          帮助中心
        </Space>
      }
      extra={
        <Button icon={<PlayCircleOutlined />} onClick={replayTour}>
          重新观看新手引导
        </Button>
      }
    >
      <Title level={4} style={{ marginTop: 0 }}>
        {title}
      </Title>
      <Paragraph type="secondary">
        下面按功能分步说明，帮助你快速上手本系统。如需再次观看引导动画，可点右上角按钮。
      </Paragraph>
      {sections.map((sec, idx) => (
        <div key={sec.title}>
          {idx > 0 && <Divider />}
          <Title level={5}>
            {idx + 1}. {sec.title}
          </Title>
          <List
            size="small"
            dataSource={sec.points}
            renderItem={(p) => <List.Item>{p}</List.Item>}
          />
        </div>
      ))}
    </Card>
  )
}
