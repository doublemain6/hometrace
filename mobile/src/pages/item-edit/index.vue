<script setup>
import { reactive, ref } from 'vue'
import { onLoad, onShow } from '@dcloudio/uni-app'
import ItemForm from '../../components/ItemForm.vue'
import PhotoImage from '../../components/PhotoImage.vue'
import { flattenSpaces, formFrom, formatTime, itemPayload } from '../../lib/policies.js'
import { confirmAction, home, keyFor, notify, request, requireSession } from '../../lib/client.js'

const id = ref(''), item = ref(null), form = reactive(formFrom()), spaces = ref([]), history = ref([]), busy = ref(false), ready = ref(false), conflict = ref(false)
onLoad(options => { id.value = options.id || ''; if (!id.value) form.current_space_id = options.spaceId || '' })
onShow(() => { if (requireSession() && !ready.value) load() })
async function load() {
  ready.value = false
  try {
    spaces.value = flattenSpaces(await request('/spaces/tree'))
    if (id.value) {
      const record = await request('/items/' + id.value)
      item.value = record; Object.assign(form, formFrom(record))
      history.value = await request('/items/' + id.value + '/history?limit=20')
    }
    conflict.value = false; ready.value = true
  } catch (e) { notify(e) }
}
async function save() {
  if (busy.value || !ready.value || conflict.value) return
  if (!form.current_space_id && !await confirmAction('暂不指定位置？此物品会保存到档案，但暂时无法在地图中定位。之后可以编辑位置。')) return
  busy.value = true
  try {
    const body = itemPayload(form)
    if (id.value) body.expected_version = item.value.version
    else body.idempotency_key = keyFor('item-create', body)
    await request('/items' + (id.value ? '/' + id.value : ''), { method: id.value ? 'PATCH' : 'POST', body })
    uni.showToast({ title: '物品已保存', icon: 'success' }); home()
  } catch (e) { if (e.status === 409) conflict.value = true; notify(e) }
  finally { busy.value = false }
}
async function remove() {
  if (busy.value || !await confirmAction('删除这件物品档案？如果它属于搬家清单，需先处理清单。')) return
  busy.value = true
  try { await request('/items/' + id.value + '?expected_version=' + item.value.version, { method: 'DELETE' }); home() }
  catch (e) { notify(e) } finally { busy.value = false }
}
</script>
<template>
  <view class="page">
    <text class="eyebrow">INVENTORY / 物品档案</text><text class="page-title">{{ id ? '记录它的近况' : '收好一件小物' }}</text>
    <view v-if="!ready" class="empty">正在读取档案…<button class="text-button" @click="load">重新读取</button></view>
    <view v-else class="card">
      <view v-if="item?.avatar_url" class="detail-avatar"><PhotoImage :src="item.avatar_url" mode="aspectFit" /></view>
      <ItemForm :form="form" :spaces="spaces" />
      <view v-if="conflict" class="notice">档案已变化，或操作存在冲突。重新读取后核对信息再保存。<button class="text-button" @click="load">重新读取档案</button></view>
      <button class="primary" :loading="busy" :disabled="busy || conflict" @click="save">保存物品</button>
      <button v-if="id" class="text-button danger-text centered" :disabled="busy" @click="remove">删除物品档案</button>
    </view>
    <view v-if="history.length" class="card"><text class="section-title">位置足迹（最近 20 条）</text>
      <view v-for="entry in history" :key="entry.id" class="history-entry"><text>{{ entry.from_path || '首次登记' }} → {{ entry.to_path || '暂未指定位置' }}</text><text class="muted small">{{ formatTime(entry.created_at) }}</text></view>
    </view>
    <button class="secondary" :disabled="busy" @click="home">返回物品</button>
  </view>
</template>
