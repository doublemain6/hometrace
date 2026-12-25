<script setup>
import { computed, getCurrentInstance, nextTick, ref, watch } from 'vue'
import { onBackPress, onLoad, onShow } from '@dcloudio/uni-app'
import PageHead from '../../components/PageHead.vue'
import MobileNav from '../../components/MobileNav.vue'
import SpacePicker from '../../components/SpacePicker.vue'
import PhotoImage from '../../components/PhotoImage.vue'
import { flattenSpaces } from '../../lib/policies.js'
import { ancestors, arrange, furnitureIcons, tileStyle } from '../../lib/furniture-map.js'
import { confirmAction, go, notify, query, request, requireSession } from '../../lib/client.js'

const instance = getCurrentInstance()
const nodes = ref([]), currentId = ref(''), selectedId = ref(''), placements = ref([]), saved = ref([]), version = ref(0)
const loading = ref(true), error = ref(''), editing = ref(false), saving = ref(false), ready = ref(false)
const items = ref([]), total = ref(0), itemLoading = ref(false), itemError = ref('')
const spaces = computed(() => flattenSpaces(nodes.value))
const current = computed(() => spaces.value.find(s => s.id === currentId.value))
const children = computed(() => current.value?.children || [])
const selected = computed(() => children.value.find(s => s.id === selectedId.value))
const detail = computed(() => selected.value || current.value)
const crumbs = computed(() => ancestors(spaces.value, currentId.value))
const boardHeight = computed(() => Math.max(340, Math.ceil(children.value.length / 3) * 130))
const selectedPlacement = computed(() => placements.value.find(p => p.space_id === selectedId.value))
let initialId = '', focusId = '', mapSequence = 0, itemSequence = 0
onLoad(options => { initialId = options.spaceId || ''; focusId = options.focusSpaceId || '' })
onShow(() => { if (requireSession()) load().catch(notify) })
onBackPress(() => {
  if (saving.value) return true
  if (editing.value) { cancelEdit(); return true }
  if (selectedId.value) { selectedId.value = ''; return true }
  if (current.value?.parent_id) { open(current.value.parent_id); return true }
  return false
})
watch(() => detail.value?.id, () => loadItems())

async function load() {
  if (editing.value) return
  loading.value = true; error.value = ''
  try {
    nodes.value = await request('/spaces/tree')
    ready.value = true
    const focus = spaces.value.find(s => s.id === focusId)
    const id = focus ? (focus.parent_id || focus.id) : (currentId.value || initialId || nodes.value[0]?.id || '')
    focusId = ''
    await open(spaces.value.some(s => s.id === id) ? id : nodes.value[0]?.id || '', focus?.parent_id ? focus.id : '')
  } catch (e) { loading.value = false; error.value = e.message; notify(e) }
}
async function open(id, selected = '') {
  if (saving.value) return
  if (editing.value && !await confirmAction('放弃未保存的地图布局？')) return
  editing.value = false
  const sequence = ++mapSequence
  currentId.value = id; selectedId.value = ''; placements.value = []; error.value = ''; loading.value = true
  if (!id) { loading.value = false; return }
  try {
    const data = await request('/spaces/' + id + '/map')
    if (sequence !== mapSequence) return
    saved.value = data.placements; version.value = data.version
    placements.value = arrange(children.value, saved.value)
    selectedId.value = selected
  } catch (e) { if (sequence === mapSequence) { error.value = e.message; notify(e) } }
  finally { if (sequence === mapSequence) loading.value = false }
}
async function loadItems(more = false) {
  const id = detail.value?.id, sequence = ++itemSequence
  itemError.value = ''
  if (!more) { items.value = []; total.value = 0 }
  if (!id) return
  itemLoading.value = true
  try {
    const data = await request('/items?' + query({ space_id: id, limit: 20, offset: more ? items.value.length : 0 }))
    if (sequence !== itemSequence) return
    items.value = more ? [...items.value, ...data.results] : data.results; total.value = data.total
  } catch (e) { if (sequence === itemSequence) itemError.value = e.message }
  finally { if (sequence === itemSequence) itemLoading.value = false }
}
function beginEdit() { editing.value = true; if (!selectedPlacement.value) selectedId.value = children.value[0]?.id || '' }
function cancelEdit() { editing.value = false; placements.value = arrange(children.value, saved.value) }
function move(dx, dy) {
  if (!selectedPlacement.value || saving.value) return
  selectedPlacement.value.x = Math.min(100, Math.max(0, selectedPlacement.value.x + dx))
  selectedPlacement.value.y = Math.min(100, Math.max(0, selectedPlacement.value.y + dy))
}
async function save() {
  if (saving.value) return
  saving.value = true
  try {
    const data = await request('/spaces/' + currentId.value + '/map', { method: 'PUT', body: { expected_version: version.value, placements: placements.value } })
    version.value = data.version; saved.value = data.placements; editing.value = false
    uni.showToast({ title: '地图已保存', icon: 'success' })
  } catch (e) { notify(e) } finally { saving.value = false }
}
async function placeAt(event) {
  if (!editing.value || !selectedPlacement.value || saving.value) return
  const target = selectedPlacement.value
  await nextTick()
  uni.createSelectorQuery().in(instance.proxy).select('.furniture-board').boundingClientRect(rect => {
    const touch = event.changedTouches?.[0] || event.touches?.[0]
    const x = touch?.clientX ?? event.detail?.x, y = touch?.clientY ?? event.detail?.y
    if (!editing.value || selectedPlacement.value !== target || !rect || !Number.isFinite(x) || !Number.isFinite(y)) return
    target.x = Math.min(100, Math.max(0, ((x - rect.left) / rect.width * 100 - 12.5) / .75))
    target.y = Math.min(100, Math.max(0, ((y - rect.top) / rect.height * 100 - 12.5) / .75))
  }).exec()
}
async function pick(id) {
  if (saving.value) return
  selectedId.value = id
  if (editing.value) return
  await nextTick()
  const q = uni.createSelectorQuery().in(instance.proxy)
  q.selectViewport().scrollOffset()
  q.select('.map-detail').boundingClientRect()
  q.exec(result => {
    if (!editing.value && selectedId.value === id && result[0] && result[1]) {
      uni.pageScrollTo({ scrollTop: Math.max(0, result[0].scrollTop + result[1].top - 18), duration: 200 })
    }
  })
}
const asset = icon => '/static/furniture/' + icon + '.png'
</script>
<template>
  <view class="page with-nav furniture-page">
    <PageHead title="把家，装进地图" subtitle="点一点家具，找到里面的物品和收纳位置。" />
    <SpacePicker :model-value="currentId" :spaces="spaces" label="当前地图位置" empty-label="请选择一个位置" @update:model-value="open($event)" />
    <view class="map-crumbs"><button v-for="crumb in crumbs" :key="crumb.id" class="text-button" :disabled="saving" @click="open(crumb.id)">{{ crumb.name }} ›</button></view>
    <view v-if="!ready || loading" class="empty">正在展开家具地图…</view>
    <view v-else-if="error" class="notice">{{ error }}<button class="text-button" @click="open(currentId)">重新加载地图</button></view>
    <view v-else-if="!current" class="empty card"><text>先添加地点、房间和家具，就能在这里看到地图。</text><button class="secondary" @click="go('/pages/spaces/index')">管理收纳位置</button></view>
    <template v-else>
      <view class="head-row map-toolbar"><view class="item-copy"><text class="section-title">{{ current.name }}</text><text class="muted small">{{ editing ? '选中家具，用方向按钮或点空白处调整位置' : '收纳示意图 · ' + children.length + ' 处下级位置' }}</text></view><button v-if="!editing && children.length" class="text-button" @click="beginEdit">调整布局</button></view>
      <view class="furniture-board" :style="{ height: boardHeight + 'px' }" @click="placeAt">
        <text class="map-floor-label">{{ current.name }}</text>
        <view v-if="!children.length" class="map-empty">这里还没有下级位置</view>
        <button v-for="placement in placements" :key="placement.space_id" :class="['furniture-tile', { chosen: selectedId === placement.space_id }]" :style="tileStyle(placement)" :aria-label="'查看位置 ' + children.find(s => s.id === placement.space_id)?.name" @click.stop="pick(placement.space_id)">
          <view v-if="placement.icon === 'room'" class="map-room-symbol">⌂</view><image v-else :src="asset(placement.icon)" class="furniture-sprite" mode="aspectFit" />
          <text class="furniture-name">{{ children.find(s => s.id === placement.space_id)?.name }}</text>
        </button>
      </view>
      <view v-if="editing" class="card map-controls">
        <text class="section-title">调整：{{ selected?.name || '先选择一个家具' }}</text>
        <view class="map-direction"><button class="secondary" :disabled="saving || !selectedPlacement" @click="move(0, -10)">↑ 上移</button><button class="secondary" :disabled="saving || !selectedPlacement" @click="move(0, 10)">↓ 下移</button><button class="secondary" :disabled="saving || !selectedPlacement" @click="move(-10, 0)">← 左移</button><button class="secondary" :disabled="saving || !selectedPlacement" @click="move(10, 0)">→ 右移</button></view>
        <view class="field"><text class="field-label">家具图案</text><picker v-if="selectedPlacement" :range="Object.values(furnitureIcons)" :value="Object.keys(furnitureIcons).indexOf(selectedPlacement.icon)" :disabled="saving" @change="selectedPlacement.icon = Object.keys(furnitureIcons)[Number($event.detail.value)]"><view class="picker-value">{{ furnitureIcons[selectedPlacement.icon] }} ⌄</view></picker></view>
        <view class="action-grid"><button class="secondary" :disabled="saving" @click="cancelEdit">取消调整</button><button class="primary" :disabled="saving" :loading="saving" @click="save">保存地图</button></view>
      </view>
      <view v-if="detail" class="card map-detail">
        <view class="head-row"><text class="section-title">{{ detail.name }}</text><button v-if="selected" class="text-button" @click="selectedId = ''">取消选中</button></view>
        <text class="muted small block">{{ detail.location_path }}</text>
        <button v-if="selected" class="primary" :disabled="editing" @click="open(selected.id)">进入这个位置</button>
        <text class="field-label map-section-label">下级位置（{{ detail.children?.length || 0 }}）</text>
        <view class="map-child-list"><button v-for="child in detail.children" :key="child.id" class="map-child" :disabled="editing" @click="open(detail.id, child.id)"><text>{{ child.name }}</text><text class="muted small">{{ child.item_count }} 件档案 ›</text></button></view>
        <text v-if="!detail.children?.length" class="muted small">没有下级位置。</text>
        <view class="head-row map-section-label"><text class="field-label">直接存放的物品（{{ total }}）</text><button class="text-button" @click="go('/pages/item-edit/index?spaceId=' + detail.id)">＋ 登记物品</button></view>
        <text v-if="itemLoading && !items.length" class="muted small">正在加载物品…</text>
        <view v-else-if="itemError" class="notice">{{ itemError }}<button class="text-button" @click="loadItems()">重试物品列表</button></view>
        <text v-else-if="!items.length" class="muted small">这里没有直接放置的物品，试试进入下级位置。</text>
        <view v-for="item in items" :key="item.id" class="map-item" @click="go('/pages/item-edit/index?id=' + item.id)"><view class="avatar"><PhotoImage :src="item.avatar_url" /></view><view class="item-copy"><text class="item-name">{{ item.name }}</text><text class="muted small">{{ item.quantity }} {{ item.unit }}</text></view><text>›</text></view>
        <button v-if="items.length < total" class="text-button" :disabled="itemLoading" @click="loadItems(true)">加载更多物品</button>
      </view>
      <text class="muted small block">插画用于辨认位置；示意布局可自由调整。</text>
    </template>
    <MobileNav active="map" />
  </view>
</template>
