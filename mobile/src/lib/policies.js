export function normalizeEndpoint(value, allowRelative = false) {
  const text = String(value || '').trim().replace(/\/+$/, '')
  if (allowRelative && text === '/api/v1') return text
  const match = text.match(/^(https?):\/\/(\[[a-f\d:]+\]|[a-z\d.-]+)(:\d{1,5})?(\/[^?#\s]*)?$/i)
  if (!match) throw new Error('请填写完整服务器地址，例如 https://example.com/api/v1')
  const host = match[2].toLowerCase()
  const local = /^(localhost|127\.\d+\.\d+\.\d+|10\.\d+\.\d+\.\d+|192\.168\.\d+\.\d+|172\.(1[6-9]|2\d|3[01])\.\d+\.\d+|\[::1\])$/.test(host)
  if (match[1].toLowerCase() === 'http' && !local) throw new Error('公网服务器请使用 HTTPS；HTTP 仅用于本机和局域网调试')
  if (match[3] && (Number(match[3].slice(1)) < 1 || Number(match[3].slice(1)) > 65535)) throw new Error('服务器端口不正确')
  if (match[4] && match[4] !== '/api/v1') throw new Error('地址路径应为 /api/v1，或只填写服务器域名和端口')
  return text.endsWith('/api/v1') ? text : text + '/api/v1'
}

export function privateMedia(src) {
  return /^\/api\/v1\/(photos|photo-crops)\/[0-9a-f-]+\/content$/i.test(src || '')
}

export function uuid() {
  if (globalThis.crypto?.randomUUID) return globalThis.crypto.randomUUID()
  // 非安全凭据，仅作幂等请求标识；认证令牌由服务端签发。
  return 'xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx'.replace(/[xy]/g, c => {
    const n = Math.floor(Math.random() * 16)
    return (c === 'x' ? n : (n & 3) | 8).toString(16)
  })
}

export function validateBox(values) {
  const bbox = values.map(v => Number(v) / 100)
  if (values.some(v => String(v).trim() === '') || bbox.length !== 4 || bbox.some(v => !Number.isFinite(v) || v < 0 || v > 1)
      || bbox[0] >= bbox[2] || bbox[1] >= bbox[3]) throw new Error('范围需在 0～100%，且左小于右、上小于下')
  return bbox
}

export function itemPayload(form) {
  const name = form.name.trim()
  if (!name) throw new Error('请填写物品名称')
  const quantity = Number(form.quantity)
  if (!Number.isSafeInteger(quantity) || quantity < 1 || quantity > 2147483647) throw new Error('数量须为 1～2147483647 的整数')
  const split = value => [...new Set(value.split(/[,，、]/).map(v => v.trim()).filter(Boolean))]
  return { name, category: form.category.trim() || null, colors: [...form.colors], shape: form.shape.trim() || null,
    tags: split(form.tags), description: form.description.trim() || null, quantity,
    unit: form.unit.trim() || '个', current_space_id: form.current_space_id || null }
}

export const flattenSpaces = nodes => nodes.flatMap(node => [node, ...flattenSpaces(node.children || [])])
export const spaceLabels = { home: '住宅', room: '房间', furniture: '家具', container: '收纳箱', drawer: '抽屉', shelf: '隔层' }
export const colors = [
  ['red', '红色', '#cb7c74'], ['blue', '蓝色', '#7a9dbb'], ['green', '绿色', '#819f7c'], ['yellow', '黄色', '#d5b65f'],
  ['white', '白色', '#efeee6'], ['black', '黑色', '#434b46'], ['grey', '灰色', '#9ca49d'], ['pink', '粉色', '#d5a2b0'],
]
export const formFrom = (item = {}) => ({ name: item.name || '', category: item.category || '', colors: [...(item.colors || [])],
  shape: item.shape || '', tags: (item.tags || []).join('，'), description: item.description || '', quantity: String(item.quantity || 1),
  unit: item.unit || '个', current_space_id: item.current_space_id || '' })
export const formatTime = value => value ? new Date(value).toLocaleString('zh-CN', { hour12: false }) : '尚无记录'
