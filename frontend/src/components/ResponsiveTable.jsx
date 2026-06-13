import { Table } from 'antd'
import useIsMobile from '../hooks/useIsMobile.js'

// 表格响应式包装：移动端注入横向滚动（scroll.x）兜底，避免列被挤压错乱；
// 桌面端（≥md）原样透传，布局像素级不变。
export default function ResponsiveTable(props) {
  const isMobile = useIsMobile()
  if (!isMobile) return <Table {...props} />
  const scroll = { x: 'max-content', ...(props.scroll || {}) }
  return <Table {...props} scroll={scroll} />
}
