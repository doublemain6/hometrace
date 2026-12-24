<script setup>
import { ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ArrowRight, Boxes, Eye, EyeOff, House, MapPin, Sparkles } from 'lucide-vue-next'
import { request } from '../lib/api.js'
import { setSession } from '../lib/session.js'

const router = useRouter()
const route = useRoute()
const registering = ref(false)
const username = ref('')
const password = ref('')
const householdName = ref('我的家')
const visible = ref(false)
const busy = ref(false)
const error = ref('')

function switchMode() { registering.value = !registering.value; error.value = '' }
async function submit() {
  busy.value = true
  error.value = ''
  try {
    const data = await request(registering.value ? '/auth/register' : '/auth/login', {
      method: 'POST', body: { username: username.value, password: password.value,
        ...(registering.value ? { household_name: householdName.value } : {}) },
    })
    setSession(data)
    const next = typeof route.query.next === 'string' && /^\/(items|spaces|registration)(\/|\?|$)/.test(route.query.next) ? route.query.next : '/items'
    await router.replace(next)
  } catch (e) { error.value = e.message }
  finally { busy.value = false }
}
</script>

<template>
  <main class="auth-page">
    <section class="auth-story" aria-label="寻家介绍">
      <a class="brand" href="/login"><span class="brand-mark"><House :size="24" /></span><span>寻家 <small>HomeTrace</small></span></a>
      <div class="story-copy"><span class="eyebrow">A PLACE FOR EVERYTHING</span><h1>记得住物品，<br />也记得住生活。</h1><p>从一个抽屉开始，给家里的每件小东西<br class="desktop-only" />一个清楚、安心的归处。</p></div>
      <div class="shelf-scene" aria-hidden="true">
        <div class="scene-dot dot-one"></div><div class="scene-dot dot-two"></div>
        <div class="scene-label"><MapPin :size="15" /> 我的家 / 书房</div>
        <div class="little-house"><House :size="64" :stroke-width="1.1" /></div>
        <div class="shelf-board"><div class="books"><i></i><i></i><i></i></div><div class="storage-box"><span></span></div><div class="plant"><i></i><i></i><b></b></div></div>
        <div class="scene-caption"><Sparkles :size="16" /> 少一点翻找，多一点从容</div>
      </div>
      <p class="story-footer">家庭物品管理 · HOME, WELL REMEMBERED</p>
    </section>
    <section class="auth-form-area">
      <div class="auth-form-wrap">
        <span class="auth-kicker"><Boxes :size="18" /> 你的家庭物品档案</span>
        <h2>{{ registering ? '为家建立一个档案' : '欢迎回家' }}</h2>
        <p class="muted">{{ registering ? '注册后会创建一个属于你的独立家庭空间。' : '登录后，继续整理你的物品与收纳空间。' }}</p>
        <form @submit.prevent="submit" class="auth-form">
          <label>用户名<input v-model="username" name="username" autocomplete="username" placeholder="例如 hometrace_user" minlength="3" maxlength="32" pattern="[a-zA-Z0-9][a-zA-Z0-9_.-]{2,31}" required /></label>
          <small class="field-hint">3～32 位字母、数字、点、下划线或短横线</small>
          <label>密码<span class="password-field"><input v-model="password" name="password" :type="visible ? 'text' : 'password'" :autocomplete="registering ? 'new-password' : 'current-password'" minlength="8" maxlength="128" placeholder="至少 8 个字符" required /><button type="button" class="icon-button" :aria-label="visible ? '隐藏密码' : '显示密码'" @click="visible = !visible"><EyeOff v-if="visible" :size="18" /><Eye v-else :size="18" /></button></span></label>
          <label v-if="registering">家庭名称<input v-model="householdName" name="household_name" maxlength="100" required /></label>
          <p v-if="error" class="error-message" role="alert">{{ error }}</p>
          <button class="button primary auth-submit" :disabled="busy" type="submit">{{ busy ? '请稍候…' : registering ? '创建账号并进入' : '登录寻家' }}<ArrowRight :size="18" /></button>
        </form>
        <p class="auth-switch">{{ registering ? '已经有账号？' : '第一次来到寻家？' }}<button type="button" class="text-button" :disabled="busy" @click="switchMode">{{ registering ? '返回登录' : '创建账号' }}</button></p>
        <div class="auth-note"><span class="tiny-dot"></span>物品、空间与历史记录保存在你的家庭档案中</div>
      </div>
    </section>
  </main>
</template>
