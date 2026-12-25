<script setup>
import { computed, ref } from 'vue'
import { onHide, onLoad, onShow, onUnload } from '@dcloudio/uni-app'
import PageHead from '../../components/PageHead.vue'
import MobileNav from '../../components/MobileNav.vue'
import PhotoImage from '../../components/PhotoImage.vue'
import SpacePicker from '../../components/SpacePicker.vue'
import { flattenSpaces, formatTime } from '../../lib/policies.js'
import { confirmAction, go, home, keyFor, notify, request, requireSession, session, uploadPhoto } from '../../lib/client.js'

const capabilities = ref({ ai_available: false, max_photos: 8, max_photo_bytes: 10485760 }), spaces = ref([]), photos = ref([]), recent = ref([])
const job = ref(null), jobId = ref(''), locationId = ref(''), selected = ref([]), busy = ref(false), loading = ref(false), uploadStatus = ref('')
const labels = { queued: '等待识别', processing: '正在识别', ready: '待确认', confirmed: '已入库', failed: '未完成' }
const pending = computed(() => ['queued', 'processing'].includes(job.value?.status))
const moveId = ref('')
const movingId = computed(() => job.value?.move_session_id || moveId.value)
let visible = false, timer = null, sequence = 0
onLoad(options => { jobId.value = options.id || ''; moveId.value = options.moveId || ''; locationId.value = options.targetSpaceId || '' })
onShow(async () => {
  visible = true
  if (!requireSession()) return
  loading.value = true
  try {
    const [caps, tree] = await Promise.all([request('/registration-capabilities'), request('/spaces/tree')])
    if (!visible) return
    capabilities.value = caps; spaces.value = flattenSpaces(tree)
    if (jobId.value) await loadJob()
    else recent.value = (await request('/registration-jobs?limit=10')).results
  } catch (e) { notify(e) } finally { loading.value = false }
})
function stop() { visible = false; sequence++; clearTimeout(timer) }
onHide(stop); onUnload(stop)
function update(data) {
  const oldIds = new Set(job.value?.id === data.id ? job.value.candidates.map(c => c.id) : [])
  const chosen = new Set(selected.value)
  job.value = data; jobId.value = data.id
  selected.value = data.candidates.filter(c => chosen.has(c.id) || !oldIds.has(c.id)).map(c => c.id)
}
async function loadJob() {
  clearTimeout(timer)
  const current = ++sequence
  const data = await request('/registration-jobs/' + jobId.value)
  if (!visible || current !== sequence) return
  update(data)
  if (['queued', 'processing'].includes(data.status)) timer = setTimeout(() => loadJob().catch(notify), 1500)
}
async function choose(source) {
  if (busy.value || photos.value.length >= 8) return
  const epoch = session.epoch
  const result = await new Promise(resolve => uni.chooseImage({ count: source === 'camera' ? 1 : 8 - photos.value.length,
    sizeType: ['compressed'], sourceType: [source], success: resolve,
    fail: error => { if (!/cancel/i.test(error.errMsg || '')) notify(new Error('无法选择照片，请检查相机或相册权限')); resolve(null) },
  }))
  if (!result || epoch !== session.epoch) return
  if (photos.value.length + result.tempFilePaths.length > 8) return notify(new Error('每组最多 8 张照片'))
  if (result.tempFiles?.some(file => file.size > capabilities.value.max_photo_bytes)) return notify(new Error('照片超过上传限制，请压缩后再试'))
  busy.value = true
  try {
    for (let index = 0; index < result.tempFilePaths.length; index++) {
      if (epoch !== session.epoch) return
      uploadStatus.value = '正在上传 ' + (index + 1) + '/' + result.tempFilePaths.length
      photos.value.push(await uploadPhoto(result.tempFilePaths[index]))
    }
  } catch (e) { notify(e) } finally { busy.value = false; uploadStatus.value = '' }
}
async function create(mode, existing = false) {
  if (busy.value) return
  const source = existing ? job.value.photos : photos.value
  if (!source.length) return notify(new Error('请先拍摄或选择照片'))
  if (mode === 'ai' && !await confirmAction('将这组照片发送给已配置的 AI 服务提取物品，可能产生调用费用。是否继续？')) return
  busy.value = true
  try {
    const payload = { photo_ids: source.map(p => p.id), current_space_id: existing ? job.value.current_space_id : locationId.value || null, mode, move_session_id: movingId.value || null }
    const data = await request('/registration-jobs', { method: 'POST', body: { ...payload, idempotency_key: keyFor('registration-create', payload) } })
    update(data); await loadJob()
  } catch (e) { notify(e) } finally { busy.value = false }
}
function edit(candidate) { go('/pages/candidate/index?jobId=' + job.value.id + (candidate ? '&id=' + candidate.id : '')) }
function toggle(id) { selected.value = selected.value.includes(id) ? selected.value.filter(c => c !== id) : [...selected.value, id] }
async function changeJob(operation, body, method = 'POST') {
  if (busy.value) return
  busy.value = true
  try { update(await request('/registration-jobs/' + job.value.id + operation, { method, body })) }
  catch (e) { notify(e); if (e.status === 409) await loadJob().catch(notify) }
  finally { busy.value = false }
}
async function merge() {
  if (selected.value.length < 2) return
  const rows = job.value.candidates.filter(c => selected.value.includes(c.id))
  if (!await confirmAction('把选中的候选作为同一件物品合并？保留「' + rows[0].fields.name + '」的信息和头像范围。')) return
  await changeJob('/merge', { expected_version: job.value.version, keep_id: rows[0].id, source_ids: rows.slice(1).map(c => c.id) })
}
async function remove(candidate) {
  if (!await confirmAction('移除「' + candidate.fields.name + '」候选？它还未进入正式清单。')) return
  await changeJob('/candidates/' + candidate.id + '?expected_version=' + job.value.version, undefined, 'DELETE')
}
async function confirm() {
  if (movingId.value) {
    if (busy.value || !selected.value.length || !await confirmAction('将选中候选与旧清单核验？比对后仍需逐件确认，不会新建物品。')) return
    const payload = { registration_job_id: job.value.id, expected_job_version: job.value.version,
      candidate_ids: [...selected.value], target_space_id: job.value.current_space_id || locationId.value || null }
    busy.value = true
    try {
      await request('/moves/' + movingId.value + '/observations', { method: 'POST', body: { ...payload, idempotency_key: keyFor('moving-observe:' + movingId.value, payload) } })
      uni.redirectTo({ url: '/pages/moves/index?id=' + movingId.value })
    } catch (e) { notify(e) } finally { busy.value = false }
    return
  }
    const unplaced = job.value.candidates.filter(c => selected.value.includes(c.id) && !c.fields.current_space_id).length
    if (busy.value || !selected.value.length || !await confirmAction((unplaced ? '有 ' + unplaced + ' 件物品暂不指定位置，入库后暂时无法在地图中定位。是否继续？\n' : '') + '确认登记 ' + selected.value.length + ' 件物品？本任务随后结束，未勾选候选不会入库。')) return
  const payload = { expected_version: job.value.version, candidate_ids: [...selected.value] }
  busy.value = true
  try {
    await request('/registration-jobs/' + job.value.id + '/confirm', { method: 'POST', body: { ...payload, idempotency_key: keyFor('registration-confirm:' + job.value.id, payload) } })
    await loadJob()
  } catch (e) { notify(e); if (e.status === 409) await loadJob().catch(notify) }
  finally { busy.value = false }
}
function fresh() { uni.reLaunch({ url: '/pages/registration/index' + (movingId.value ? '?moveId=' + movingId.value + '&targetSpaceId=' + (job.value?.current_space_id || locationId.value) : '') }) }
function returnToMove() { uni.redirectTo({ url: '/pages/moves/index?id=' + movingId.value }) }
</script>
<template>
  <view class="page with-nav">
    <PageHead :title="movingId ? '搬到新家，再核对一次' : '把物品，收进记忆'" :subtitle="movingId ? '这些照片用于核验旧清单，不会重复登记物品。' : '拍下它，标出位置，下次不用翻箱倒柜。'" /><button v-if="movingId" class="text-button" @click="returnToMove">返回搬家任务 ›</button>
    <view v-if="loading && !job" class="empty">正在读取登记信息…</view>
    <template v-else-if="!job">
      <view class="card">
        <text class="section-title">01 / 拍下物品</text><text class="muted subtitle small">每组最多 8 张。可以从不同角度拍摄同一堆物品，确认时合并重复候选。</text>
        <view class="action-grid"><button class="primary" :disabled="busy || photos.length >= 8" @click="choose('camera')">拍一张</button><button class="secondary" :disabled="busy || photos.length >= 8" @click="choose('album')">从相册选择</button></view>
        <text v-if="uploadStatus" class="notice">{{ uploadStatus }}</text>
        <view class="photo-grid"><view v-for="(photo, index) in photos" :key="photo.id" class="photo-tile"><PhotoImage :src="photo.url" /><button class="remove-photo" :disabled="busy" @click="photos = photos.filter(p => p.id !== photo.id)">移除 {{ index + 1 }}</button></view></view>
        <SpacePicker v-model="locationId" :spaces="spaces" label="这组物品的默认位置" />
        <button class="primary" :disabled="busy || !photos.length" :loading="busy" @click="create('manual')">开始手动框选</button>
        <button class="secondary" :disabled="busy || !photos.length || !capabilities.ai_available" @click="create('ai')">AI 提取物品</button>
        <text v-if="!capabilities.ai_available" class="muted small">AI 识图尚未配置，可以先手动框选登记。</text>
      </view>
      <view v-if="recent.length" class="card"><text class="section-title">最近登记</text><view v-for="entry in recent" :key="entry.id" class="recent-row" @click="go('/pages/registration/index?id=' + entry.id)"><view><text>{{ labels[entry.status] }} · {{ entry.photo_count }} 张照片</text><text class="muted small block">{{ formatTime(entry.created_at) }}</text></view><text>›</text></view></view>
    </template>
    <template v-else>
      <view class="card"><view class="head-row"><text class="section-title">{{ labels[job.status] }}</text><button class="text-button" :disabled="busy" @click="fresh">新建登记</button></view>
        <text v-if="pending" class="notice">正在提取物品信息，完成后还需要你检查和确认。可以稍后从最近登记恢复。</text>
        <view v-if="job.status === 'failed'"><text class="notice">{{ job.error }}</text><button class="secondary" :disabled="busy" @click="create('manual', true)">用这些照片手动登记</button></view>
        <view v-if="job.status === 'confirmed'"><text class="success-message">已登记 {{ job.item_ids.length }} 件物品</text><text class="muted subtitle">头像、放置位置与照片证据已保存。</text><button class="primary" @click="home">查看物品清单</button></view>
        <view v-if="job.status === 'ready'"><text class="muted subtitle small">02 / 核对候选。框选、改名、调整位置后再确认，同一物品的多角度候选可以合并。</text><button class="secondary" :disabled="busy" @click="edit()">＋ 框选并添加候选</button></view>
      </view>
      <view v-if="job.status === 'ready'">
        <view v-if="!job.candidates.length" class="empty">还没有候选。点击上方按钮，从照片中框选一件物品。</view>
        <view v-for="candidate in job.candidates" :key="candidate.id" class="card candidate-card">
          <view class="head-row"><label class="candidate-check" @click="!busy && toggle(candidate.id)"><checkbox :checked="selected.includes(candidate.id)" color="#56725c" :disabled="busy" /><text class="item-name">{{ candidate.fields.name }}</text></label><text class="badge">{{ candidate.regions.length }} 个视角</text></view>
          <text class="muted small">{{ candidate.fields.category || '未分类' }} · {{ candidate.fields.quantity }} {{ candidate.fields.unit }}</text>
          <text class="small block">{{ spaces.find(s => s.id === candidate.fields.current_space_id)?.location_path || '暂未指定位置' }}</text>
          <text class="muted small block">{{ candidate.source === 'vision' ? 'AI 提取，待人工核对' : '手动框选' }}</text>
          <view class="head-row"><button class="text-button" :disabled="busy" @click="edit(candidate)">查看头像范围 / 编辑</button><button class="text-button danger-text" :disabled="busy" @click="remove(candidate)">移除</button></view>
        </view>
        <view class="card"><text class="section-title">{{ movingId ? '03 / 比对旧清单' : '03 / 确认收好' }}</text><text class="muted subtitle small">已勾选 {{ selected.length }} 件；未确认候选不会进入正式物品清单。</text><button class="secondary" :disabled="busy || selected.length < 2" @click="merge">合并为同一件物品</button><button class="primary" :disabled="busy || !selected.length" :loading="busy" @click="confirm">{{ movingId ? '提交搬家核验' : '确认入库' }}（{{ selected.length }}）</button></view>
      </view>
    </template>
    <MobileNav active="registration" />
  </view>
</template>
