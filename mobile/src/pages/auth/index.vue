<script setup>
import { ref } from 'vue'
import { onShow } from '@dcloudio/uni-app'
import { go, home, initialize, notify, request, session, setSession } from '../../lib/client.js'
const register = ref(false), username = ref(''), password = ref(''), household = ref('我的家'), busy = ref(false)
onShow(() => { initialize(); if (session.token && session.expiresAt > Date.now()) home() })
async function submit() {
  if (busy.value) return
  if (!/^[a-zA-Z0-9][a-zA-Z0-9_.-]{2,31}$/.test(username.value.trim())) return notify(new Error('用户名须为 3～32 位字母、数字、点、下划线或短横线'))
  if (password.value.length < 8 || password.value.length > 128) return notify(new Error('密码长度须为 8～128 位'))
  busy.value = true
  try {
    const body = { username: username.value.trim(), password: password.value }
    if (register.value) body.household_name = household.value.trim() || '我的家'
    const data = await request('/auth/' + (register.value ? 'register' : 'login'), { method: 'POST', body, publicRequest: true })
    password.value = ''; setSession(data); home()
  } catch (e) { notify(e) } finally { busy.value = false }
}
</script>
<template>
  <view class="page auth-page">
    <view class="brand-mark">⌂</view><text class="eyebrow">HOMETRACE / 寻家</text>
    <text class="hero-title">让每件物品，<br />都有归处。</text><text class="muted subtitle">记录放在哪里，下次轻松找到。</text>
    <view class="card">
      <text class="section-title">{{ register ? '建立你的家庭档案' : '欢迎回家' }}</text>
      <view class="field"><text class="field-label">用户名</text><input v-model="username" placeholder="3～32 位字母或数字等" maxlength="32" /></view>
      <view class="field"><text class="field-label">密码</text><input v-model="password" password placeholder="至少 8 位密码" maxlength="128" @confirm="submit" /></view>
      <view v-if="register" class="field"><text class="field-label">家庭名称</text><input v-model="household" placeholder="我的家" maxlength="100" /></view>
      <button class="primary" :loading="busy" :disabled="busy || !session.endpoint" @click="submit">{{ register ? '注册并开始收纳' : '登录' }}</button>
      <button class="text-button centered" :disabled="busy" @click="register = !register">{{ register ? '已有账号，去登录' : '没有账号？创建家庭' }}</button>
    </view>
    <view v-if="!session.endpoint" class="notice">首次使用请先填写后端服务器地址。</view>
    <button class="secondary" @click="go('/pages/settings/index')">连接设置</button>
    <text class="muted small centered">与 Web 共用账号和数据。本版关闭应用后需重新登录。</text>
  </view>
</template>
