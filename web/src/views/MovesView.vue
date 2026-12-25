<script setup>
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Camera, Check, ChevronRight, Plus } from 'lucide-vue-next'
import { flattenSpaces, request } from '../lib/api.js'
import { ancestors } from '../lib/furniture-map.js'
import { confirmation, confidenceLabels, moveStatus, verificationStatus } from '../lib/moving.js'
const route = useRoute(), router = useRouter()
const sessions = ref([]), spaces = ref([]), move = ref(null), busy = ref(false), loading = ref(false), error = ref(''), notice = ref(''), filter = ref('all')
const form = reactive({ name: '这次搬家', source: '', target: '', newHome: '新家', existing: false })
const target = ref(''), keys = new Map()
const active = computed(() => !loading.value && move.value && !['completed','cancelled'].includes(move.value.status))
const targets = computed(() => spaces.value.filter(s => !move.value?.target_space_id || ancestors(spaces.value, s.id).some(a => a.id === move.value.target_space_id)))
const entries = computed(() => (move.value?.items || []).filter(i => filter.value === 'all' || (filter.value === 'pending' ? ['unverified','suggested'].includes(i.verification_status) : i.verification_status === 'confirmed')))
const matchFor = entry => move.value?.latest_observation?.matches?.find(m => m.move_item_id === entry.move_item_id)
function keyFor(body) { const text = JSON.stringify(body); if (!keys.has(text)) keys.set(text, crypto.randomUUID()); return keys.get(text) }
onMounted(load)
watch(() => route.params.moveId, load)
async function load() {
  loading.value = true; error.value = ''
  try {
    spaces.value = flattenSpaces(await request('/spaces/tree'))
    if (route.params.moveId) {
      move.value = await request('/moves/' + route.params.moveId)
      if (!targets.value.some(s => s.id === target.value)) target.value = move.value.latest_observation?.matches?.[0]?.suggested_space_id || move.value.target_space_id || ''
    } else { move.value = null; sessions.value = await request('/moves') }
  } catch (e) { error.value = e.message } finally { loading.value = false }
}
async function create() {
  if (busy.value) return
  busy.value = true; error.value = ''
  try {
    const data = await request('/moves', { method: 'POST', body: { name: form.name, source_space_id: form.source || null,
      ...(form.existing ? { target_space_id: form.target } : { new_home_name: form.newHome }) } })
    await router.push('/moves/' + data.id)
  } catch (e) { error.value = e.message } finally { busy.value = false }
}
async function confirm(entry, result) {
  if (busy.value) return
  let row
  try { row = confirmation(entry, result, target.value, matchFor(entry)) } catch (e) { error.value = e.message; return }
  const message = result === 'found' ? '确认「' + entry.snapshot.name + '」共 ' + entry.current_quantity + ' ' + entry.current_unit + ' 均已找到，更新到所选新位置？照片不全时，请先实际核对数量。'
    : result === 'lost' ? '明确将「' + entry.snapshot.name + '」标记遗失？没有拍到不代表遗失。' : result === 'not_moved' ? '确认这件物品没有搬走？' : '保持待核验，稍后继续找？'
  if (!window.confirm(message)) return
  busy.value = true; error.value = ''
  try {
    const body = { confirmations: [row] }
    const data = await request('/moves/' + move.value.id + '/confirmations', { method: 'POST', body: { ...body, idempotency_key: keyFor(body) } })
    notice.value = data.conflicts.length ? '物品版本已变化，已刷新，请核对后重新确认。' : data.rejected.length ? '本条未能确认，请检查位置和照片证据后重试。' : '核验已保存'
    await load()
  } catch (e) { error.value = e.message } finally { busy.value = false }
}
async function setStatus(status) {
  if (busy.value || !window.confirm(status === 'completed' ? '完成后不能继续修改本次核验，确认结束？' : '取消任务？已确认的物品位置会保留。')) return
  busy.value = true; error.value = ''
  try { move.value = await request('/moves/' + move.value.id, { method: 'PATCH', body: { status } }) }
  catch (e) { error.value = e.message } finally { busy.value = false }
}
</script>
<template>
  <section>
    <div class="page-heading"><div><span class="eyebrow">A NEW HOME, NOTHING LEFT BEHIND</span><h1>搬家核验<span class="heading-dot">.</span></h1><p>对照旧清单，逐件确认新位置。</p></div><RouterLink v-if="move" class="button secondary" to="/moves">其他搬家任务</RouterLink></div>
    <p v-if="error" class="error-message" role="alert">{{ error }}<button class="text-button" @click="load">刷新</button></p>
    <p v-if="notice" class="success-message" role="status"><Check :size="16" />{{ notice }}</p>
    <div v-if="loading && !move" class="loading-state">正在读取搬家清单…</div>
    <template v-else-if="!route.params.moveId">
      <form class="workflow-card workflow-form" @submit.prevent="create"><h2>建立搬家清单</h2><label>搬家名称<input v-model="form.name" required maxlength="200" /></label><label>搬出位置（包括全部下级）<select v-model="form.source"><option value="">全部已登记物品</option><option v-for="space in spaces" :key="space.id" :value="space.id">{{ space.location_path }}</option></select></label>
        <label class="workflow-check"><input v-model="form.existing" type="checkbox" />新地点已经建好，直接选择</label>
        <label v-if="form.existing">搬入地点<select v-model="form.target" required><option value="">请选择新地点</option><option v-for="space in spaces" :key="space.id" :value="space.id">{{ space.location_path }}</option></select></label><label v-else>新地点名称<input v-model="form.newHome" required maxlength="200" /></label><p class="field-hint">创建时冻结旧物品清单和位置；日后新增物品不会自动加入。</p><button class="button primary" :disabled="busy"><Plus :size="16" />创建搬家清单</button>
      </form>
      <div v-if="sessions.length" class="workflow-card"><h2>搬家记录</h2><RouterLink v-for="entry in sessions" :key="entry.id" class="workflow-list-row" :to="'/moves/' + entry.id"><span><strong>{{ entry.name }}</strong><small>{{ moveStatus[entry.status] }} · 已找到 {{ entry.summary.confirmed }}/{{ entry.summary.total }} 件档案</small></span><ChevronRight :size="16" /></RouterLink></div>
    </template>
    <template v-else-if="move">
      <div class="workflow-card"><div class="section-heading"><h2>{{ move.name }}</h2><span class="pill">{{ moveStatus[move.status] }}</span></div><p class="map-hint">新地点：{{ move.target_space_path || '确认时选择' }}</p><div class="workflow-stats"><span>清单 <strong>{{ move.summary.total }}</strong></span><span>已找到 <strong>{{ move.summary.confirmed }}</strong></span><span>待核验 <strong>{{ move.summary.unverified + move.summary.suggested }}</strong></span><span>未搬 {{ move.summary.not_moved }} · 遗失 {{ move.summary.lost }}</span></div></div>
      <div v-if="active" class="workflow-card workflow-form"><h2>现在核验到哪里？</h2><label>物品的新位置 / 拍照位置<select v-model="target" :disabled="busy"><option value="">请选择新位置</option><option v-for="space in targets" :key="space.id" :value="space.id">{{ space.location_path }}</option></select></label><RouterLink v-if="target" class="button primary" :to="{ path: '/registration', query: { move_id: move.id, target_space_id: target } }"><Camera :size="16" />拍照核验这批物品</RouterLink><p class="field-hint">AI 提取或手动框选后，先比对旧清单，再逐件确认；不会重复登记。</p><RouterLink class="location-link" to="/spaces">管理新家的收纳位置<ChevronRight :size="14" /></RouterLink></div>
      <p v-if="move.latest_observation" class="workflow-note">{{ move.latest_observation.message }}<span v-for="row in move.latest_observation.unmatched_candidates" :key="row.candidate_id" class="block">未匹配照片候选：{{ row.name }}，请人工核对。</span></p>
      <div class="workflow-tabs"><button v-for="[value,label] in [['all','全部'],['pending','待核验'],['confirmed','已找到']]" :key="value" :class="['button', filter === value ? 'primary' : 'secondary']" @click="filter = value">{{ label }}</button></div>
      <article v-for="entry in entries" :key="entry.move_item_id" class="workflow-card moving-entry"><div class="section-heading"><h2>{{ entry.snapshot.name }}</h2><span class="pill">{{ verificationStatus[entry.verification_status] }}</span></div><p class="map-hint">旧位置：{{ entry.snapshot.old_space_path || '未指定' }} · {{ entry.snapshot.quantity }} {{ entry.snapshot.unit }}</p><p v-if="entry.verification_status === 'confirmed'" class="map-hint">现位置：{{ entry.current_space_path }}</p>
        <p v-if="matchFor(entry)" class="workflow-note">照片候选：{{ matchFor(entry).candidate_name }} · 匹配可信度{{ confidenceLabels[matchFor(entry).confidence] }}<span class="block">{{ matchFor(entry).reason }}</span><strong v-if="matchFor(entry).quantity_warning" class="block">{{ matchFor(entry).quantity_warning }}</strong></p>
        <div v-if="active && ['unverified','suggested'].includes(entry.verification_status)" class="workflow-actions"><button class="button primary" :disabled="busy" @click="confirm(entry,'found')">已找到，确认新位置</button><button class="text-button" :disabled="busy" @click="confirm(entry,'not_moved')">没有搬走</button><button class="text-button" :disabled="busy" @click="confirm(entry,'not_found')">暂未找到</button><button class="text-button danger-hover" :disabled="busy" @click="confirm(entry,'lost')">明确遗失</button></div>
      </article>
      <div v-if="!entries.length" class="workflow-card"><p class="map-hint">当前筛选下没有条目。</p></div>
      <div v-if="active" class="workflow-card workflow-actions"><button class="button primary" :disabled="busy || move.summary.unverified + move.summary.suggested > 0" @click="setStatus('completed')">完成本次搬家</button><button class="text-button" :disabled="busy" @click="setStatus('cancelled')">取消搬家任务</button></div>
    </template>
  </section>
</template>
