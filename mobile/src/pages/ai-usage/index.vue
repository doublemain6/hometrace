<script setup>
import { ref } from 'vue'
import { onShow } from '@dcloudio/uni-app'
import PageHead from '../../components/PageHead.vue'
import { notify, request, requireSession } from '../../lib/client.js'
const usage = ref(null), caps = ref({}), error = ref('')
onShow(() => { if (requireSession()) load() })
async function load() {
  error.value = ''
  try { const [a,b] = await Promise.all([request('/ai-usage'), request('/ai-capabilities')]); usage.value = a; caps.value = b }
  catch (e) { error.value = e.message; notify(e) }
}
</script>
<template><view class="page"><PageHead title="每一次调用，都有记录" subtitle="本地检索与云端服务分别记录，费用以模型供应商账单为准。" />
  <view v-if="error" class="notice">{{ error }}<button class="text-button" @click="load">重试</button></view>
  <view v-if="usage" class="card"><text class="section-title">当前家庭</text><view class="moving-summary"><text>{{ usage.total_calls }} 条调用记录</text><text>{{ usage.total_tokens }} Token</text><text>估算 ¥{{ usage.total_cost.toFixed(4) }}</text><text>{{ usage.unpriced_calls }} 次费用不完整</text></view><text v-if="!usage.cost_is_complete" class="notice">有调用未能准确计价，显示的金额不是完整账单，也不代表其余调用免费。</text><text class="muted small">{{ caps.billing_note }}</text><text class="muted small block">共享后端每日云调用上限：{{ caps.daily_cloud_call_limit }} 次。本地检索没有 API 调用费。</text></view>
  <view v-for="row in usage?.by_model || []" :key="row.model" class="card"><text class="item-name">{{ row.model }}</text><text class="muted small block">{{ row.calls }} 次 · {{ row.tokens }} Token · 估算 ¥{{ row.cost.toFixed(4) }}</text></view>
</view></template>
