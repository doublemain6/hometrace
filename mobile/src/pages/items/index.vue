<script setup>
import { computed, ref } from 'vue'
import { onLoad, onShow } from '@dcloudio/uni-app'
import PageHead from '../../components/PageHead.vue'
import MobileNav from '../../components/MobileNav.vue'
import PhotoImage from '../../components/PhotoImage.vue'
import SpacePicker from '../../components/SpacePicker.vue'
import { colors, flattenSpaces } from '../../lib/policies.js'
import { confirmAction, go, keyFor, notify, query, request, requireSession, session } from '../../lib/client.js'

const items = ref([]), total = ref(0), loading = ref(false), name = ref(''), selectedColors = ref([]), spaceId = ref(''), spaceName = ref('')
const title = computed(() => spaceId.value ? spaceName.value || '位置中的物品' : '物有所归')
const selecting=ref(false), selected=ref([]), batchSpace=ref(''), spaces=ref([]), batchBusy=ref(false)
async function beginBatch(){selecting.value=!selecting.value;selected.value=[];if(selecting.value)try{spaces.value=flattenSpaces(await request('/spaces/tree'));batchSpace.value=spaceId.value||spaces.value[0]?.id||''}catch(e){notify(e)}}
async function toggleItem(item){
  const id=item.id||item.item_id
  if(selected.value.some(i=>i.id===id)){selected.value=selected.value.filter(i=>i.id!==id);return}
  if(selected.value.length>=100)return notify(new Error('一次最多选择 100 件物品'))
  try{const record=item.version===undefined?await request('/items/'+id):item;selected.value.push(record)}catch(e){notify(e)}
}
function openItem(item){if(selecting.value)toggleItem(item);else go('/pages/item-edit/index?id='+(item.id||item.item_id))}
async function batchMove(){
  if(batchBusy.value||!selected.value.length||!batchSpace.value)return
  if(!await confirmAction('将选中的 '+selected.value.length+' 件物品移动到「'+spaces.value.find(s=>s.id===batchSpace.value)?.location_path+'」？'))return
  batchBusy.value=true
  try{const body={items:selected.value.map(i=>({item_id:i.id,expected_version:i.version})),new_space_id:batchSpace.value};await request('/items/batch-move',{method:'POST',body:{...body,idempotency_key:keyFor('batch-move',body)}});selected.value=[];selecting.value=false;await load();uni.showToast({title:'位置已批量更新',icon:'success'})}catch(e){notify(e);if(e.status===409){selected.value=[];await load()}}finally{batchBusy.value=false}
}
let sequence = 0, appliedQuery = ''
onLoad(options => { spaceId.value = options.spaceId || ''; spaceName.value = options.spaceName ? decodeURIComponent(options.spaceName) : '' })
onShow(() => { if (requireSession()) load() })
function toggleColor(value) { selectedColors.value = selectedColors.value.includes(value) ? selectedColors.value.filter(c => c !== value) : [...selectedColors.value, value]; load() }
async function load(more = false) {
  const signature = JSON.stringify([name.value.trim(), selectedColors.value, spaceId.value])
  more = more && signature === appliedQuery
  const current = ++sequence
  loading.value = true
  const offset = more ? items.value.length : 0
  try {
    const data = selectedColors.value.length && !spaceId.value
      ? await request('/search', { method: 'POST', body: { name: name.value.trim() || null, colors: selectedColors.value, limit: 20, offset } })
      : await request('/items?' + query({ q: name.value.trim(), space_id: spaceId.value, limit: 20, offset }))
    if (current !== sequence) return
    items.value = more ? [...items.value, ...data.results] : data.results
    total.value = data.total
    appliedQuery = signature
  } catch (e) { if (current === sequence) { if (!more) { items.value = []; total.value = 0 }; notify(e) } }
  finally { if (current === sequence) loading.value = false }
}
function clearSpace() { spaceId.value = ''; spaceName.value = ''; load() }
</script>
<template>
  <view class="page with-nav">
    <PageHead :title="title" :subtitle="session.user?.household_name + ' · 让生活井井有条'" />
    <view class="action-grid">
      <button class="primary" @click="go('/pages/item-edit/index' + (spaceId ? '?spaceId=' + spaceId : ''))">＋ 手动登记</button>
      <button class="secondary" @click="go('/pages/registration/index')">拍照登记</button>
    </view>
    <button class="secondary" @click="go('/pages/search/index')">智能找物 / 猜测位置 ›</button>
    <view class="card search-card">
      <view class="search-row"><input v-model="name" placeholder="按名称找物品" maxlength="200" confirm-type="search" @confirm="load()" /><button class="compact primary" :disabled="loading" @click="load()">查找</button></view>
      <view v-if="!spaceId" class="chips color-filters"><button v-for="[value, label, hex] in colors" :key="value" :class="['chip', { chosen: selectedColors.includes(value) }]" @click="toggleColor(value)"><text class="color-dot" :style="{ background: hex }" />{{ label }}</button></view>
      <view v-else class="head-row"><text class="muted small">仅显示当前空间直接放置的物品</text><button class="text-button" @click="clearSpace">查看全部</button></view>
    </view>
    <view class="head-row section-head"><text class="section-title">{{ spaceId ? '此处收纳' : '我的物品' }}</text><text class="muted small">{{ total }} 件档案</text></view>
    <button class="secondary" :disabled="batchBusy" @click="beginBatch">{{ selecting?'取消批量选择':'批量修改地点' }}</button>
    <view v-if="selecting" class="card batch-panel"><text>已选择 {{ selected.length }} 件（最多 100 件）</text><SpacePicker v-model="batchSpace" :spaces="spaces" required label="统一移动到"/><button class="primary" :disabled="batchBusy||!selected.length" :loading="batchBusy" @click="batchMove">移动所选物品</button></view>
    <view v-if="loading && !items.length" class="empty">正在整理物品清单…</view>
    <view v-else-if="!items.length" class="empty card"><text class="empty-symbol">◈</text><text class="section-title">{{ name || selectedColors.length ? '还没有找到匹配物品' : '从第一件物品开始' }}</text><text class="muted">试试登记常用物品，并记下它的位置。</text></view>
    <view v-for="item in items" :key="item.id || item.item_id" class="item-card" :class="{chosen:selecting&&selected.some(i=>i.id===(item.id||item.item_id))}" @click="openItem(item)">
      <text v-if="selecting" class="batch-check">{{ selected.some(i=>i.id===(item.id||item.item_id))?'☑':'☐' }}</text>
      <view class="avatar"><PhotoImage :src="item.avatar_url" /></view>
      <view class="item-copy"><text class="item-name">{{ item.name }}</text><text class="muted small">{{ item.location_path || '尚未指定位置' }}</text><text v-if="item.quantity" class="item-meta">{{ item.category || '未分类' }} · {{ item.quantity }} {{ item.unit }}</text><text v-if="!selecting&&(item.current_space_id || item.space_id)" class="map-location-action" @click.stop="go('/pages/map/index?focusSpaceId=' + (item.current_space_id || item.space_id))">在地图中查看 ›</text></view><button v-if="!selecting" class="text-button" @click.stop="openItem(item)">编辑</button>
    </view>
    <button v-if="items.length < total" class="secondary" :disabled="loading" :loading="loading" @click="load(true)">加载更多</button>
    <MobileNav active="items" />
  </view>
</template>
