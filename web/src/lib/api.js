import { clearSession, session } from './session.js'

const BASE = import.meta.env.VITE_API_BASE_URL || '/api/v1'

export class ApiError extends Error {
  constructor(message, status, details = {}) {
    super(message)
    this.status = status
    this.details = details
  }
}

export async function request(path, { method = 'GET', body, responseType = 'json' } = {}) {
  const controller = new AbortController()
  const timeout = setTimeout(() => controller.abort(), 60000)
  const multipart = body instanceof FormData
  const sentToken = session.token
  try {
    const response = await fetch(BASE + path, {
      method,
      headers: { ...(body && !multipart ? { 'Content-Type': 'application/json' } : {}),
        ...(sentToken ? { Authorization: `Bearer ${sentToken}` } : {}) },
      body: multipart ? body : body ? JSON.stringify(body) : undefined,
      signal: controller.signal,
    })
    if (response.ok && responseType === 'blob') return await response.blob()
    const data = response.status === 204 ? null : await response.json().catch(() => null)
    if (!response.ok) {
      if (response.status === 401 && session.token === sentToken && !['/auth/login', '/auth/register'].includes(path)) {
        clearSession()
        window.dispatchEvent(new Event('hometrace:unauthorized'))
      }
      throw new ApiError(data?.error?.message || '请求失败，请稍后重试', response.status, data?.error?.details)
    }
    return data
  } catch (error) {
    if (error instanceof ApiError) throw error
    throw new ApiError(error.name === 'AbortError' ? '请求超时，请重试' : '暂时无法连接服务，请检查后端是否启动', 0)
  } finally {
    clearTimeout(timeout)
  }
}

export function privateMedia(src) {
  return /^\/api\/v1\/(photos|photo-crops)\/[0-9a-f-]+\/content$/i.test(src || '')
}

export async function imageBlob(src) {
  if (!privateMedia(src)) throw new ApiError('图片地址无效', 400)
  return request(src.slice('/api/v1'.length), { responseType: 'blob' })
}

export function queryString(values) {
  const params = new URLSearchParams()
  Object.entries(values).forEach(([key, value]) => {
    if (value !== '' && value !== null && value !== undefined) params.set(key, value)
  })
  return params.toString()
}

export function flattenSpaces(nodes) {
  return nodes.flatMap(node => [node, ...flattenSpaces(node.children || [])])
}

export function formatTime(value) {
  return value ? new Intl.DateTimeFormat('zh-CN', { dateStyle: 'medium', timeStyle: 'short' }).format(new Date(value)) : '尚无记录'
}

export const spaceLabels = { home: '住宅', room: '房间', furniture: '家具', container: '收纳箱', drawer: '抽屉', shelf: '隔层' }
export const colors = [
  { value: 'red', label: '红色', hex: '#d87870' }, { value: 'blue', label: '蓝色', hex: '#7d9fbf' },
  { value: 'green', label: '绿色', hex: '#7d9d79' }, { value: 'yellow', label: '黄色', hex: '#d8b861' },
  { value: 'white', label: '白色', hex: '#f3f1e9' }, { value: 'black', label: '黑色', hex: '#424a47' },
  { value: 'grey', label: '灰色', hex: '#a5aaa7' }, { value: 'pink', label: '粉色', hex: '#dfadb9' },
]
