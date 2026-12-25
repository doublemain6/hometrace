<script setup>
import { computed, ref, watch } from 'vue'
import { onBackPress, onShow } from '@dcloudio/uni-app'
import PageHead from '../../components/PageHead.vue'
import MobileNav from '../../components/MobileNav.vue'
import SpacePicker from '../../components/SpacePicker.vue'
import { flattenSpaces } from '../../lib/policies.js'
import { spaceLabels, suggestSpaceKind } from '../../lib/spaces.js'
import { confirmAction, go, notify, request, requireSession } from '../../lib/client.js'

const nodes = ref([]), currentId = ref(''), name = ref(''), parentId = ref(''), manualKind = ref(''), editingId = ref('')
const editorOpen = ref(false), advanced = ref(false), busy = ref(false), ready = ref(false)
const spaces = computed(() => flattenSpaces(nodes.value))
const current = computed(() => spaces.value.find(s => s.id === currentId.value))
const children = computed(() => current.value?.children || nodes.value)
const parent = computed(() => spaces.value.find(s => s.id === parentId.value))
const suggestedKind = computed(() => suggestSpaceKind(name.value, parent.value?.kind))
const kind = computed(() => manualKind.value || suggestedKind.value)
const kinds = computed(() => Object.keys(spaceLabels).filter(k => !parentId.value || k !== 'home'))
const labels = computed(() => kinds.value.map(k => spaceLabels[k]))
const parentOptions = computed(() => {
  const editing = spaces.value.find(s => s.id === editingId.value)
  const excluded = new Set(editing ? flattenSpaces([editing]).map(s => s.id) : [])
  return spaces.value.filter(s => !excluded.has(s.id))
})
const breadcrumbs = computed(() => {
  const result = [], visited = new Set()
  let node = current.value
  while (node && !visited.has(node.id)) {
    result.unshift(node); visited.add(node.id)
    node = spaces.value.find(s => s.id === node.parent_id)
  }
  return result
})
watch(parentId, () => { if (parentId.value && manualKind.value === 'home') manualKind.value = '' })
onShow(() => { if (requireSession()) load().catch(notify) })
onBackPress(() => {
  if (busy.value) return true
  if (editorOpen.value) { closeEditor(); return true }
  if (current.value) { enter(current.value.parent_id || ''); return true }
  return false
})
async function load() {
  nodes.value = await request('/spaces/tree')
  if (!spaces.value.some(s => s.id === currentId.value)) currentId.value = ''
  ready.value = true
}
function closeEditor() { if (!busy.value) editorOpen.value = false }
function enter(id) { if (!busy.value) { editorOpen.value = false; currentId.value = id } }
function openEditor(space = null, targetParent = '') {
  if (busy.value) return
  editingId.value = space?.id || ''; name.value = space?.name || ''
  parentId.value = space?.parent_id || targetParent || ''; manualKind.value = space?.kind || ''
  advanced.value = false; editorOpen.value = true
  uni.pageScrollTo({ scrollTop: 0, duration: 200 })
}
async function save() {
  if (busy.value) return
  if (!name.value.trim()) return notify(new Error('请填写空间名称'))
  busy.value = true
  try {
    await request('/spaces' + (editingId.value ? '/' + editingId.value : ''), { method: editingId.value ? 'PATCH' : 'POST',
      body: { name: name.value.trim(), parent_id: parentId.value || null, kind: kind.value } })
    currentId.value = parentId.value; editorOpen.value = false
    await load(); uni.showToast({ title: '空间已保存', icon: 'success' })
  } catch (e) { notify(e) } finally { busy.value = false }
}
async function remove(space) {
  if (busy.value || !await confirmAction('删除「' + space.name + '」？有下级位置或物品时不能删除。')) return
  busy.value = true
  try { await request('/spaces/' + space.id, { method: 'DELETE' }); await load() }
  catch (e) { notify(e) } finally { busy.value = false }
}
function items(space) { go('/pages/items/index?spaceId=' + space.id + '&spaceName=' + encodeURIComponent(space.name)) }
</script>
<template>
  <view class="page with-nav space-page">
    <PageHead title="每一处，都有名字" subtitle="走进一个位置，直接添加放在里面的家具、抽屉或收纳盒。" />
    <view class="space-breadcrumbs">
      <button class="text-button" :disabled="busy" @click="enter('')">全部位置</button>
      <view v-for="crumb in breadcrumbs" :key="crumb.id" class="space-crumb"><text class="muted">›</text><button class="text-button" :disabled="busy" @click="enter(crumb.id)">{{ crumb.name }}</button></view>
    </view>
    <view v-if="editorOpen" class="card space-editor">
      <view class="head-row"><text class="section-title">{{ editingId ? '编辑空间' : '添加收纳空间' }}</text><button class="text-button" :disabled="busy" @click="closeEditor">取消</button></view>
      <text class="space-parent-note">添加到：{{ parent?.location_path || '最外层（独立地点）' }}</text>
      <view class="field"><text class="field-label">空间名称</text><input v-model="name" :disabled="busy" placeholder="例如：书房、书桌、左侧抽屉" maxlength="200" /></view>
      <view class="head-row space-type-summary"><text class="small">类型：{{ spaceLabels[kind] }}{{ manualKind ? '（已选）' : '（自动推荐）' }}</text><button v-if="manualKind" class="text-button" :disabled="busy" @click="manualKind = ''">使用推荐：{{ spaceLabels[suggestedKind] }}</button></view>
      <button class="text-button" :disabled="busy" @click="advanced = !advanced">{{ advanced ? '收起设置' : '调整类型与上级位置' }} {{ advanced ? '⌃' : '⌄' }}</button>
      <view v-if="advanced" class="space-advanced">
        <view class="field"><text class="field-label">空间类型</text><picker :disabled="busy" :range="labels" :value="Math.max(0, kinds.indexOf(kind))" @change="manualKind = kinds[Number($event.detail.value)]"><view class="picker-value">{{ spaceLabels[kind] }} ⌄</view></picker></view>
        <SpacePicker v-model="parentId" :spaces="parentOptions" label="上级位置" empty-label="无上级，放在最外层" />
        <text class="muted small">类型可自由选择，不必按固定层级添加。推荐仅参考名称和上级位置。</text>
      </view>
      <button class="primary" :disabled="busy || !ready" :loading="busy" @click="save">保存空间</button>
    </view>
    <view class="card space-context">
      <view class="head-row"><view class="item-copy"><text class="item-name">{{ current?.name || '收纳层级' }}</text><text class="muted small">{{ current ? '这里的下一级位置' : '选择一个地点，再逐层查看' }} · {{ children.length }} 处</text></view><button v-if="current" class="text-button" :disabled="busy" @click="enter(current.parent_id || '')">返回上级</button></view>
      <button class="primary" :disabled="busy || !ready" @click="openEditor(null, currentId)">{{ current ? '在这里添加下级' : '添加地点' }}</button>
      <view v-if="current" class="head-row"><button class="text-button" @click="items(current)">查看这里的物品（{{ current.item_count }}）</button><button class="text-button" @click="go('/pages/map/index?spaceId=' + current.id)">查看家具地图 ›</button></view>
    </view>
    <view v-for="space in children" :key="space.id" class="card space-card">
      <view class="space-entry" @click="enter(space.id)"><view class="item-copy"><text class="item-name">{{ space.name }}</text><text class="muted small">{{ spaceLabels[space.kind] }} · {{ space.children?.length || 0 }} 处下级位置</text></view><text class="space-chevron">›</text></view>
      <view class="space-card-actions"><button class="space-add-child" :disabled="busy" @click="openEditor(null, space.id)">＋ 添加下级</button><button class="text-button" @click="items(space)">查看物品（{{ space.item_count }}）</button></view>
      <view class="inline-actions space-edit-actions"><button class="text-button" :disabled="busy" @click="openEditor(space)">编辑</button><button class="text-button danger-text" :disabled="busy" @click="remove(space)">删除</button></view>
    </view>
    <view v-if="ready && !children.length" class="empty">{{ current ? '这里还没有下级位置，点上方按钮即可添加。' : '添加家、宿舍或办公室，也可以直接从一个房间开始。' }}</view>
    <view v-if="!ready" class="empty"><button class="text-button" @click="load().catch(notify)">加载位置 / 重试</button></view>
    <MobileNav active="spaces" />
  </view>
</template>
