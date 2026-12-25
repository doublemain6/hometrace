import { reactive } from 'vue'
import { normalizeEndpoint, privateMedia, uuid } from './policies.js'

let defaultEndpoint = import.meta.env?.VITE_APP_API_BASE_URL || ''
// #ifdef H5
defaultEndpoint = '/api/v1'
// #endif

export const session = reactive({ endpoint: defaultEndpoint, token: '', user: null, expiresAt: 0, epoch: 0 })
let initialized = false
const media = new Map()
const receipts = new Map()

export function initialize() {
  if (initialized) return
  initialized = true
  uni.setLocale?.('zh-Hans')
  const stored = uni.getStorageSync('hometrace:server')
  if (stored) {
    try { session.endpoint = normalizeEndpoint(stored) } catch { uni.removeStorageSync('hometrace:server') }
  }
}

export function clearSession() {
  session.epoch++
  session.token = ''
  session.user = null
  session.expiresAt = 0
  media.clear()
  receipts.clear()
}

export function setEndpoint(value) {
  const endpoint = normalizeEndpoint(value, defaultEndpoint === '/api/v1')
  if (endpoint !== session.endpoint) clearSession()
  session.endpoint = endpoint
  if (endpoint === '/api/v1') uni.removeStorageSync('hometrace:server')
  else uni.setStorageSync('hometrace:server', endpoint)
}

export function setSession(data) {
  clearSession()
  session.token = data.access_token
  session.user = data.user
  session.expiresAt = Date.now() + data.expires_in * 1000
}

let redirecting = false
export function requireSession() {
  initialize()
  if (session.token && session.expiresAt > Date.now()) return true
  if (session.token) clearSession()
  if (!redirecting) {
    redirecting = true
    uni.reLaunch({ url: '/pages/auth/index', complete: () => { redirecting = false } })
  }
  return false
}

export function keyFor(operation, payload) {
  const key = operation + ':' + JSON.stringify(payload)
  if (!receipts.has(key)) receipts.set(key, uuid())
  return receipts.get(key)
}

export class ApiError extends Error {
  constructor(message, status = 0) { super(message); this.status = status }
}

function guard(epoch) {
  if (session.epoch !== epoch) throw new ApiError('账号或服务器已切换，请重新打开页面', -1)
}

function responseError(status, data, token, path) {
  if (status === 401 && token === session.token && token && !path.startsWith('/auth/')) {
    clearSession()
    requireSession()
  }
  return new ApiError(data?.error?.message || (status === 401 ? '登录已过期，请重新登录' : '请求失败，请稍后重试'), status)
}

export async function request(path, { method = 'GET', body, publicRequest = false } = {}) {
  if (!session.endpoint) throw new ApiError('请先在连接设置中填写后端服务器地址')
  if (!publicRequest && !requireSession()) throw new ApiError('请先登录', 401)
  const epoch = session.epoch, token = publicRequest ? '' : session.token, endpoint = session.endpoint
  const response = await new Promise((resolve, reject) => uni.request({
    url: endpoint + path, method, data: body, timeout: 60000,
    header: { 'Content-Type': 'application/json', ...(token ? { Authorization: 'Bearer ' + token } : {}) },
    success: resolve, fail: () => reject(new ApiError('无法连接服务，请检查服务器地址、网络和后端状态')),
  }))
  guard(epoch)
  if (response.statusCode < 200 || response.statusCode >= 300) throw responseError(response.statusCode, response.data, token, path)
  return response.data
}

export async function uploadPhoto(filePath) {
  if (!requireSession()) throw new ApiError('请先登录', 401)
  const epoch = session.epoch, token = session.token
  const response = await new Promise((resolve, reject) => uni.uploadFile({
    url: session.endpoint + '/photos', filePath, name: 'file', timeout: 60000,
    header: { Authorization: 'Bearer ' + token },
    success: resolve, fail: () => reject(new ApiError('照片上传失败，请检查网络后重试')),
  }))
  guard(epoch)
  let data
  try { data = typeof response.data === 'string' ? JSON.parse(response.data) : response.data } catch { throw new ApiError('上传响应格式不正确') }
  if (response.statusCode < 200 || response.statusCode >= 300) throw responseError(response.statusCode, data, token, '/photos')
  return data
}

export async function mediaPath(src) {
  if (!src) return ''
  if (!privateMedia(src)) return /^https:\/\//i.test(src) ? src : ''
  if (!requireSession()) throw new ApiError('请先登录', 401)
  const epoch = session.epoch, token = session.token
  const key = epoch + ':' + src
  if (media.has(key)) return media.get(key)
  const result = await new Promise((resolve, reject) => uni.downloadFile({
    url: session.endpoint + src.slice('/api/v1'.length), timeout: 60000,
    header: { Authorization: 'Bearer ' + token },
    success: resolve, fail: () => reject(new ApiError('图片加载失败')),
  }))
  guard(epoch)
  if (result.statusCode !== 200) throw responseError(result.statusCode, null, token, '/photos/content')
  media.set(key, result.tempFilePath)
  return result.tempFilePath
}

export const go = url => uni.navigateTo({ url })
export const home = () => uni.reLaunch({ url: '/pages/items/index' })
export function notify(error) { if (error.status !== -1) uni.showToast({ title: error.message || String(error), icon: 'none', duration: 3000 }) }
export async function confirmAction(content) {
  const result = await new Promise(resolve => uni.showModal({ title: '请确认', content, success: resolve, fail: () => resolve({ confirm: false }) }))
  return result.confirm
}
export function query(values) {
  return Object.entries(values).filter(([, v]) => v !== '' && v !== null && v !== undefined)
    .map(([key, value]) => encodeURIComponent(key) + '=' + encodeURIComponent(value)).join('&')
}
