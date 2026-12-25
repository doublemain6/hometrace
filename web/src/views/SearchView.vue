<script setup>
import { onMounted, ref } from 'vue'
import { ChevronRight, Search } from 'lucide-vue-next'
import { request, queryString } from '../lib/api.js'
import { confidenceLabels } from '../lib/moving.js'
const q = ref(''), results = ref([]), total = ref(0), suggestion = ref(null), caps = ref({}), busy = ref(false), error = ref(''), searched = ref(false), mode = ref('')
let currentQuery = ''
onMounted(async () => { try { caps.value = await request('/ai-capabilities') } catch (e) { error.value = e.message } })
async function search(kind, more = false) {
  if (busy.value) return
  if (!q.value.trim()) { error.value = '请先描述要找的东西'; return }
  const submittedQuery = q.value.trim()
  more = more && currentQuery === submittedQuery && mode.value === kind
  busy.value = true; error.value = ''
  if (!more) { results.value = []; total.value = 0; suggestion.value = null; searched.value = false }
  try {
    if (kind === 'suggest') suggestion.value = await request('/location-suggestions', { method: 'POST', body: { q: submittedQuery } })
    else {
      const offset = more ? results.value.length : 0
      const data = kind === 'name' ? await request('/items?' + queryString({ q: submittedQuery, limit: 20, offset }))
        : await request('/search', { method: 'POST', body: { q: submittedQuery, limit: 20, offset } })
      results.value = more ? [...results.value, ...data.results] : data.results; total.value = data.total
    }
    mode.value = kind; currentQuery = submittedQuery; searched.value = true
  } catch (e) { error.value = e.message } finally { busy.value = false }
}
async function feedback(result) {
  busy.value = true
  try { await request('/location-suggestions/' + suggestion.value.suggestion_id + '/feedback', { method: 'PATCH', body: { result } }) }
  catch (e) { error.value = e.message } finally { busy.value = false }
}
</script>
<template><section><div class="page-heading"><div><span class="eyebrow">A SMALL CLUE IS ENOUGH</span><h1>智能找物<span class="heading-dot">.</span></h1><p>记不清名字时，试试描述颜色、形状和用途。</p></div><RouterLink class="button secondary" to="/ai-usage">AI 用量</RouterLink></div>
  <p v-if="error" class="error-message" role="alert">{{ error }}</p>
  <form class="workflow-card workflow-form" @submit.prevent="search('smart')"><label>想找什么？<textarea v-model="q" maxlength="1000" placeholder="例如：那个红色圆圆的、喝水用的东西"></textarea></label><div class="workflow-actions"><button class="button primary" :disabled="busy || !caps.semantic_available"><Search :size="16" />智能查询</button><button class="button secondary" type="button" :disabled="busy" @click="search('name')">按名称查找</button><button class="button secondary" type="button" :disabled="busy || !caps.semantic_available" @click="search('suggest')">没登记过？猜可能位置</button></div><p class="field-hint">{{ caps.semantic_available ? (caps.text_available ? '本地语义检索 + 云端描述解析；云端调用可能产生费用。' : '本地语义检索可用；云端文字和识图暂未配置。') : '本地语义模型尚未准备好，可先按名称查找。' }}</p></form>
  <div v-if="suggestion" class="workflow-card"><h2>可能在哪里？</h2><p class="workflow-note">这是推测，不代表已登记事实。可信度和相似度分数不是经过校准的概率。</p><p v-if="suggestion.insufficient_evidence" class="map-hint">现有记录不足，暂时无法给出可靠位置。</p><article v-for="entry in suggestion.candidates" :key="entry.space_id" class="suggestion-entry"><div class="section-heading"><h3>{{ entry.location_path }}</h3><span class="pill">可信度{{ confidenceLabels[entry.confidence] }}</span></div><p v-for="reason in entry.reasons" :key="reason" class="map-hint">{{ reason }}</p><RouterLink class="location-link" :to="{path:'/map',query:{focus_space_id:entry.space_id}}">去地图看看<ChevronRight :size="14" /></RouterLink></article><div class="workflow-actions"><button class="button secondary" :disabled="busy" @click="feedback('found')">找到了</button><button class="text-button" :disabled="busy" @click="feedback('not_found')">还没找到</button><button class="text-button" :disabled="busy" @click="feedback('dismissed')">暂不采纳</button></div></div>
  <template v-else-if="searched"><div class="section-heading"><h2>找到 {{ total }} 件档案</h2></div><div v-if="!results.length" class="workflow-card"><p class="map-hint">没有匹配的已登记物品，可以调整描述或尝试猜测位置。</p></div><article v-for="item in results" :key="item.id || item.item_id" class="workflow-card"><h2>{{ item.name }}</h2><p class="map-hint">{{ item.location_path || '尚未指定位置' }}</p><p v-for="reason in item.match_reasons" :key="reason" class="map-hint">{{ reason }}</p><div class="workflow-actions"><RouterLink class="button secondary" :to="{path:'/items',query:{edit:item.id||item.item_id}}">打开物品档案</RouterLink><RouterLink v-if="item.space_id || item.current_space_id" class="location-link" :to="{path:'/map',query:{focus_space_id:item.space_id||item.current_space_id}}">在地图中定位<ChevronRight :size="14" /></RouterLink></div></article><button v-if="results.length < total" class="button secondary" :disabled="busy" @click="search(mode,true)">加载更多结果</button></template>
</section></template>
