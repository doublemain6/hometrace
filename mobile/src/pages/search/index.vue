<script setup>
import { ref } from 'vue'
import { onShow } from '@dcloudio/uni-app'
import PageHead from '../../components/PageHead.vue'
import PhotoImage from '../../components/PhotoImage.vue'
import MobileNav from '../../components/MobileNav.vue'
import { go, notify, query, request, requireSession } from '../../lib/client.js'
import { confidenceLabels } from '../../lib/moving.js'
const q = ref(''), results = ref([]), suggestion = ref(null), caps = ref({}), busy = ref(false), searched = ref(false), mode = ref(''), total = ref(0)
let currentQuery = '', sequence = 0
onShow(() => { if (requireSession()) request('/ai-capabilities').then(data => { caps.value = data }).catch(notify) })
async function search(kind, more = false) {
  if (busy.value) return
  if (!q.value.trim()) return notify(new Error('请先描述要找的东西'))
  const current = ++sequence
  mode.value = kind
  busy.value = true
  if (!more) { results.value = []; suggestion.value = null; total.value = 0; searched.value = false }
  try {
    if (kind === 'suggest') {
      suggestion.value = await request('/location-suggestions', { method: 'POST', body: { q: q.value.trim() } })
    } else {
      more = more && currentQuery === q.value.trim() && mode.value === kind
      const offset = more ? results.value.length : 0
      const data = kind === 'name'
        ? await request('/items?' + query({ q: q.value.trim(), limit: 20, offset }))
        : await request('/search', { method: 'POST', body: { q: q.value.trim(), limit: 20, offset } })
      if (current !== sequence) return
      results.value = more ? [...results.value, ...data.results] : data.results
      total.value = data.total
    }
    currentQuery = q.value.trim(); mode.value = kind; searched.value = true
  } catch (e) { notify(e) } finally { if (current === sequence) busy.value = false }
}
async function feedback(result) {
  if (busy.value) return
  busy.value = true
  try { await request('/location-suggestions/' + suggestion.value.suggestion_id + '/feedback', { method: 'PATCH', body: { result } }); uni.showToast({ title: '反馈已记录', icon: 'success' }) }
  catch (e) { notify(e) } finally { busy.value = false }
}
</script>
<template>
  <view class="page with-nav search-page">
    <PageHead title="记不清，也能找一找" subtitle="试试描述颜色、形状、用途，或猜猜还没登记的物品可能在哪。" />
    <view class="card"><view class="field"><text class="field-label">想找什么？</text><textarea v-model="q" class="search-description" :disabled="busy" placeholder="例如：那个红色圆圆的、喝水用的东西" maxlength="1000" /></view>
      <view class="action-grid"><button class="primary" :disabled="busy || !caps.semantic_available" :loading="busy && mode === 'smart'" @click="search('smart')">智能查询</button><button class="secondary" :disabled="busy" @click="search('name')">按名称查找</button></view>
      <button class="secondary" :disabled="busy || !caps.semantic_available" @click="search('suggest')">没登记过？猜可能位置</button>
      <text class="muted small block">{{ caps.semantic_available ? (caps.text_available ? '本地语义检索 + 云端描述解析；云端调用可能产生费用。' : '本地语义检索可用；云端文字与识图尚未配置。') : '本地语义模型尚未准备好，可先按名称查找。' }}</text>
    </view>
    <view v-if="busy && !results.length && !suggestion" class="empty">正在查找，请稍候…</view>
    <view v-if="suggestion" class="card"><text class="section-title">可能在哪里？</text><text class="notice small">以下是推测，不代表已登记事实。可信度和排序分数都不是经过校准的概率。</text>
      <text v-if="suggestion.insufficient_evidence" class="muted">现有记录不足，暂时无法给出可靠位置。可以补充同类物品或常用收纳位置。</text>
      <view v-for="entry in suggestion.candidates" :key="entry.space_id" class="suggestion-entry"><view class="head-row"><text class="item-name">{{ entry.location_path }}</text><text class="badge">可信度{{ confidenceLabels[entry.confidence] }}</text></view><text v-for="reason in entry.reasons" :key="reason" class="muted small block">{{ reason }}</text><button class="text-button" @click="go('/pages/map/index?focusSpaceId=' + entry.space_id)">去地图看看 ›</button></view>
      <view class="moving-row-actions"><button class="text-button" :disabled="busy" @click="feedback('found')">找到了</button><button class="text-button" :disabled="busy" @click="feedback('not_found')">还没找到</button><button class="text-button" :disabled="busy" @click="feedback('dismissed')">暂不采纳</button></view>
    </view>
    <template v-else-if="searched"><view class="head-row section-head"><text class="section-title">找到 {{ total }} 件档案</text></view>
      <view v-if="!results.length" class="empty card">没有匹配的已登记物品。可以调整描述，或尝试猜测位置。</view>
      <view v-for="item in results" :key="item.id || item.item_id" class="card"><view class="item-card search-result" @click="go('/pages/item-edit/index?id=' + (item.id || item.item_id))"><view class="avatar"><PhotoImage :src="item.avatar_url" /></view><view class="item-copy"><text class="item-name">{{ item.name }}</text><text class="muted small">{{ item.location_path || '未指定位置' }}</text></view><text>›</text></view>
        <text v-for="reason in item.match_reasons" :key="reason" class="muted small block">{{ reason }}</text><text v-if="item.space_id || item.current_space_id" class="map-location-action block" @click="go('/pages/map/index?focusSpaceId=' + (item.space_id || item.current_space_id))">在地图中定位 ›</text></view>
      <button v-if="results.length < total" class="secondary" :disabled="busy" @click="search(mode, true)">加载更多结果</button>
    </template>
    <MobileNav active="search" />
  </view>
</template>
