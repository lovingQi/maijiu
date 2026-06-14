import { createContext, useContext, useEffect, useMemo, useState } from 'react'
import { ConfigProvider } from 'antd'
import zhCN from 'antd/locale/zh_CN'
import { getThemeConfig } from './tokens.js'

const THEME_KEY = 'coach_theme'

const ThemeModeContext = createContext({ mode: 'light', setMode: () => {}, toggle: () => {} })

export function useThemeMode() {
  return useContext(ThemeModeContext)
}

export default function ThemeProvider({ children }) {
  const [mode, setMode] = useState(() => {
    try {
      return localStorage.getItem(THEME_KEY) === 'dark' ? 'dark' : 'light'
    } catch (e) {
      return 'light'
    }
  })

  useEffect(() => {
    try {
      localStorage.setItem(THEME_KEY, mode)
    } catch (e) {
      /* ignore */
    }
    document.documentElement.dataset.theme = mode
  }, [mode])

  const ctx = useMemo(
    () => ({ mode, setMode, toggle: () => setMode((m) => (m === 'dark' ? 'light' : 'dark')) }),
    [mode],
  )

  return (
    <ThemeModeContext.Provider value={ctx}>
      <ConfigProvider locale={zhCN} theme={getThemeConfig(mode)}>
        {children}
      </ConfigProvider>
    </ThemeModeContext.Provider>
  )
}
