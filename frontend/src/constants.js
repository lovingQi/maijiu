// 客户性格兜底清单：正常运行时由 /personas/personalities 接口动态获取，
// 此处仅作为接口不可用时的回退（与后端 catalog 初始种子一致）。
export const PERSONALITY_OPTIONS = [
  { value: 'aggressive_bargainer', label: '强势压价型' },
  { value: 'hesitant', label: '犹豫纠结型' },
  { value: 'expert', label: '专业懂行型' },
  { value: 'easygoing', label: '随和好说话型' },
  { value: 'novice', label: '外行小白型' },
  { value: 'enthusiastic_rambler', label: '热情跑题型' },
  { value: 'face_driven', label: '面子驱动型' },
  { value: 'penny_pincher', label: '精打细算型' },
  { value: 'aloof_silent', label: '高冷沉默型' },
  { value: 'impulsive_regretful', label: '冲动易反悔型' },
  { value: 'suspicious_cautious', label: '多疑谨慎型' },
]
