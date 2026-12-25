<script setup>
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ArrowRight, Camera, Check, CheckCircle2, Crop, Layers, Pencil, Plus, RefreshCw, Sparkles, Trash2, Upload, X } from 'lucide-vue-next'
import CandidateEditor from '../components/CandidateEditor.vue'
import CroppedPreview from '../components/CroppedPreview.vue'
import ProtectedImage from '../components/ProtectedImage.vue'
import { flattenSpaces, formatTime, request } from '../lib/api.js'
import { session } from '../lib/session.js'

const route = useRoute(), router = useRouter()
const capabilities = ref({ ai_available: false, max_photos: 8, max_photo_bytes: 10485760 })
const spaces = ref([]), photos = ref([]), recent = ref([]), job = ref(null)
const locationId = ref(typeof route.query.target_space_id === 'string' ? route.query.target_space_id : ''), selected = ref([]), editing = ref(null), editorOpen = ref(false)
const movingId = computed(() => job.value?.move_session_id || route.query.move_id || '')
const busy = ref(false), error = ref(''), loading = ref(false), uploadStatus = ref('')
const confirmedCount = computed(() => job.value?.item_ids?.length || 0)
const pending = computed(() => ['queued', 'processing'].includes(job.value?.status))
const statusLabels = { queued: '等待识别', processing: '正在识别', ready: '待确认', confirmed: '已入库', failed: '未完成' }
let sequence = 0, poll = null, alive = true, createKey = crypto.randomUUID(), confirmKey = crypto.randomUUID()

function updateJob(data) {
  const same = job.value?.id === data.id
  const before = new Set(same ? job.value.candidates.map(c => c.id) : [])
  const checked = new Set(same ? selected.value : [])
  job.value = data
  selected.value = data.candidates.filter(c => checked.has(c.id) || !before.has(c.id)).map(c => c.id)
}
async function loadJob(id) {
  clearTimeout(poll)
  const current = ++sequence
  loading.value = !job.value
  try {
    const data = await request(`/registration-jobs/${id}`)
    if (!alive || current !== sequence) return
    updateJob(data)
    if (['queued', 'processing'].includes(data.status)) poll = setTimeout(() => loadJob(id), 1500)
  } catch (e) { if (alive && current === sequence) error.value = e.message }
  finally { if (current === sequence) loading.value = false }
}
async function loadRecent() { recent.value = (await request('/registration-jobs?limit=8')).results }
function resetCreateKey() { createKey = crypto.randomUUID() }
function removePhoto(id) { photos.value = photos.value.filter(p => p.id !== id); resetCreateKey() }
function manualFallback() { resetCreateKey(); create('manual', job.value.photos) }
watch(() => route.params.jobId, id => {
  clearTimeout(poll); sequence++; job.value = null; selected.value = []; error.value = ''
  if (id) loadJob(id)
  else { photos.value = []; createKey = crypto.randomUUID(); if (alive) loadRecent().catch(e => { error.value = e.message }) }
}, { immediate: true })

async function uploadFiles(event) {
  const files = [...event.target.files]
  event.target.value = ''
  if (!files.length) return
  error.value = ''
  if (files.length + photos.value.length > 8) { error.value = '一次最多选择 8 张照片。'; return }
  if (files.some(f => f.size > capabilities.value.max_photo_bytes || !f.size)) { error.value = '照片为空或超过上传限制，请压缩后再试。'; return }
  busy.value = true
  const token = session.token
  try {
    for (let index = 0; index < files.length; index++) {
      if (!alive || session.token !== token) return
      uploadStatus.value = `正在上传 ${index + 1}/${files.length}…`
      const form = new FormData(); form.append('file', files[index])
      const uploaded = await request('/photos', { method: 'POST', body: form })
      if (!alive || session.token !== token) return
      photos.value.push(uploaded)
    }
    createKey = crypto.randomUUID()
  } catch (e) { if (alive) error.value = e.message }
  finally { busy.value = false; uploadStatus.value = '' }
}
async function create(mode, existingPhotos = null) {
  busy.value = true; error.value = ''
  try {
    const data = await request('/registration-jobs', { method: 'POST', body: {
      idempotency_key: createKey, photo_ids: (existingPhotos || photos.value).map(p => p.id),
      current_space_id: existingPhotos ? job.value.current_space_id : locationId.value || null, mode, move_session_id: movingId.value || null,
    } })
    await router.push({ path: `/registration/${data.id}`, query: movingId.value ? { move_id: movingId.value, target_space_id: locationId.value } : {} })
    await loadRecent()
  } catch (e) { error.value = e.message }
  finally { busy.value = false }
}
function edit(candidate = null) { editing.value = candidate; editorOpen.value = true }
function candidateSaved(data) { updateJob(data); confirmKey = crypto.randomUUID() }
async function remove(candidate) {
  busy.value = true; error.value = ''
  try { candidateSaved(await request(`/registration-jobs/${job.value.id}/candidates/${candidate.id}?expected_version=${job.value.version}`, { method: 'DELETE' })) }
  catch (e) { error.value = e.message }
  finally { busy.value = false }
}
async function merge() {
  busy.value = true; error.value = ''
  try { candidateSaved(await request(`/registration-jobs/${job.value.id}/merge`, { method: 'POST', body: {
    expected_version: job.value.version, keep_id: selected.value[0], source_ids: selected.value.slice(1),
  } })) }
  catch (e) { error.value = e.message }
  finally { busy.value = false }
}
async function confirm() {
  if (movingId.value) {
    busy.value = true; error.value = ''
    try {
      await request(`/moves/${movingId.value}/observations`, { method: 'POST', body: { idempotency_key: confirmKey,
        registration_job_id: job.value.id, expected_job_version: job.value.version, candidate_ids: selected.value,
        target_space_id: job.value.current_space_id || locationId.value || null } })
      await router.push(`/moves/${movingId.value}`)
    } catch (e) { error.value = e.message } finally { busy.value = false }
    return
  }
    const unplaced=job.value.candidates.filter(c=>selected.value.includes(c.id)&&!c.fields.current_space_id).length
    if(unplaced&&!window.confirm('有 '+unplaced+' 件物品暂不指定位置，入库后暂时无法在地图中定位。是否继续？'))return
    busy.value = true; error.value = ''
    try {
      await request(`/registration-jobs/${job.value.id}/confirm`, { method: 'POST', body: {
      idempotency_key: confirmKey, expected_version: job.value.version, candidate_ids: selected.value,
    } })
    await loadJob(job.value.id)
  } catch (e) { error.value = e.message; if (job.value) await loadJob(job.value.id) }
  finally { busy.value = false }
}
function photoFor(candidate) { return job.value.photos.find(p => p.id === candidate.photo_id) }
onMounted(async () => {
  try { const [cap, tree] = await Promise.all([request('/registration-capabilities'), request('/spaces/tree')]); capabilities.value = cap; spaces.value = flattenSpaces(tree) }
  catch (e) { error.value = e.message }
})
onUnmounted(() => { alive = false; sequence++; clearTimeout(poll) })
</script>

<template>
  <section class="registration-page"><p v-if="movingId" class="success-message">搬家核验模式：这些候选只用于比对旧清单，不会重复登记物品。<RouterLink :to="`/moves/${movingId}`">返回搬家任务</RouterLink></p>
    <div class="page-heading"><div><span class="eyebrow">A LITTLE PICTURE, A CLEARER HOME</span><h1>拍照登记<span class="heading-dot">.</span></h1><p>拍下收纳角落，再为每件物品圈出一个小头像。</p></div><RouterLink v-if="job" class="button secondary" :to="{ path: '/registration', query: movingId ? { move_id: movingId, target_space_id: locationId } : {} }"><Plus :size="17" />新建登记</RouterLink></div>
    <ol class="registration-steps" aria-label="登记进度"><li :class="{ active: !job }"><span>1</span>上传照片</li><li :class="{ active: job && job.status !== 'confirmed' }"><span>2</span>整理候选</li><li :class="{ active: job?.status === 'confirmed' }"><span>3</span>确认入库</li></ol>
    <p v-if="error" class="error-message" role="alert">{{ error }}<button v-if="job" class="text-button" @click="loadJob(job.id)">刷新任务</button></p>
    <div v-if="loading" class="loading-state" role="status"><span class="spinner"></span>正在读取登记任务…</div>
    <template v-else-if="!job && !route.params.jobId">
      <div class="photo-upload-panel"><div class="upload-icon"><Camera :size="35" :stroke-width="1.3" /></div><h2>给物品拍张照</h2><p>可以从不同角度拍摄同一堆物品，再手动合并重复候选。<br />支持 JPEG、PNG、WebP，每张最多 {{ Math.round(capabilities.max_photo_bytes / 1048576) }} MB，一次最多 8 张。</p><div class="upload-actions"><label class="button primary upload-button"><Upload :size="17" />选择照片<input type="file" multiple accept="image/jpeg,image/png,image/webp" aria-label="选择上传照片" :disabled="busy" @change="uploadFiles" /></label><label class="button secondary upload-button"><Camera :size="17" />手机拍照<input type="file" accept="image/jpeg,image/png,image/webp" capture="environment" aria-label="手机拍照上传" :disabled="busy" @change="uploadFiles" /></label></div><p v-if="uploadStatus" role="status">{{ uploadStatus }}</p></div>
      <div v-if="photos.length" class="uploaded-photos"><div v-for="(photo, index) in photos" :key="photo.id" class="uploaded-photo"><ProtectedImage :src="photo.url" :alt="`已上传照片 ${index + 1}`" /><span>照片 {{ index + 1 }}</span><button class="icon-button" :disabled="busy" :aria-label="`移除照片 ${index + 1}`" @click="removePhoto(photo.id)"><X :size="15" /></button></div></div>
      <div v-if="photos.length" class="registration-start"><label>这组物品的放置位置<select v-model="locationId" :disabled="busy" @change="resetCreateKey"><option value="">暂不指定</option><option v-for="space in spaces" :key="space.id" :value="space.id">{{ space.location_path }}</option></select></label><div class="registration-start-actions"><button class="button primary" :disabled="busy" @click="create('manual')"><Crop :size="17" />开始手动框选</button><button class="button secondary" :disabled="busy || !capabilities.ai_available" @click="create('ai')"><Sparkles :size="17" />AI 识别候选</button></div><p class="field-hint">{{ capabilities.ai_available ? '选择 AI 识别时，这组照片会发送给已配置的识图服务；所有候选仍需你确认。' : '识图服务尚未配置，可先手动框选。手动模式不会把照片发送给外部模型。' }}</p></div>
      <section v-if="recent.length" class="recent-jobs"><div class="section-heading"><h2>最近登记</h2><span class="muted">可继续之前的任务</span></div><RouterLink v-for="row in recent" :key="row.id" :to="`/registration/${row.id}`"><span class="job-list-icon"><Camera :size="18" /></span><div><strong>{{ row.photo_count }} 张照片 · {{ row.candidate_count }} 个候选</strong><small>{{ formatTime(row.created_at) }}</small></div><span class="pill">{{ statusLabels[row.status] || row.status }}</span><ArrowRight :size="16" /></RouterLink></section>
    </template>
    <template v-else-if="job">
      <div v-if="job.status === 'confirmed'" class="registration-done"><CheckCircle2 :size="52" :stroke-width="1.3" /><h2>{{ confirmedCount }} 件物品已入库</h2><p>头像、放置位置和照片证据已保存。现在可以从物品清单找到它们。</p><RouterLink class="button primary" to="/items">查看物品清单<ArrowRight :size="17" /></RouterLink></div>
      <template v-else>
        <div class="job-info"><span class="pill">{{ job.mode === 'manual' ? '手动框选' : 'AI 辅助' }}</span><span>{{ job.photos.length }} 张照片</span><span>{{ statusLabels[job.status] }}</span><button class="text-button" :disabled="busy" @click="loadJob(job.id)"><RefreshCw :size="14" />刷新</button></div>
        <div class="job-photos"><div v-for="(photo, index) in job.photos" :key="photo.id"><ProtectedImage :src="photo.url" :alt="`来源照片 ${index + 1}`" /><small>照片 {{ index + 1 }}</small></div></div>
        <div v-if="pending" class="loading-state" role="status"><span class="spinner"></span>正在识别照片，候选会自动出现在这里。你可以稍后从最近登记返回。</div>
        <div v-else-if="job.status === 'failed'" class="empty-state"><h2>识别暂未完成</h2><p>{{ job.error }}</p><button class="button primary" :disabled="busy" @click="manualFallback">使用这些照片手动框选</button></div>
        <template v-else-if="job.status === 'ready'">
          <div class="candidate-toolbar"><div><h2>待确认物品 <span>{{ job.candidates.length }}</span></h2><p>可以修改名称和框选范围；同一物品的多角度候选请先合并。</p></div><button class="button secondary" :disabled="busy" @click="edit()"><Plus :size="17" />框选物品</button></div>
          <div v-if="!job.candidates.length" class="empty-state candidate-empty"><Crop :size="36" :stroke-width="1.2" /><h2>从照片里圈出第一件物品</h2><p>点击“框选物品”，拖动选择头像范围，再填写物品信息。</p><button class="button primary" @click="edit()">框选第一件物品</button></div>
          <div v-else class="candidate-grid"><article v-for="candidate in job.candidates" :key="candidate.id" class="candidate-card"><div class="candidate-preview"><CroppedPreview :photo="photoFor(candidate)" :bbox="candidate.bbox" :alt="candidate.fields.name" /><label class="candidate-checkbox"><input v-model="selected" type="checkbox" :value="candidate.id" :disabled="busy" :aria-label="`选择候选 ${candidate.fields.name}`" /></label><span class="pill">{{ candidate.source === 'vision' ? 'AI 建议' : '手动标注' }}</span></div><div class="candidate-card-body"><h3>{{ candidate.fields.name }}</h3><p>{{ candidate.fields.category || '未分类' }}<span v-if="candidate.fields.shape"> · {{ candidate.fields.shape }}</span></p><small>{{ candidate.fields.quantity }} {{ candidate.fields.unit }}<span v-if="candidate.regions.length > 1"> · 已合并 {{ candidate.regions.length }} 个角度</span></small><div class="candidate-card-actions"><button class="text-button" :disabled="busy" :aria-label="`编辑候选 ${candidate.fields.name}`" @click="edit(candidate)"><Pencil :size="14" />编辑</button><button class="icon-button danger-hover" :disabled="busy" :aria-label="`移除候选 ${candidate.fields.name}`" @click="remove(candidate)"><Trash2 :size="15" /></button></div></div></article></div>
          <div v-if="job.candidates.length" class="confirmation-bar"><span>已选择 <strong>{{ selected.length }}</strong> 个候选</span><div><button class="button secondary" :disabled="busy || selected.length < 2" @click="merge"><Layers :size="16" />合并为同一物品</button><button class="button primary" :disabled="busy || !selected.length" @click="confirm"><Check :size="17" />{{ busy ? '处理中…' : (movingId ? `提交搬家核验 ${selected.length} 件` : `确认入库 ${selected.length} 件`) }}</button></div></div>
        </template>
      </template>
      <CandidateEditor v-if="editorOpen" :job="job" :candidate="editing" :spaces="spaces" @close="editorOpen = false" @saved="candidateSaved" />
    </template>
  </section>
</template>
