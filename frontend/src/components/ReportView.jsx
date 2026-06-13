import { Card, Col, Row, Statistic, Progress, List, Tag, Timeline, Typography } from 'antd'
import Curve from './Curve.jsx'

const { Paragraph, Text } = Typography

const OUTCOME = {
  deal: { color: 'success', label: '成交' },
  no_deal: { color: 'error', label: '未成交' },
  undecided: { color: 'default', label: '未决' },
}

const ATTR_TYPE = {
  highlight: { color: 'green', label: '亮点' },
  mistake: { color: 'red', label: '失误' },
  objection: { color: 'blue', label: '异议化解' },
}

export default function ReportView({ report }) {
  if (!report) return null
  const outcome = OUTCOME[report.outcome] || OUTCOME.undecided
  const process = report.dimensions.filter((d) => d.group === 'process')
  const soft = report.dimensions.filter((d) => d.group === 'soft')

  const dimList = (data) => (
    <List
      size="small"
      dataSource={data}
      renderItem={(d) => (
        <List.Item>
          <div style={{ width: '100%' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between' }}>
              <Text>{d.dimension_name}</Text>
              <Text strong>{d.score}</Text>
            </div>
            <Progress percent={d.score} size="small" showInfo={false} />
            <div style={{ fontSize: 12, color: '#888' }}>{d.explanation}</div>
          </div>
        </List.Item>
      )}
    />
  )

  return (
    <div>
      <Row gutter={16}>
        <Col xs={12} md={6}>
          <Card>
            <Statistic title="过程力" value={report.process_score} suffix="分" />
          </Card>
        </Col>
        <Col xs={12} md={6}>
          <Card>
            <Statistic title="软实力" value={report.soft_score} suffix="分" />
          </Card>
        </Col>
        <Col xs={12} md={6}>
          <Card>
            <Statistic title="成交意愿" value={report.deal_score} suffix="分" />
          </Card>
        </Col>
        <Col xs={12} md={6}>
          <Card>
            <div style={{ color: '#888', fontSize: 14 }}>结果</div>
            <Tag color={outcome.color} style={{ marginTop: 8, fontSize: 16, padding: '4px 12px' }}>
              {outcome.label}
            </Tag>
          </Card>
        </Col>
      </Row>

      <Card title="总结" style={{ marginTop: 16 }}>
        <Paragraph>{report.summary}</Paragraph>
      </Card>

      {report.coach_review &&
        (report.coach_review.review || (report.coach_review.suggestions || []).length > 0) && (
          <Card title="AI 教练点评" style={{ marginTop: 16 }}>
            {report.coach_review.review && <Paragraph>{report.coach_review.review}</Paragraph>}
            {(report.coach_review.suggestions || []).length > 0 && (
              <div style={{ marginTop: 8 }}>
                <Text strong>改进建议</Text>
                <List
                  size="small"
                  dataSource={report.coach_review.suggestions}
                  renderItem={(s, i) => (
                    <List.Item>
                      {i + 1}. {s}
                    </List.Item>
                  )}
                />
              </div>
            )}
          </Card>
        )}

      <Row gutter={16} style={{ marginTop: 16 }}>
        <Col xs={24} md={12}>
          <Card title="过程力分项">{dimList(process)}</Card>
        </Col>
        <Col xs={24} md={12}>
          <Card title="软实力分项">{dimList(soft)}</Card>
        </Col>
      </Row>

      <Row gutter={16} style={{ marginTop: 16 }}>
        <Col xs={24} md={12}>
          <Card title="关键归因">
            <Timeline
              items={(report.attributions || []).map((a) => ({
                color: ATTR_TYPE[a.type]?.color || 'gray',
                children: (
                  <span>
                    <Tag color={ATTR_TYPE[a.type]?.color}>{ATTR_TYPE[a.type]?.label || a.type}</Tag>
                    第 {a.round_no ?? Math.ceil(a.turn_no / 2)} 轮：{a.desc}
                  </span>
                ),
              }))}
            />
          </Card>
        </Col>
        <Col xs={24} md={12}>
          <Card title="状态曲线">
            <Curve curve={report.curve} />
          </Card>
        </Col>
      </Row>
    </div>
  )
}
