import { palette } from '../theme/tokens.js'

// 双轴折线：训练人次（左轴）+ 平均得分（右轴，0~100）。SVG 轻量实现。
const W = 600
const H = 240
const PAD_L = 40
const PAD_R = 46
const PAD_T = 24
const PAD_B = 28

export default function OverviewTrend({ data = [] }) {
  if (!data.length) return <div style={{ color: '#999' }}>暂无趋势数据</div>
  const n = data.length
  const innerW = W - PAD_L - PAD_R
  const innerH = H - PAD_T - PAD_B
  const maxCount = Math.max(1, ...data.map((d) => d.count || 0))
  const x = (i) => PAD_L + (n === 1 ? innerW / 2 : (innerW * i) / (n - 1))
  const yCount = (v) => PAD_T + innerH - (Math.max(0, v) / maxCount) * innerH
  const yScore = (v) => PAD_T + innerH - (Math.max(0, Math.min(100, v)) / 100) * innerH

  const countPts = data.map((d, i) => `${x(i).toFixed(1)},${yCount(d.count || 0).toFixed(1)}`).join(' ')
  const scorePts = data.map((d, i) => `${x(i).toFixed(1)},${yScore(d.avg_score || 0).toFixed(1)}`).join(' ')

  const countTicks = Array.from(new Set([0, Math.ceil(maxCount / 2), maxCount]))
  const scoreTicks = [0, 50, 100]

  return (
    <div>
      <svg width={W} height={H} style={{ maxWidth: '100%' }}>
        {/* 横向网格 + 左右刻度 */}
        {scoreTicks.map((g) => {
          const y = yScore(g)
          return <line key={`grid-${g}`} x1={PAD_L} y1={y} x2={W - PAD_R} y2={y} stroke={palette.neutralGrid} />
        })}
        {countTicks.map((c) => (
          <text key={`lc-${c}`} x={PAD_L - 6} y={yCount(c) + 4} fontSize="10" fill={palette.wine} textAnchor="end">
            {c}
          </text>
        ))}
        {scoreTicks.map((g) => (
          <text key={`rc-${g}`} x={W - PAD_R + 6} y={yScore(g) + 4} fontSize="10" fill="#b08a3a" textAnchor="start">
            {g}
          </text>
        ))}

        {/* 平均得分（右轴） */}
        <polyline fill="none" stroke={palette.gold} strokeWidth="2" points={scorePts} />
        {data.map((d, i) => (
          <g key={`s-${i}`}>
            <circle cx={x(i)} cy={yScore(d.avg_score || 0)} r="3" fill={palette.gold} />
            <text x={x(i)} y={yScore(d.avg_score || 0) + 15} fontSize="9" fill="#b08a3a" textAnchor="middle">
              {d.avg_score ? d.avg_score : ''}
            </text>
          </g>
        ))}

        {/* 训练人次（左轴） */}
        <polyline fill="none" stroke={palette.wine} strokeWidth="2" points={countPts} />
        {data.map((d, i) => (
          <g key={`c-${i}`}>
            <circle cx={x(i)} cy={yCount(d.count || 0)} r="3" fill={palette.wine} />
            <text x={x(i)} y={yCount(d.count || 0) - 7} fontSize="9" fill={palette.wine} textAnchor="middle">
              {d.count || ''}
            </text>
          </g>
        ))}

        {/* X 轴日期 */}
        {data.map((d, i) => (
          <text key={`x-${i}`} x={x(i)} y={H - 8} fontSize="9" fill="#999" textAnchor="middle">
            {(d.date || '').slice(5)}
          </text>
        ))}
      </svg>
      <div style={{ display: 'flex', gap: 16, marginTop: 4 }}>
        <span style={{ fontSize: 12 }}>
          <span style={{ display: 'inline-block', width: 10, height: 10, background: palette.wine, marginRight: 4 }} />
          训练人次（左轴）
        </span>
        <span style={{ fontSize: 12 }}>
          <span style={{ display: 'inline-block', width: 10, height: 10, background: palette.gold, marginRight: 4 }} />
          平均得分（右轴）
        </span>
      </div>
    </div>
  )
}
