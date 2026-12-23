import { reactive } from 'vue'

const STORAGE_KEY = 'hometrace.access-token'
export const session = reactive({ token: sessionStorage.getItem(STORAGE_KEY) || '', user: null })

export function setSession(data) {
  session.token = data.access_token
  session.user = data.user
  sessionStorage.setItem(STORAGE_KEY, data.access_token)
}

export function clearSession() {
  session.token = ''
  session.user = null
  sessionStorage.removeItem(STORAGE_KEY)
}
