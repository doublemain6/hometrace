<script setup>
import { ref } from 'vue'
import { onShow } from '@dcloudio/uni-app'
import { clearSession, confirmAction, go, home, initialize, notify, request, session, setEndpoint } from '../../lib/client.js'
const endpoint = ref(''), busy = ref(false)
function login() { uni.reLaunch({ url: '/pages/auth/index' }) }
onShow(() => { initialize(); endpoint.value = session.endpoint })
async function save() {
  if (busy.value) return
  try {
    if (session.token && endpoint.value.trim().replace(/\/+$/, '') !== session.endpoint && !await confirmAction('切换服务器会退出当前账号。是否继续？')) return
    setEndpoint(endpoint.value)
    uni.showToast({ title: '连接地址已保存', icon: 'success' })
    uni.reLaunch({ url: session.token ? '/pages/items/index' : '/pages/auth/index' })
  } catch (e) { notify(e) }
}
async function logout() {
  if (busy.value || !await confirmAction('退出后将清空本次登录状态，是否继续？')) return
  busy.value = true
  try { await request('/auth/logout', { method: 'POST' }) } catch { /* 本机仍需退出。 */ }
  finally { clearSession(); busy.value = false; uni.reLaunch({ url: '/pages/auth/index' }) }
}
</script>
<template>
  <view class="page">
    <text class="eyebrow">CONNECTION / 连接</text><text class="page-title">连接你的家</text>
    <view class="card">
      <text class="section-title">后端服务器</text>
      <view class="field"><text class="field-label">API 地址</text><input v-model="endpoint" placeholder="https://你的域名/api/v1" maxlength="300" /></view>
      <text class="muted small">真机填写电脑的局域网 IP，手机和电脑需连接同一 Wi-Fi。手机上的 127.0.0.1 指手机自己。</text>
      <view class="notice small">本地例：http://192.168.1.8:8002/api/v1。Android 官方模拟器访问电脑可用 http://10.0.2.2:8002/api/v1。电脑后端须监听局域网；正式服务使用 HTTPS。</view>
      <button class="primary" :disabled="busy" @click="save">保存连接</button>
    </view>
    <view class="card"><text class="section-title">当前账号</text>
      <text class="subtitle">{{ session.user ? session.user.display_name + ' · ' + session.user.household_name : '尚未登录' }}</text>
      <text class="muted small">本版不持久保存密码或登录令牌。服务器地址会保留，重新启动应用后需要登录。</text>
      <button v-if="session.token" class="secondary" @click="go('/pages/ai-usage/index')">查看 AI 用量与费用</button>
      <button v-if="session.token" class="danger" :disabled="busy" :loading="busy" @click="logout">退出登录</button>
      <button v-else class="secondary" @click="login">去登录</button>
    </view>
    <button v-if="session.token" class="text-button centered" @click="home">返回物品</button>
  </view>
</template>
