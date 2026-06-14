import { Avatar } from 'antd'
import { useAvatar } from '../avatars.js'

// 圆形头像 + 用户名，统一用于各处人名展示。无头像时显示用户名首字 + 按名取色底。
const BG = ['#7c1f2b', '#b23a4f', '#c9a86a', '#3fb6b2', '#8a6d3b', '#5b6b8a']

function colorOf(name) {
  let h = 0
  const s = name || ''
  for (let i = 0; i < s.length; i++) h = (h * 31 + s.charCodeAt(i)) >>> 0
  return BG[h % BG.length]
}

export default function UserBadge({
  username,
  avatar,
  size = 24,
  showName = true,
  gap = 8,
  onClick,
  style,
}) {
  const fromCache = useAvatar(username)
  const src = avatar || fromCache || undefined
  const ch = (username || '?').trim().charAt(0).toUpperCase()
  return (
    <span
      onClick={onClick}
      style={{
        display: 'inline-flex',
        alignItems: 'center',
        gap,
        cursor: onClick ? 'pointer' : undefined,
        ...style,
      }}
    >
      <Avatar
        size={size}
        src={src}
        style={src ? { flex: '0 0 auto' } : { background: colorOf(username), flex: '0 0 auto' }}
      >
        {src ? null : ch}
      </Avatar>
      {showName && <span>{username}</span>}
    </span>
  )
}
