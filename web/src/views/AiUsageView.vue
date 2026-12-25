<script setup>
import { onMounted, ref } from 'vue'
import { request } from '../lib/api.js'
const usage = ref(null), caps = ref({}), error = ref('')
async function load() { try { const [a,b] = await Promise.all([request('/ai-usage'),request('/ai-capabilities')]); usage.value=a; caps.value=b } catch(e) { error.value=e.message } }
onMounted(load)
</script>
<template><section><div class="page-heading"><div><span class="eyebrow">EVERY CALL COUNTS</span><h1>AI 用量<span class="heading-dot">.</span></h1><p>当前家庭的调用记录与估算费用。</p></div></div><p v-if="error" class="error-message" role="alert">{{ error }}<button class="text-button" @click="load">重试</button></p><template v-if="usage"><div class="workflow-card"><div class="workflow-stats"><span><strong>{{ usage.total_calls }}</strong> 条记录</span><span><strong>{{ usage.total_tokens }}</strong> Token</span><span>估算 ¥{{ usage.total_cost.toFixed(4) }}</span></div><p v-if="!usage.cost_is_complete" class="workflow-note">有 {{ usage.unpriced_calls }} 次调用无法准确计价，显示的金额不是完整账单，也不代表其余调用免费。</p><p class="map-hint">{{ caps.billing_note }}。共享后端每日云调用上限 {{ caps.daily_cloud_call_limit }} 次；本地检索不产生 API 费用。</p></div><div v-for="row in usage.by_model" :key="row.model" class="workflow-card"><h2>{{ row.model }}</h2><p class="map-hint">{{ row.calls }} 次 · {{ row.tokens }} Token · 估算 ¥{{ row.cost.toFixed(4) }}</p></div></template></section></template>
