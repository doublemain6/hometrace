<script setup>
import { ref } from 'vue'
import { onShow } from '@dcloudio/uni-app'
import PageHead from '../../components/PageHead.vue'
import MobileNav from '../../components/MobileNav.vue'
import SpacePicker from '../../components/SpacePicker.vue'
import { flattenSpaces, spaceLabels } from '../../lib/policies.js'
import { confirmAction, go, notify, request, requireSession } from '../../lib/client.js'

const spaces = ref([]), name = ref(''), parentId = ref(''), kind = ref('room'), editingId = ref(''), busy = ref(false), ready = ref(false)
const kinds = Object.keys(spaceLabels), labels = Object.values(spaceLabels)
onShow(() => { if (requireSession()) load().catch(notify) })
async function load() { spaces.value = flattenSpaces(await request('/spaces/tree')); ready.value = true }
function reset() { name.value = ''; parentId.value = ''; kind.value = 'room'; editingId.value = '' }
function edit(space) { editingId.value = space.id; name.value = space.name; parentId.value = space.parent_id || ''; kind.value = space.kind; uni.pageScrollTo({ scrollTop: 0, duration: 200 }) }
async function save() {
  if (busy.value) return
  if (!name.value.trim()) return notify(new Error('请填写空间名称'))
  if (kind.value === 'home' && parentId.value) return notify(new Error('住宅只能作为顶层空间'))
  busy.value = true
  try {
    await request('/spaces' + (editingId.value ? '/' + editingId.value : ''), { method: editingId.value ? 'PATCH' : 'POST',
      body: { name: name.value.trim(), parent_id: parentId.value || null, kind: kind.value } })
    reset(); await load(); uni.showToast({ title: '空间已保存', icon: 'success' })
  } catch (e) { notify(e) } finally { busy.value = false }
}
async function remove(space) {
  if (busy.value || !await confirmAction('删除「' + space.name + '」？有子空间或物品时不能删除。')) return
  busy.value = true
  try { await request('/spaces/' + space.id, { method: 'DELETE' }); if (editingId.value === space.id) reset(); await load() }
  catch (e) { notify(e) } finally { busy.value = false }
}
</script>
<template>
  <view class="page with-nav">
    <PageHead title="每一处，都有名字" subtitle="住宅 → 房间 → 家具 → 抽屉，让收纳有迹可循。" />
    <view class="card">
      <view class="head-row"><text class="section-title">{{ editingId ? '编辑空间' : '添加收纳空间' }}</text><button v-if="editingId" class="text-button" @click="reset">取消编辑</button></view>
      <view class="field"><text class="field-label">空间名称</text><input v-model="name" placeholder="例如：书房、书桌、左侧抽屉" maxlength="200" /></view>
      <view class="field"><text class="field-label">空间类型</text><picker :range="labels" :value="kinds.indexOf(kind)" @change="kind = kinds[Number($event.detail.value)]"><view class="picker-value">{{ spaceLabels[kind] }} ⌄</view></picker></view>
      <SpacePicker v-model="parentId" :spaces="spaces.filter(s => s.id !== editingId)" label="上级空间（不指定即为顶层）" />
      <button class="primary" :disabled="busy || !ready" :loading="busy" @click="save">保存空间</button>
    </view>
    <view class="head-row section-head"><text class="section-title">收纳层级</text><text class="muted small">{{ spaces.length }} 处空间</text></view>
    <view v-for="space in spaces" :key="space.id" class="card space-card">
      <view class="head-row"><view class="item-copy"><text class="item-name">{{ space.name }}</text><text class="muted small">{{ space.location_path }}</text></view><text class="badge">{{ spaceLabels[space.kind] }}</text></view>
      <view class="head-row"><button class="text-button" @click="go('/pages/items/index?spaceId=' + space.id + '&spaceName=' + encodeURIComponent(space.name))">查看物品（{{ space.item_count }}）</button><view class="inline-actions"><button class="text-button" :disabled="busy" @click="edit(space)">编辑</button><button class="text-button danger-text" :disabled="busy" @click="remove(space)">删除</button></view></view>
    </view>
    <view v-if="ready && !spaces.length" class="empty">先添加一个住宅或房间。</view>
    <MobileNav active="spaces" />
  </view>
</template>
