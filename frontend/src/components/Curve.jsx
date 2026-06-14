import { palette } from '../theme/tokens.js'

// 轻量 SVG 折线图：展示信任/情绪/购买意愿随回合的变化（避免引入重型图表库）
const W = 520
const H = 200
const PAD = 28
const SERIES = [
  { key: 'trust', name: '信任', color: palette.wine },
  { key: 'emotion', name: '情绪', color: palette.gold },
  { key: 'purchase_intent', name: '购买意愿', color: palette.teal },
]

function toPoints(values) {
  const n = values.length
  if (n === 0) return ''
  const innerW = W - PAD * 2
  const innerH = H - PAD * 2
  return values
    .map((v, i) => {
      const x = PAD + (n === 1 ? innerW / 2 : (innerW * i) / (n - 1))
      const y = PAD + innerH - (Math.max(0, Math.min(100, v)) / 100) * innerH
      return `${x.toFixed(1)},${y.toFixed(1)}`
    })
    .join(' ')
}

export default function Curve({ curve }) {
  const rounds = curve?.rounds || []
  if (rounds.length === 0) return <div style={{ color: '#999' }}>暂无曲线数据</div>
  return (
    <div>
      <svg width={W} height={H} style={{ maxWidth: '100%' }}>
        <line x1={PAD} y1={H - PAD} x2={W - PAD} y2={H - PAD} stroke={palette.neutralGrid} />
        <line x1={PAD} y1={PAD} x2={PAD} y2={H - PAD} stroke={palette.neutralGrid} />
        {[0, 50, 100].map((g) => {
          const y = PAD + (H - PAD * 2) - (g / 100) * (H - PAD * 2)
          return (
            <g key={g}>
              <line x1={PAD} y1={y} x2={W - PAD} y2={y} stroke={palette.neutralGrid} />
              <text x={4} y={y + 4} fontSize="10" fill="#999">
                {g}
              </text>
            </g>
          )
        })}
        {SERIES.map((s) => (
          <polyline
            key={s.key}
            fill="none"
            stroke={s.color}
            strokeWidth="2"
            points={toPoints(curve[s.key] || [])}
          />
        ))}
      </svg>
      <div style={{ display: 'flex', gap: 16, marginTop: 8 }}>
        {SERIES.map((s) => (
          <span key={s.key} style={{ fontSize: 12 }}>
            <span
              style={{
                display: 'inline-block',
                width: 10,
                height: 10,
                background: s.color,
                marginRight: 4,
              }}
            />
            {s.name}
          </span>
        ))}
      </div>
    </div>
  )
}
