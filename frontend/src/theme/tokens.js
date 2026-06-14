import { theme as antdTheme } from 'antd'

// 品牌色板（与全局 CSS 变量保持一致；图表/气泡等也从此处取色，避免散落硬编码）
export const palette = {
  wine: '#7c1f2b',
  wineDeep: '#3a0d13',
  wineBright: '#b23a4f', // 暗色模式下更亮的主色
  gold: '#c9a86a',
  goldSoft: '#dcc18f',
  ivory: '#f4ece0',
  ivoryCard: '#fbf7f0',
  charcoal: '#0f1115',
  teal: '#3fb6b2', // 图表第三序列 / 数据高亮
  neutralGrid: '#e7e0d4', // 浅色网格线
  neutralGridDark: 'rgba(201,168,106,0.18)',
}

const FONT_SANS =
  "-apple-system, BlinkMacSystemFont, 'PingFang SC', 'Microsoft YaHei', 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif"

// 侧栏菜单（深色 Menu）在酒红渐变上的金色选中态
const menuTokens = {
  darkItemBg: 'transparent',
  darkSubMenuItemBg: 'transparent',
  darkPopupBg: palette.wineDeep,
  darkItemColor: 'rgba(247,242,233,0.75)',
  darkItemHoverBg: 'rgba(201,168,106,0.10)',
  darkItemHoverColor: '#f7f2e9',
  darkItemSelectedBg: 'rgba(201,168,106,0.18)',
  darkItemSelectedColor: '#f3e6c8',
  darkGroupTitleColor: 'rgba(220,193,143,0.65)',
}

const lightTheme = {
  token: {
    colorPrimary: palette.wine,
    colorInfo: palette.wine,
    colorLink: palette.wine,
    borderRadius: 10,
    colorBgLayout: palette.ivory,
    fontFamily: FONT_SANS,
  },
  components: {
    Layout: {
      headerBg: palette.ivoryCard,
      bodyBg: palette.ivory,
      siderBg: 'transparent',
    },
    Menu: { ...menuTokens },
    Card: { borderRadiusLG: 14 },
  },
}

const darkTheme = {
  algorithm: antdTheme.darkAlgorithm,
  token: {
    colorPrimary: palette.wineBright,
    colorInfo: palette.wineBright,
    colorLink: palette.goldSoft,
    borderRadius: 10,
    colorBgLayout: palette.charcoal,
    fontFamily: FONT_SANS,
  },
  components: {
    Layout: {
      headerBg: 'rgba(20,22,26,0.72)',
      bodyBg: palette.charcoal,
      siderBg: 'transparent',
    },
    Menu: { ...menuTokens },
    Card: { borderRadiusLG: 14 },
  },
}

export function getThemeConfig(mode) {
  return mode === 'dark' ? darkTheme : lightTheme
}
