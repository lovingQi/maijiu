import { Empty, Tag, Tooltip } from 'antd'
import { palette } from '../theme/tokens.js'

// 渲染一段对话轮次（销售/AI客户气泡）。turns: [{turn_no, role, content, strategy, hidden_state}]
export default function ConversationView({ turns = [], showState = false }) {
  if (!turns || turns.length === 0) return <Empty description="暂无对话记录" />
  return (
    <div style={{ padding: 4 }}>
      {turns.map((t) => {
        const isSales = t.role === 'sales'
        const st = t.hidden_state || {}
        return (
          <div
            key={t.turn_no}
            style={{
              display: 'flex',
              justifyContent: isSales ? 'flex-end' : 'flex-start',
              margin: '8px 0',
            }}
          >
            <div
              style={{
                maxWidth: '78%',
                padding: '8px 12px',
                borderRadius: 10,
                background: isSales ? palette.wine : '#fff',
                color: isSales ? '#fff' : '#000',
                border: isSales ? 'none' : '1px solid #eee',
              }}
            >
              {!isSales && t.strategy && <Tag style={{ marginBottom: 4 }}>{t.strategy}</Tag>}
              <div>{t.content}</div>
              {showState && !isSales && t.hidden_state && (
                <Tooltip title="该轮客户隐藏状态快照">
                  <div style={{ marginTop: 6, fontSize: 12, color: '#888' }}>
                    信任 {st.trust} · 情绪 {st.emotion} · 购买意愿 {st.purchase_intent}
                    {st.objection_stack && st.objection_stack.length > 0
                      ? ` · 异议：${st.objection_stack.join('、')}`
                      : ''}
                  </div>
                </Tooltip>
              )}
            </div>
          </div>
        )
      })}
    </div>
  )
}
