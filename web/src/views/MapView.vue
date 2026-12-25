<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { ArrowDown, ArrowLeft, ArrowRight, ArrowUp, Check, ChevronRight, House, MapPin, Pencil, RotateCcw } from 'lucide-vue-next'
import { flattenSpaces, queryString, request } from '../lib/api.js'
import { ancestors, arrange, furnitureIcons, tileStyle } from '../lib/furniture-map.js'
import ProtectedImage from '../components/ProtectedImage.vue'

const route = useRoute()
const nodes = ref([]), currentId = ref(''), selectedId = ref(''), placements = ref([]), saved = ref([]), version = ref(0)
const loading = ref(true), error = ref(''), editing = ref(false), saving = ref(false), notice = ref('')
const items = ref([]), total = ref(0), itemLoading = ref(false), itemError = ref('')
const spaces = computed(() => flattenSpaces(nodes.value))
const current = computed(() => spaces.value.find(s => s.id === currentId.value))
const children = computed(() => current.value?.children || [])
const selected = computed(() => children.value.find(s => s.id === selectedId.value))
const detail = computed(() => selected.value || current.value)
const crumbs = computed(() => ancestors(spaces.value, currentId.value))
const selectedPlacement = computed(() => placements.value.find(p => p.space_id === selectedId.value))
const boardHeight = computed(() => Math.max(390, Math.ceil(children.value.length / 3) * 145))
let mapSequence = 0, itemSequence = 0
watch(() => detail.value?.id, () => loadItems())
onMounted(load)
watch(() => [route.query.space_id, route.query.focus_space_id], load)

async function load() {
  loading.value = true; error.value = ''
  try {
    nodes.value = await request('/spaces/tree')
    const focus = spaces.value.find(s => s.id === route.query.focus_space_id)
    const id = focus ? focus.parent_id || focus.id : route.query.space_id || currentId.value || nodes.value[0]?.id || ''
    await open(spaces.value.some(s => s.id === id) ? id : nodes.value[0]?.id || '', focus?.parent_id ? focus.id : '')
  } catch (e) { error.value = e.message; loading.value = false }
}
async function open(id, focus = '') {
  if (saving.value || (editing.value && !window.confirm('放弃未保存的地图布局？'))) return
  const sequence = ++mapSequence
  editing.value = false; currentId.value = id; selectedId.value = ''; placements.value = []
  error.value = ''; notice.value = ''; loading.value = true
  if (!id) { loading.value = false; return }
  try {
    const data = await request('/spaces/' + id + '/map')
    if (sequence !== mapSequence) return
    saved.value = data.placements; version.value = data.version
    placements.value = arrange(children.value, saved.value); selectedId.value = focus
  } catch (e) { if (sequence === mapSequence) error.value = e.message }
  finally { if (sequence === mapSequence) loading.value = false }
}
async function loadItems(more = false) {
  const id = detail.value?.id, sequence = ++itemSequence
  itemError.value = ''
  if (!more) { items.value = []; total.value = 0 }
  if (!id) return
  itemLoading.value = true
  try {
    const data = await request('/items?' + queryString({ space_id: id, limit: 20, offset: more ? items.value.length : 0 }))
    if (sequence !== itemSequence) return
    items.value = more ? [...items.value, ...data.results] : data.results; total.value = data.total
  } catch (e) { if (sequence === itemSequence) itemError.value = e.message }
  finally { if (sequence === itemSequence) itemLoading.value = false }
}
function beginEdit() { editing.value = true; if (!selectedPlacement.value) selectedId.value = children.value[0]?.id || '' }
function cancelEdit() { editing.value = false; placements.value = arrange(children.value, saved.value); error.value = '' }
function move(dx, dy) {
  if (!selectedPlacement.value || saving.value) return
  selectedPlacement.value.x = Math.min(100, Math.max(0, selectedPlacement.value.x + dx))
  selectedPlacement.value.y = Math.min(100, Math.max(0, selectedPlacement.value.y + dy))
}
function placeAt(event) {
  if (!editing.value || !selectedPlacement.value || saving.value) return
  const rect = event.currentTarget.getBoundingClientRect()
  selectedPlacement.value.x = Math.min(100, Math.max(0, ((event.clientX - rect.left) / rect.width * 100 - 12.5) / .75))
  selectedPlacement.value.y = Math.min(100, Math.max(0, ((event.clientY - rect.top) / rect.height * 100 - 12.5) / .75))
}
async function save() {
  if (saving.value) return
  saving.value = true; error.value = ''
  try {
    const data = await request('/spaces/' + currentId.value + '/map', { method: 'PUT', body: { expected_version: version.value, placements: placements.value } })
    saved.value = data.placements; version.value = data.version; editing.value = false; notice.value = '地图已保存，手机端同步可见'
  } catch (e) { error.value = e.message }
  finally { saving.value = false }
}
</script>
<template>
  <section>
    <div class="page-heading"><div><span class="eyebrow">A LITTLE MAP OF HOME</span><h1>家具地图<span class="heading-dot">.</span></h1><p>点开一件家具，看看里面藏着什么。</p></div><RouterLink class="button secondary" to="/spaces">管理位置</RouterLink></div>
    <div class="map-location-bar"><label>当前地图位置<select :value="currentId" :disabled="saving" @change="open($event.target.value)"><option value="">请选择一个位置</option><option v-for="space in spaces" :key="space.id" :value="space.id">{{ space.location_path }}</option></select></label><div class="map-breadcrumbs"><button v-for="crumb in crumbs" :key="crumb.id" class="text-button" :disabled="saving" @click="open(crumb.id)">{{ crumb.name }}<ChevronRight :size="12" /></button></div></div>
    <p v-if="notice" class="success-message" role="status"><Check :size="16" />{{ notice }}</p>
    <p v-if="error" class="error-message" role="alert">{{ error }}<button class="text-button" :disabled="saving" @click="editing = false; open(currentId)">重新加载地图</button></p>
    <div v-if="loading" class="loading-state">正在展开家具地图…</div>
    <div v-else-if="!current" class="empty-state"><House :size="40" /><h2>先给家具一个位置</h2><p>已有地点、房间和家具会自动出现在地图中。</p><RouterLink class="button primary" to="/spaces">添加收纳位置</RouterLink></div>
    <div v-else class="furniture-workspace">
      <div class="map-scene">
        <div class="section-heading"><div><h2>{{ current.name }}</h2><p class="map-hint">{{ editing ? '选中家具后，点地图空白处或用方向按钮移动' : '收纳示意图 · ' + children.length + ' 处下级位置' }}</p></div><button v-if="children.length && !editing && !error" class="text-button" @click="beginEdit"><Pencil :size="15" />调整布局</button></div>
        <div v-if="!error || editing" class="furniture-board" :style="{ height: boardHeight + 'px' }" @click="placeAt">
          <span class="map-floor-label">{{ current.name }}</span>
          <p v-if="!children.length" class="map-empty">这里还没有下级位置</p>
          <button v-for="placement in placements" :key="placement.space_id" :class="['furniture-tile', { chosen: selectedId === placement.space_id }]" :style="tileStyle(placement)" :aria-label="'查看位置 ' + children.find(s => s.id === placement.space_id)?.name" :aria-pressed="selectedId === placement.space_id" :disabled="saving" @click.stop="selectedId = placement.space_id">
            <House v-if="placement.icon === 'room'" class="furniture-room" :size="58" :stroke-width="1.1" /><img v-else :src="'/furniture/' + placement.icon + '.png'" alt="" class="furniture-sprite" />
            <strong>{{ children.find(s => s.id === placement.space_id)?.name }}</strong>
          </button>
        </div>
        <div v-if="editing" class="map-controls">
          <strong>调整：{{ selected?.name || '先选择家具' }}</strong>
          <div class="map-direction"><button class="button secondary" :disabled="saving || !selectedPlacement" @click="move(0, -10)"><ArrowUp :size="15" />上移</button><button class="button secondary" :disabled="saving || !selectedPlacement" @click="move(0, 10)"><ArrowDown :size="15" />下移</button><button class="button secondary" :disabled="saving || !selectedPlacement" @click="move(-10, 0)"><ArrowLeft :size="15" />左移</button><button class="button secondary" :disabled="saving || !selectedPlacement" @click="move(10, 0)"><ArrowRight :size="15" />右移</button></div>
          <label v-if="selectedPlacement">家具图案<select v-model="selectedPlacement.icon" :disabled="saving"><option v-for="(label, key) in furnitureIcons" :key="key" :value="key">{{ label }}</option></select></label>
          <div class="map-save-actions"><button class="button secondary" :disabled="saving" @click="cancelEdit">取消调整</button><button class="button primary" :disabled="saving" @click="save">{{ saving ? '保存中…' : '保存地图' }}</button></div>
        </div>
        <p class="map-hint">插画用于辨认位置；示意布局可自由调整。</p>
      </div>
      <aside v-if="detail" class="map-detail">
        <div class="section-heading"><h2>{{ detail.name }}</h2><button v-if="selected" class="text-button" @click="selectedId = ''">取消选中</button></div>
        <p class="item-location"><MapPin :size="14" />{{ detail.location_path }}</p>
        <button v-if="selected" class="button primary map-enter" :disabled="editing" @click="open(selected.id)">进入这个位置<ChevronRight :size="16" /></button>
        <h3>下级位置（{{ detail.children?.length || 0 }}）</h3>
        <button v-for="child in detail.children" :key="child.id" class="map-child" :disabled="editing" @click="open(detail.id, child.id)"><strong>{{ child.name }}</strong><span>{{ child.item_count }} 件档案<ChevronRight :size="14" /></span></button>
        <p v-if="!detail.children?.length" class="map-hint">没有下级位置。</p>
        <h3>直接存放的物品（{{ total }}）</h3>
        <p v-if="itemLoading && !items.length" class="map-hint">正在加载物品…</p>
        <p v-else-if="itemError" class="error-message">{{ itemError }}<button class="text-button" @click="loadItems()">重试物品列表</button></p>
        <p v-else-if="!items.length" class="map-hint">这里没有直接放置的物品，试试进入下级位置。</p>
        <RouterLink v-for="item in items" :key="item.id" class="map-item" :to="{ path: '/items', query: { space_id: detail.id, edit: item.id } }"><ProtectedImage v-if="item.avatar_url" :src="item.avatar_url" :alt="item.name" /><span v-else class="map-item-thumb" aria-label="暂无物品图片">◈</span><span><strong>{{ item.name }}</strong><small>{{ item.quantity }} {{ item.unit }}</small></span><ChevronRight :size="15" /></RouterLink>
        <button v-if="items.length < total" class="text-button" :disabled="itemLoading" @click="loadItems(true)">加载更多物品</button>
        <RouterLink class="location-link map-inventory-link" :to="{ path: '/items', query: { space_id: detail.id } }">查看这里的全部物品<ChevronRight :size="16" /></RouterLink>
      </aside>
    </div>
  </section>
</template>
