<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import { ArrowLeft, ArrowRight, Camera, Check, Clock3, History, MapPin, Package, Pencil, Plus, Search, SlidersHorizontal, Trash2, X } from 'lucide-vue-next'
import ItemEditor from '../components/ItemEditor.vue'
import ProtectedImage from '../components/ProtectedImage.vue'
import { colors, flattenSpaces, formatTime, queryString, request } from '../lib/api.js'

const items = ref([])
const total = ref(0)
const spaceNodes = ref([])
const spaces = computed(() => flattenSpaces(spaceNodes.value))
const q = ref('')
const route = useRoute()
const spaceId = ref(typeof route.query.space_id === 'string' ? route.query.space_id : '')
const offset = ref(0)
const limit = 12
const loading = ref(true)
const error = ref('')
const notice = ref('')
const batchMode=ref(false),batchSelected=ref([]),batchSpace=ref(''),batchBusy=ref(false)
function toggleBatch(){batchMode.value=!batchMode.value;batchSelected.value=[];batchSpace.value=spaceId.value||spaces.value[0]?.id||''}
function selectBatch(item,checked){batchSelected.value=checked?[...batchSelected.value,item]:batchSelected.value.filter(i=>i.id!==item.id)}
async function batchMove(){
  if(!batchSelected.value.length||!batchSpace.value||batchBusy.value)return
  if(!window.confirm('将选中的 '+batchSelected.value.length+' 件物品移动到「'+spaces.value.find(s=>s.id===batchSpace.value)?.location_path+'」？'))return
  batchBusy.value=true;error.value=''
  try{await request('/items/batch-move',{method:'POST',body:{items:batchSelected.value.map(i=>({item_id:i.id,expected_version:i.version})),new_space_id:batchSpace.value,idempotency_key:crypto.randomUUID()}});batchSelected.value=[];batchMode.value=false;await saved('位置已批量更新')}catch(e){error.value=e.message;if(e.status===409){batchSelected.value=[];await loadItems()}}finally{batchBusy.value=false}
}
const editorOpen = ref(false)
const editing = ref(null)
const deletingId = ref('')
const historyDialog = ref(null)
const historyItem = ref(null)
const historyRows = ref([])
const historyLoading = ref(false)
const historyError = ref('')
let requestNumber = 0

async function loadItems() {
  const current = ++requestNumber
  loading.value = true
  error.value = ''
  try {
    const data = await request(`/items?${queryString({ q: q.value, space_id: spaceId.value, limit, offset: offset.value })}`)
    if (current === requestNumber) { items.value = data.results; total.value = data.total }
  } catch (e) { if (current === requestNumber) error.value = e.message }
  finally { if (current === requestNumber) loading.value = false }
}
async function loadSpaces() { spaceNodes.value = await request('/spaces/tree') }
function applyFilter() { offset.value = 0; loadItems() }
function edit(item = null) { editing.value = item; editorOpen.value = true }
async function saved(message) { notice.value = message; await Promise.all([loadItems(), loadSpaces()]).catch(e => { error.value = e.message }) }
function colorName(value) { return colors.find(c => c.value === value)?.label || value }
async function remove(item) {
  if (!window.confirm(`确定删除「${item.name}」？已被搬家清单引用的物品不能删除。`)) return
  deletingId.value = item.id
  error.value = ''
  try {
    await request(`/items/${item.id}?expected_version=${item.version}`, { method: 'DELETE' })
    if (items.value.length === 1 && offset.value >= limit) offset.value -= limit
    await saved('物品已删除')
  } catch (e) { error.value = e.message }
  finally { deletingId.value = '' }
}
async function showHistory(item) {
  historyItem.value = item
  historyRows.value = []
  historyError.value = ''
  historyLoading.value = true
  historyDialog.value.showModal()
  try { historyRows.value = await request(`/items/${item.id}/history?limit=100`) }
  catch (e) { historyError.value = e.message }
  finally { historyLoading.value = false }
}
function turnPage(direction) { offset.value += direction * limit; loadItems() }
onMounted(async () => {
  try {
    await Promise.all([loadItems(), loadSpaces()])
    if (typeof route.query.edit === 'string') edit(await request('/items/' + encodeURIComponent(route.query.edit)))
  } catch (e) { error.value = e.message }
})
</script>

<template>
  <section>
    <div class="page-heading"><div><span class="eyebrow">MY BELONGINGS</span><h1>物品清单<span class="heading-dot">.</span></h1><p>放好每一件小物品，留住生活的秩序感。</p></div><div class="page-heading-actions"><RouterLink class="button primary" to="/registration"><Camera :size="18" />拍照登记</RouterLink><button class="button secondary" @click="edit()"><Plus :size="18" />登记物品</button></div></div>
    <div class="inventory-summary"><span class="summary-symbol"><Package :size="25" /></span><div><strong>{{ total }}<small> 件物品档案</small></strong><p>{{ q || spaceId ? '当前筛选结果' : '每一份记录，都是下一次找到的线索。' }}</p></div><span class="summary-decoration" aria-hidden="true"><Package :size="55" :stroke-width="0.8" /><span></span></span></div>
    <form class="filter-bar" @submit.prevent="applyFilter"><div class="search-input"><Search :size="18" /><input v-model="q" aria-label="搜索物品名称" placeholder="输入物品名称，找找它在哪里…" /><button class="search-submit" type="submit">搜索</button></div><div class="space-filter"><SlidersHorizontal :size="16" /><select v-model="spaceId" aria-label="筛选放置位置" @change="applyFilter"><option value="">全部位置</option><option v-for="space in spaces" :key="space.id" :value="space.id">{{ space.location_path }}</option></select></div></form>
    <div class="map-save-actions"><button class="button secondary" :disabled="batchBusy" @click="toggleBatch">{{ batchMode?'取消批量选择':'批量修改地点' }}</button><template v-if="batchMode"><span>已选择 {{ batchSelected.length }} 件</span><label>统一移动到<select v-model="batchSpace"><option v-for="s in spaces" :key="s.id" :value="s.id">{{ s.location_path }}</option></select></label><button class="button primary" :disabled="batchBusy||!batchSelected.length" @click="batchMove">移动所选物品</button></template></div>
    <p v-if="notice" class="success-message" role="status"><Check :size="16" />{{ notice }}<button class="icon-button" aria-label="关闭提示" @click="notice = ''"><X :size="14" /></button></p>
    <p v-if="error" role="alert" class="error-message">{{ error }}<button class="text-button" @click="loadItems">重试</button></p>
    <div v-if="loading" class="loading-state" role="status"><span class="spinner"></span>正在翻开你的物品档案…</div>
    <div v-else-if="!items.length && !error" class="empty-state"><span class="empty-icon"><Package :size="40" :stroke-width="1.2" /></span><h2>{{ q || spaceId ? '没有找到匹配的物品' : '给第一件物品一个归处' }}</h2><p>{{ q || spaceId ? '换个名称或位置再试试，也可以清除筛选。' : '先建立收纳空间，再记录名称、颜色和放置位置。' }}</p><button v-if="q || spaceId" class="button secondary" @click="q = ''; spaceId = ''; applyFilter()">清除筛选</button><button v-else class="button primary" @click="edit()"><Plus :size="17" />登记第一件物品</button></div>
    <div v-else-if="items.length" class="item-grid" :aria-busy="loading">
      <article v-for="item in items" :key="item.id" class="item-card">
        <label v-if="batchMode" class="batch-item-select"><input type="checkbox" :checked="batchSelected.some(i=>i.id===item.id)" :aria-label="'选择'+item.name" @change="selectBatch(item,$event.target.checked)"/>选择此物品</label>
        <div class="item-visual" :class="item.colors.includes('red') ? 'tint-rose' : item.colors.includes('blue') ? 'tint-blue' : 'tint-sage'"><ProtectedImage v-if="item.avatar_url" :src="item.avatar_url" :alt="item.name" /><Package v-else :size="58" :stroke-width="1.1" /><span class="quantity-badge">{{ item.quantity }} {{ item.unit }}</span></div>
        <div class="item-card-content"><div class="item-meta"><span>{{ item.category || '未分类' }}</span><span v-if="item.shape">{{ item.shape }}</span></div><h2>{{ item.name }}</h2><p class="item-location"><MapPin :size="14" /><span>{{ item.location_path || '尚未指定位置' }}</span></p><div class="item-tags"><span v-for="color in item.colors" :key="color" class="chip"><i :style="{ backgroundColor: colors.find(c => c.value === color)?.hex || '#bbb' }"></i>{{ colorName(color) }}</span><span v-for="tag in item.tags.slice(0, 2)" :key="tag" class="tag-chip">{{ tag }}</span></div><p v-if="item.description" class="item-description">{{ item.description }}</p><div class="item-card-footer"><span><Clock3 :size="12" />{{ formatTime(item.last_confirmed_at).split(' ')[0] }}</span><div><RouterLink v-if="item.current_space_id" class="icon-button" :to="{ path: '/map', query: { focus_space_id: item.current_space_id } }" :aria-label="`在地图中定位${item.name}`"><MapPin :size="16" /></RouterLink><button class="icon-button" :aria-label="`查看${item.name}的位置历史`" @click="showHistory(item)"><History :size="16" /></button><button class="icon-button" :aria-label="`编辑${item.name}`" @click="edit(item)"><Pencil :size="16" /></button><button class="icon-button danger-hover" :disabled="deletingId === item.id" :aria-label="`删除${item.name}`" @click="remove(item)"><Trash2 :size="16" /></button></div></div></div>
      </article>
    </div>
    <nav v-if="total > limit" class="pagination" aria-label="物品分页"><span>第 {{ offset + 1 }}～{{ Math.min(offset + limit, total) }} 条，共 {{ total }} 条</span><div><button class="button secondary small" :disabled="loading || offset === 0" @click="turnPage(-1)"><ArrowLeft :size="15" />上一页</button><button class="button secondary small" :disabled="loading || offset + limit >= total" @click="turnPage(1)">下一页<ArrowRight :size="15" /></button></div></nav>
    <ItemEditor v-if="editorOpen" :item="editing" :spaces="spaces" @close="editorOpen = false" @saved="saved" />
    <dialog ref="historyDialog" class="editor-dialog history-dialog" aria-labelledby="history-title"><header class="dialog-header"><div><h2 id="history-title">位置历史</h2><p>{{ historyItem?.name }}</p></div><button class="icon-button" aria-label="关闭位置历史" @click="historyDialog.close()"><X :size="20" /></button></header><div class="dialog-fields"><p v-if="historyLoading" role="status">正在读取历史…</p><p v-else-if="historyError" class="error-message" role="alert">{{ historyError }}</p><p v-else-if="!historyRows.length" class="muted">暂无位置历史。</p><ol v-else class="history-list"><li v-for="row in historyRows" :key="row.id"><span class="history-pin"><MapPin :size="15" /></span><div><strong>{{ row.to_path || '未指定位置' }}</strong><p>{{ row.from_path ? `原位置：${row.from_path}` : '首次登记或确认' }}</p><small>{{ formatTime(row.created_at) }} · 版本 {{ row.item_version }}</small></div></li></ol></div></dialog>
  </section>
</template>
