// 轻量 SVG 雷达图：展示个人各能力维度，可叠加团队平均作对照（避免引入图表库）
const SIZE = 340
const CX = SIZE / 2
const CY = SIZE / 2
const R = 120
const RINGS = [25, 50, 75, 100]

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

// data: [{key,name,score,group}]；compareMap: { key: score }（团队平均，可选）
export default function RadarChart({ data = [], compareMap = null }) {
  if (!data.length) return <div style={{ color: '#999' }}>暂无能力数据</div>
  const n = data.length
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
            stroke="#eee"
          />
        ))}
        {data.map((d, i) => {
          const angle = -Math.PI / 2 + (i * 2 * Math.PI) / n
          const [x, y] = pt(angle, 100)
          const [lx, ly] = pt(angle, 122)
          return (
            <g key={d.key}>
              <line x1={CX} y1={CY} x2={x} y2={y} stroke="#eee" />
              <text
                x={lx}
                y={ly}
                fontSize="11"
                fill="#666"
                textAnchor={Math.abs(lx - CX) < 8 ? 'middle' : lx > CX ? 'start' : 'end'}
                dominantBaseline="middle"
              >
                {d.name}
              </text>
            </g>
          )
        })}
        {compareMap && (
          <polygon
            points={polygon(data, (d) => compareMap[d.key] || 0)}
            fill="rgba(235,87,87,0.06)"
            stroke="#eb5757"
            strokeWidth="1.5"
            strokeDasharray="4 3"
          />
        )}
        <polygon
          points={polygon(data, (d) => d.score)}
          fill="rgba(47,128,237,0.18)"
          stroke="#2f80ed"
          strokeWidth="2"
        />
      </svg>
      <div style={{ display: 'flex', gap: 16, marginTop: 4 }}>
        <span style={{ fontSize: 12 }}>
          <span style={{ display: 'inline-block', width: 10, height: 10, background: '#2f80ed', marginRight: 4 }} />
          本人
        </span>
        {compareMap && (
          <span style={{ fontSize: 12 }}>
            <span style={{ display: 'inline-block', width: 10, height: 10, background: '#eb5757', marginRight: 4 }} />
            团队平均
          </span>
        )}
      </div>
    </div>
  )
}
