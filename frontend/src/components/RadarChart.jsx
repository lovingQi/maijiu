import { palette } from '../theme/tokens.js'

// 轻量 SVG 雷达图：展示各能力维度，可叠加对照层（团队平均 / 上一周期）。
// 含刻度数字（0/20/.../100）与每个维度的实际分值（参照常见雷达图样式）。
const SIZE = 360
const CX = SIZE / 2
const CY = SIZE / 2
const R = 120
const RINGS = [20, 40, 60, 80, 100]

function pt(angle, value) {
  const r = (Math.max(0, Math.min(100, value)) / 100) * R
  return [CX + r * Math.cos(angle), CY + r * Math.sin(angle)]
}

function polygon(data, accessor) {
  const n = data.length
  return data
    .map((d, i) => {
      const angle = -Math.PI / 2 + (i * 2 * Math.PI) / n
      const [x, y] = pt(angle, accessor(d, i))
      return `${x.toFixed(1)},${y.toFixed(1)}`
    })
    .join(' ')
}

// data: [{key,name,score,group}]；compareMap: { key: score }（对照层，可选）
export default function RadarChart({
  data = [],
  compareMap = null,
  valueLabel = '本人',
  compareLabel = '团队平均',
}) {
  if (!data.length) return <div style={{ color: '#999' }}>暂无能力数据</div>
  const n = data.length
  const hasCompare = compareMap && Object.keys(compareMap).length > 0
  return (
    <div>
      <svg width={SIZE} height={SIZE} style={{ maxWidth: '100%' }}>
        {RINGS.map((ring) => (
          <polygon
            key={ring}
            points={data
              .map((_, i) => {
                const angle = -Math.PI / 2 + (i * 2 * Math.PI) / n
                const [x, y] = pt(angle, ring)
                return `${x.toFixed(1)},${y.toFixed(1)}`
              })
              .join(' ')}
            fill="none"
            stroke={palette.neutralGrid}
          />
        ))}

        {/* 刻度数字：沿正上方轴标 0/20/.../100 */}
        {[0, ...RINGS].map((g) => {
          const y = CY - (g / 100) * R
          return (
            <text key={`tick-${g}`} x={CX + 4} y={y - 1} fontSize="9" fill="#aaa" textAnchor="start">
              {g}
            </text>
          )
        })}

        {/* 轴线 + 维度名 + 实际分值 */}
        {data.map((d, i) => {
          const angle = -Math.PI / 2 + (i * 2 * Math.PI) / n
          const [x, y] = pt(angle, 100)
          const [lx, ly] = pt(angle, 116)
          const anchor = Math.abs(lx - CX) < 8 ? 'middle' : lx > CX ? 'start' : 'end'
          return (
            <g key={d.key}>
              <line x1={CX} y1={CY} x2={x} y2={y} stroke={palette.neutralGrid} />
              <text x={lx} y={ly - 5} fontSize="11" fill="#666" textAnchor={anchor} dominantBaseline="middle">
                {d.name}
              </text>
              <text
                x={lx}
                y={ly + 9}
                fontSize="12"
                fontWeight="700"
                fill={palette.wine}
                textAnchor={anchor}
                dominantBaseline="middle"
              >
                {d.score}
              </text>
            </g>
          )
        })}

        {hasCompare && (
          <polygon
            points={polygon(data, (d) => compareMap[d.key] || 0)}
            fill="rgba(201,168,106,0.10)"
            stroke={palette.gold}
            strokeWidth="1.5"
            strokeDasharray="4 3"
          />
        )}
        <polygon
          points={polygon(data, (d) => d.score)}
          fill="rgba(124,31,43,0.18)"
          stroke={palette.wine}
          strokeWidth="2"
        />
      </svg>
      <div style={{ display: 'flex', gap: 16, marginTop: 4 }}>
        <span style={{ fontSize: 12 }}>
          <span style={{ display: 'inline-block', width: 10, height: 10, background: palette.wine, marginRight: 4 }} />
          {valueLabel}
        </span>
        {hasCompare && (
          <span style={{ fontSize: 12 }}>
            <span style={{ display: 'inline-block', width: 10, height: 10, background: palette.gold, marginRight: 4 }} />
            {compareLabel}
          </span>
        )}
      </div>
    </div>
  )
}
