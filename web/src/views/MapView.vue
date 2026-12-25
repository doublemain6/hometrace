<script setup>
import { computed, onMounted, onUnmounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ArrowDown, ArrowLeft, ArrowRight, ArrowUp, Check, ChevronRight, House, MapPin, Pencil, RotateCcw } from 'lucide-vue-next'
import { flattenSpaces, queryString, request } from '../lib/api.js'
import { ancestors, arrange, furnitureIcons, tileStyle } from '../lib/furniture-map.js'
import ProtectedImage from '../components/ProtectedImage.vue'
import MapSpaceEditor from '../components/MapSpaceEditor.vue'
import {createMapGesture,excludedSpaces} from '../lib/map-gesture.js'

const route = useRoute()
const router=useRouter(),editorOpen=ref(false),editorSpace=ref(null),selectedItem=ref(null)
const drag=reactive({active:false,subject:null,x:0,y:0,hover:''})
const nodes = ref([]), currentId = ref(''), selectedId = ref(''), placements = ref([]), saved = ref([]), version = ref(0)
const loading = ref(true), error = ref(''), editing = ref(false), saving = ref(false), notice = ref('')
const items = ref([]), total = ref(0), itemLoading = ref(false), itemError = ref('')
const spaces = computed(() => flattenSpaces(nodes.value))
const current = computed(() => spaces.value.find(s => s.id === currentId.value))
const children = computed(() => current.value?.children || [])
const selected = computed(() => children.value.find(s => s.id === selectedId.value))
const detail = computed(() => current.value)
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
    const id = focus ? focus.id : route.query.space_id || currentId.value || nodes.value[0]?.id || ''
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
    await loadItems()
  } catch (e) { if (sequence === mapSequence) error.value = e.message }
  finally { if (sequence === mapSequence) loading.value = false }
}
function editSpace(space=null){editorSpace.value=space;editorOpen.value=true}
async function spaceSaved(){editorOpen.value=false;await load()}
async function deleteSpace(space){if(!space?.parent_id||!window.confirm('删除「'+space.name+'」？有物品或下级空间时不能删除。'))return;try{await request('/spaces/'+space.id,{method:'DELETE'});if(space.id===currentId.value)currentId.value=space.parent_id;await load()}catch(e){error.value=e.message}}
const gesture=createMapGesture({state:drag,busy:()=>loading.value||saving.value||editorOpen.value,
  async measure(){const viewport=document.querySelector('.furniture-workspace');return {targets:[...document.querySelectorAll('[data-map-kind]')].map(el=>({kind:el.dataset.mapKind,id:el.dataset.mapId,rect:el.getBoundingClientRect()})),viewport:viewport?.getBoundingClientRect()}},
  begin(t){const record=t.kind==='space'?children.value.find(s=>s.id===t.id):items.value.find(i=>i.id===t.id);return record?{...t,record:{...record},sourceId:currentId.value,excluded:t.kind==='space'?excludedSpaces(spaces.value,t.id):new Set()}:null},
  canEnter:(t,s)=>!!t.id&&!s.excluded.has(t.id),navigate:id=>open(id),scroll:delta=>{const el=document.querySelector('.furniture-workspace');if(el)el.scrollTop+=delta},
  tap(t,twice){if(t.kind==='parent')return open(t.id);if(t.kind==='space'){selectedId.value=t.id;if(twice)open(t.id)}else{selectedItem.value=items.value.find(i=>i.id===t.id);if(twice)router.push({path:'/items',query:{edit:t.id}})}},
  async drop(s,t,point){const destination=t&&t.kind!=='item'&&t.id!==s.id&&!s.excluded.has(t.id)?t.id:currentId.value;if(!destination||s.excluded.has(destination))return;
    if(destination===s.sourceId){if(s.kind==='space'){const r=document.querySelector('.furniture-board').getBoundingClientRect(),p=placements.value.find(p=>p.space_id===s.id);if(p){p.x=Math.max(0,Math.min(100,((point.x-r.left)/r.width*100-12.5)/.75));p.y=Math.max(0,Math.min(100,((point.y-r.top)/r.height*100-12.5)/.75));await save()}}return}
    if(!window.confirm('将「'+s.record.name+'」移动到「'+spaces.value.find(p=>p.id===destination)?.location_path+'」？'))return load();
    try{if(s.kind==='space')await request('/spaces/'+s.id,{method:'PATCH',body:{parent_id:destination,expected_parent_id:s.record.parent_id}});else await request('/items/'+s.id+'/move',{method:'POST',body:{new_space_id:destination,expected_version:s.record.version,idempotency_key:crypto.randomUUID(),evidence:{source:'map_drag'}}});await load()}catch(e){error.value=e.message}
  },cancel:load,error:e=>{error.value=e.message},
})
function press(e){if(e.button===0)gesture.start({x:e.clientX,y:e.clientY})}
function pointerMove(e){if(drag.active)e.preventDefault();gesture.move({x:e.clientX,y:e.clientY})}
function pointerEnd(){gesture.end().catch(e=>error.value=e.message)}
function pointerCancel(){gesture.end(true).catch(e=>error.value=e.message)}
onMounted(()=>{window.addEventListener('pointermove',pointerMove,{passive:false});window.addEventListener('pointerup',pointerEnd);window.addEventListener('pointercancel',pointerCancel)})
onUnmounted(()=>{gesture.dispose();window.removeEventListener('pointermove',pointerMove);window.removeEventListener('pointerup',pointerEnd);window.removeEventListener('pointercancel',pointerCancel)})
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
    <div class="page-heading"><div><span class="eyebrow">A LITTLE MAP OF HOME</span><h1>家庭地图<span class="heading-dot">.</span></h1><p>双击进入，长按拖动；空间和物品一起管理。</p></div><button class="button primary" :disabled="drag.active||loading" @click="editSpace()">新增下级空间</button></div>
    <div class="map-location-bar"><label>当前地图位置<select :value="currentId" :disabled="saving" @change="open($event.target.value)"><option value="">请选择一个位置</option><option v-for="space in spaces" :key="space.id" :value="space.id">{{ space.location_path }}</option></select></label><div class="map-breadcrumbs"><button v-for="crumb in crumbs" :key="crumb.id" class="text-button" :disabled="saving" @click="open(crumb.id)">{{ crumb.name }}<ChevronRight :size="12" /></button></div></div>
    <p v-if="notice" class="success-message" role="status"><Check :size="16" />{{ notice }}</p>
    <p v-if="error" class="error-message" role="alert">{{ error }}<button class="text-button" :disabled="saving" @click="editing = false; open(currentId)">重新加载地图</button></p>
    <div v-if="loading" class="loading-state">正在展开家具地图…</div>
    <div v-else-if="!current" class="empty-state"><House :size="40" /><h2>先给家具一个位置</h2><p>已有地点、房间和家具会自动出现在地图中。</p><RouterLink class="button primary" to="/spaces">添加收纳位置</RouterLink></div>
    <div class="map-save-actions"><button class="button secondary" :disabled="!current||drag.active" @click="editSpace(current)">编辑当前空间</button><button class="button secondary" :disabled="!current?.parent_id||drag.active" @click="deleteSpace(current)">删除当前空间</button></div>
    <div class="furniture-workspace unified-web-map" :class="{carrying:drag.active}">
      <div class="map-scene">
        <div v-if="current?.parent_id" class="web-parent-gate" data-map-kind="parent" :data-map-id="current.parent_id" :class="{hovering:drag.hover==='parent:'+current.parent_id}" @pointerdown.prevent="press">↰ 上级位置：{{ spaces.find(s=>s.id===current.parent_id)?.name }}</div>
        <div class="section-heading"><div><h2>{{ current?.name }}</h2><p class="map-hint">{{ drag.active?'正在拖动，悬停入口切换层级，松手后确认':'下级空间 · 双击打开，长按拖动' }}</p></div></div>
        <div v-if="!error || editing" class="furniture-board" :style="{ height: boardHeight + 'px' }">
          <span class="map-floor-label">{{ current?.name }}</span>
          <p v-if="!children.length" class="map-empty">这里还没有下级位置</p>
          <button v-for="placement in placements" :key="placement.space_id" :class="['furniture-tile', { chosen: selectedId === placement.space_id,hovering:drag.hover==='space:'+placement.space_id }]" :style="tileStyle(placement)" :aria-label="'查看位置 ' + children.find(s => s.id === placement.space_id)?.name" :aria-pressed="selectedId === placement.space_id" :disabled="saving" data-map-kind="space" :data-map-id="placement.space_id" @pointerdown.prevent="press" @click.stop>
            <img :src="'/furniture/' + placement.icon + '.png'" alt="" class="furniture-sprite" draggable="false" />
            <strong>{{ children.find(s => s.id === placement.space_id)?.name }}</strong>
          </button>
        </div>
        <p class="map-hint">插画用于辨认位置；示意布局可自由调整。</p>
      </div>
      <aside v-if="detail" class="map-detail">
        <div class="section-heading"><h2>{{ detail.name }}</h2><button v-if="selected" class="text-button" @click="selectedId = ''">取消选中</button></div>
        <p class="item-location"><MapPin :size="14" />{{ detail.location_path }}</p>
        <div v-if="selected" class="map-save-actions"><button class="button primary map-enter" @click="open(selected.id)">进入 {{ selected.name }}</button><button class="button secondary" @click="editSpace(selected)">编辑空间</button><button class="button secondary" @click="deleteSpace(selected)">删除空间</button></div>
        <label v-if="selectedPlacement">家具图案<select v-model="selectedPlacement.icon" :disabled="saving" @change="save"><option v-for="(label,key) in furnitureIcons" :key="key" :value="key">{{ label }}</option></select></label>
        <h3>直接存放的物品（{{ total }}）</h3>
        <p v-if="itemLoading && !items.length" class="map-hint">正在加载物品…</p>
        <p v-else-if="itemError" class="error-message">{{ itemError }}<button class="text-button" @click="loadItems()">重试物品列表</button></p>
        <p v-else-if="!items.length" class="map-hint">这里没有直接放置的物品，试试进入下级位置。</p>
        <div v-for="item in items" :key="item.id" class="map-item" data-map-kind="item" :data-map-id="item.id" @pointerdown.prevent="press"><ProtectedImage v-if="item.avatar_url" :src="item.avatar_url" :alt="item.name" /><span v-else class="map-item-thumb" aria-label="暂无物品图片">◈</span><span><strong>{{ item.name }}</strong><small>{{ item.quantity }} {{ item.unit }}</small></span><RouterLink :to="{path:'/items',query:{edit:item.id}}" class="text-button">编辑</RouterLink></div>
        <button v-if="items.length < total" class="text-button" :disabled="itemLoading" @click="loadItems(true)">加载更多物品</button>
        <RouterLink class="location-link map-inventory-link" :to="{ path: '/items', query: { space_id: detail.id } }">查看这里的全部物品<ChevronRight :size="16" /></RouterLink>
      </aside>
    </div>
    <div v-if="drag.active" class="web-map-ghost" :style="{left:drag.x+'px',top:drag.y+'px'}">{{ drag.subject?.record.name }}</div>
    <MapSpaceEditor v-if="editorOpen" :space="editorSpace" :parent-id="currentId" :spaces="spaces" @close="editorOpen=false" @saved="spaceSaved"/>
  </section>
</template>
