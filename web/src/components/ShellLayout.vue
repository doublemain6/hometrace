<script setup>
import { computed, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ArrowUpRight, Boxes, Camera, House, LayoutGrid, LogOut, MapPin, Search } from 'lucide-vue-next'
import { request } from '../lib/api.js'
import { clearSession, session } from '../lib/session.js'

const router = useRouter()
const route = useRoute()
const sectionTitle = computed(() => route.path.startsWith('/moves') ? '搬家核验' : route.path.startsWith('/registration') ? '拍照登记' : ({'/spaces':'空间管理','/map':'家具地图','/search':'智能找物','/ai-usage':'AI 用量'}[route.path] || '物品清单'))
const busy = ref(false)
const error = ref('')
async function logout() {
  busy.value = true
  error.value = ''
  try { await request('/auth/logout', { method: 'POST' }); clearSession(); await router.replace('/login') }
  catch (e) { error.value = e.message }
  finally { busy.value = false }
}
</script>

<template>
  <div class="app-shell">
    <aside class="sidebar">
      <RouterLink class="brand" to="/items"><span class="brand-mark"><House :size="24" /></span><span>寻家 <small>HomeTrace</small></span></RouterLink>
      <div class="household-card"><span class="household-symbol"><House :size="20" /></span><div><small>当前家庭</small><strong>{{ session.user?.household_name }}</strong></div><span class="tiny-dot"></span></div>
      <p class="nav-caption">我的家庭档案</p>
      <nav class="main-nav" aria-label="主导航"><RouterLink to="/items"><Boxes :size="20" />物品清单<ArrowUpRight class="nav-arrow" :size="16" /></RouterLink><RouterLink to="/search"><Search :size="20" />智能找物<ArrowUpRight class="nav-arrow" :size="16" /></RouterLink><RouterLink to="/spaces"><LayoutGrid :size="20" />空间管理<ArrowUpRight class="nav-arrow" :size="16" /></RouterLink><RouterLink to="/map"><MapPin :size="20" />家具地图<ArrowUpRight class="nav-arrow" :size="16" /></RouterLink><RouterLink to="/moves"><Boxes :size="20" />搬家核验<ArrowUpRight class="nav-arrow" :size="16" /></RouterLink><RouterLink to="/registration" :class="{ 'router-link-active': $route.path.startsWith('/registration') }"><Camera :size="20" />拍照登记<ArrowUpRight class="nav-arrow" :size="16" /></RouterLink></nav>
      <div class="sidebar-note"><MapPin :size="24" /><p>每一次放好，<br />都是下一次找到。</p><span>从小小的收纳开始</span></div>
      <div class="sidebar-account"><span class="member-avatar">{{ session.user?.display_name?.slice(0, 1)?.toUpperCase() }}</span><div><strong>{{ session.user?.display_name }}</strong><small>{{ session.user?.is_owner ? '家庭创建者' : '家庭成员' }}</small></div><button class="icon-button" :disabled="busy" aria-label="退出登录" @click="logout"><LogOut :size="18" /></button></div>
      <p v-if="error" role="alert" class="error-message">{{ error }}</p>
    </aside>
    <div class="app-body"><header class="topbar"><span>家庭档案 <span class="breadcrumb-slash">/</span> {{ sectionTitle }}</span><span class="topbar-note"><span class="tiny-dot"></span>用心记录，轻松找到</span></header><main class="workspace"><RouterView /></main><footer class="workspace-footer">HomeTrace 寻家<span>让每件物品，有迹可循。</span></footer></div>
  </div>
</template>
