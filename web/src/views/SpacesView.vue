<script setup>
import { computed, nextTick, onMounted, reactive, ref } from 'vue'
import { ArrowDownRight, Box, Check, ChevronRight, DoorOpen, House, Library, MapPin, Pencil, Plus, Table2, Trash2, X } from 'lucide-vue-next'
import SpaceTree from '../components/SpaceTree.vue'
import { flattenSpaces, request, spaceLabels } from '../lib/api.js'

const nodes = ref([])
const spaces = computed(() => flattenSpaces(nodes.value))
const selectedId = ref('')
const selected = computed(() => spaces.value.find(s => s.id === selectedId.value))
const loading = ref(true)
const error = ref('')
const notice = ref('')
const dialog = ref(null)
const editingId = ref('')
const busy = ref(false)
const formError = ref('')
const form = reactive({ name: '', kind: 'room', parent_id: '' })
const icons = { home: House, room: DoorOpen, furniture: Table2, container: Box, drawer: Library, shelf: Library }
const parentOptions = computed(() => {
  const editing = spaces.value.find(s => s.id === editingId.value)
  const excluded = new Set(editing ? flattenSpaces([editing]).map(s => s.id) : [])
  return spaces.value.filter(s => !excluded.has(s.id))
})

async function load() {
  loading.value = true
  error.value = ''
  try {
    nodes.value = await request('/spaces/tree')
    if (!spaces.value.some(s => s.id === selectedId.value)) selectedId.value = nodes.value[0]?.id || ''
  } catch (e) { error.value = e.message }
  finally { loading.value = false }
}
async function openEditor(space = null, parentId = '') {
  editingId.value = space?.id || ''
  Object.assign(form, { name: space?.name || '', kind: space?.kind || (parentId ? 'room' : 'home'), parent_id: space?.parent_id || parentId || '' })
  formError.value = ''
  await nextTick()
  dialog.value.showModal()
}
function closeEditor() { if (!busy.value) dialog.value.close() }
async function save() {
  busy.value = true
  formError.value = ''
  try {
    const data = await request(editingId.value ? `/spaces/${editingId.value}` : '/spaces', {
      method: editingId.value ? 'PATCH' : 'POST', body: { ...form, parent_id: form.parent_id || null },
    })
    selectedId.value = data.id
    notice.value = editingId.value ? '空间已更新' : '空间已创建'
    dialog.value.close()
    await load()
  } catch (e) { formError.value = e.message }
  finally { busy.value = false }
}
async function removeSelected() {
  if (!selected.value || !window.confirm(`确定删除「${selected.value.name}」？请先移走其中的物品和子空间。`)) return
  busy.value = true
  error.value = ''
  try { await request(`/spaces/${selectedId.value}`, { method: 'DELETE' }); notice.value = '空间已删除'; selectedId.value = ''; await load() }
  catch (e) { error.value = e.message }
  finally { busy.value = false }
}
onMounted(load)
</script>

<template>
  <section>
    <div class="page-heading"><div><span class="eyebrow">A HOME FOR EVERYTHING</span><h1>空间管理<span class="heading-dot">.</span></h1><p>从房间到抽屉，一层一层整理家的秩序。</p></div><button class="button primary" @click="openEditor()"><Plus :size="18" />添加空间</button></div>
    <p v-if="notice" class="success-message" role="status"><Check :size="16" />{{ notice }}<button class="icon-button" aria-label="关闭提示" @click="notice = ''"><X :size="14" /></button></p>
    <p v-if="error" role="alert" class="error-message">{{ error }}<button class="text-button" @click="load">重试</button></p>
    <div v-if="loading" class="loading-state" role="status"><span class="spinner"></span>正在展开你的家…</div>
    <div v-else-if="!nodes.length && !error" class="empty-state"><span class="empty-icon"><House :size="42" :stroke-width="1.2" /></span><h2>先为家画一个轮廓</h2><p>建立住宅，再添加房间、家具和抽屉。</p><button class="button primary" @click="openEditor()"><Plus :size="17" />创建第一个空间</button></div>
    <div v-else-if="nodes.length" class="space-workspace">
      <aside class="space-directory"><div class="directory-heading"><strong>收纳目录</strong><span>{{ spaces.length }} 个空间</span></div><SpaceTree :nodes="nodes" :selected-id="selectedId" @select="selectedId = $event" /><p class="directory-hint">右侧数字为直接存放的物品档案数。</p></aside>
      <div v-if="selected" class="space-detail"><div class="space-detail-top"><span class="large-space-icon"><component :is="icons[selected.kind] || Box" :size="36" :stroke-width="1.3" /></span><span class="pill">{{ spaceLabels[selected.kind] || selected.kind }}</span></div><div class="space-detail-heading"><div><h2>{{ selected.name }}</h2><p class="item-location"><MapPin :size="15" />{{ selected.location_path }}</p></div><div class="space-actions"><button class="icon-button" aria-label="修改当前空间" @click="openEditor(selected)"><Pencil :size="18" /></button><button class="icon-button danger-hover" :disabled="busy" aria-label="删除当前空间" @click="removeSelected"><Trash2 :size="18" /></button></div></div><div class="space-stats"><div><strong>{{ selected.item_count }}</strong><span>直接存放的物品</span></div><div><strong>{{ selected.children.length }}</strong><span>下一级收纳空间</span></div></div><RouterLink class="location-link" :to="{ path: '/items', query: { space_id: selected.id } }">查看这里的物品<ChevronRight :size="16" /></RouterLink><div class="section-heading"><h3><ArrowDownRight :size="17" />下一级空间</h3><button class="text-button" @click="openEditor(null, selected.id)"><Plus :size="16" />添加子空间</button></div><div v-if="selected.children.length" class="child-spaces"><button v-for="child in selected.children" :key="child.id" @click="selectedId = child.id"><span class="child-space-symbol"><component :is="icons[child.kind] || Box" :size="25" :stroke-width="1.4" /></span><strong>{{ child.name }}</strong><small>{{ spaceLabels[child.kind] }} · {{ child.item_count }} 件档案</small><ChevronRight :size="16" /></button></div><div v-else class="subspace-empty"><Box :size="28" :stroke-width="1.2" /><p>还没有下一级空间</p><span>可以添加家具、抽屉或收纳箱，让位置更具体。</span></div></div>
    </div>
    <dialog ref="dialog" class="editor-dialog space-editor-dialog" aria-labelledby="space-editor-title" @cancel.prevent="closeEditor"><header class="dialog-header"><div><h2 id="space-editor-title">{{ editingId ? '修改空间' : '添加收纳空间' }}</h2><p>给每一个收纳角落起个容易记住的名字。</p></div><button class="icon-button" :disabled="busy" aria-label="关闭空间窗口" @click="closeEditor"><X :size="20" /></button></header><form @submit.prevent="save"><div class="dialog-fields"><label>空间名称 <span class="required">*</span><input v-model="form.name" autofocus maxlength="200" required placeholder="例如：书房、书桌、左侧抽屉" /></label><label>空间类型<select v-model="form.kind"><option v-for="(label, value) in spaceLabels" :key="value" :value="value">{{ label }}</option></select></label><label>所属上级空间<select v-model="form.parent_id"><option value="">无，作为顶层空间</option><option v-for="space in parentOptions" :key="space.id" :value="space.id">{{ space.location_path }}</option></select></label><p class="field-hint">住宅只能放在顶层。普通空间可以逐层组织，已有目录保持兼容。</p><p v-if="formError" class="error-message" role="alert">{{ formError }}</p></div><footer class="dialog-footer"><button class="button secondary" type="button" :disabled="busy" @click="closeEditor">取消</button><button class="button primary" type="submit" :disabled="busy"><Check :size="17" />{{ busy ? '保存中…' : '保存空间' }}</button></footer></form></dialog>
  </section>
</template>
