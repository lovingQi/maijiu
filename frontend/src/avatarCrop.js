// 选图 -> 居中正方形裁剪 -> 缩放 256x256 -> jpeg data-url（控制体积）。无第三方依赖。
const ACCEPT = ['image/png', 'image/jpeg', 'image/webp']
const SIZE = 256
const MAX_LEN = 480 * 1024 // data-url 文本上限（后端限 700000）

export function fileToAvatarDataUrl(file) {
  return new Promise((resolve, reject) => {
    if (!file) return reject(new Error('未选择文件'))
    if (!ACCEPT.includes(file.type)) return reject(new Error('仅支持 png / jpg / webp 图片'))
    const url = URL.createObjectURL(file)
    const img = new Image()
    img.onload = () => {
      URL.revokeObjectURL(url)
      const side = Math.min(img.width, img.height)
      const sx = (img.width - side) / 2
      const sy = (img.height - side) / 2
      const canvas = document.createElement('canvas')
      canvas.width = SIZE
      canvas.height = SIZE
      const ctx = canvas.getContext('2d')
      ctx.drawImage(img, sx, sy, side, side, 0, 0, SIZE, SIZE)
      let q = 0.85
      let out = canvas.toDataURL('image/jpeg', q)
      while (out.length > MAX_LEN && q > 0.4) {
        q -= 0.15
        out = canvas.toDataURL('image/jpeg', q)
      }
      if (out.length > MAX_LEN) return reject(new Error('图片过大，请换一张更小的图'))
      resolve(out)
    }
    img.onerror = () => {
      URL.revokeObjectURL(url)
      reject(new Error('图片读取失败'))
    }
    img.src = url
  })
}
