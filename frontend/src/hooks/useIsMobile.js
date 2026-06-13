import { Grid } from 'antd'

// 移动端判定：视口 < md(768px) 视为手机竖屏；≥768 一律保持桌面布局不变。
export default function useIsMobile() {
  const screens = Grid.useBreakpoint()
  return !screens.md
}
