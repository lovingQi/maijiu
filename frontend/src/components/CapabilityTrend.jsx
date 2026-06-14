import { palette } from '../theme/tokens.js'

// 轻量 SVG 折线：最近 N 局过程力/软实力/成交分趋势（E1）
const W = 520
const H = 200
const PAD = 28
const SERIES = [
  { key: 'process', name: '过程力', color: palette.wine },
  { key: 'soft', name: '软实力', color: palette.gold },
  { key: 'deal', name: '成交分', color: palette.teal },
]

function toPoints(trend, key) {
  const n = trend.length
  if (n === 0) return ''
  const innerW = W - PAD * 2
  const innerH = H - PAD * 2
  return trend
    .map((d, i) => {
      const x = PAD + (n === 1 ? innerW / 2 : (innerW * i) / (n - 1))
      const v = Math.max(0, Math.min(100, d[key] || 0))
      const y = PAD + innerH - (v / 100) * innerH
      return `${x.toFixed(1)},${y.toFixed(1)}`
    })
    .join(' ')
}

export default function CapabilityTrend({ trend = [] }) {
  if (!trend.length) return <div style={{ color: '#999' }}>暂无趋势数据（完成对练并生成战报后显示）</div>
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
          <polyline key={s.key} fill="none" stroke={s.color} strokeWidth="2" points={toPoints(trend, s.key)} />
        ))}
      </svg>
      <div style={{ display: 'flex', gap: 16, marginTop: 8 }}>
        {SERIES.map((s) => (
          <span key={s.key} style={{ fontSize: 12 }}>
            <span style={{ display: 'inline-block', width: 10, height: 10, background: s.color, marginRight: 4 }} />
            {s.name}
          </span>
        ))}
      </div>
    </div>
  )
}
