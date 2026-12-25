<script setup>
import { computed, reactive, ref } from 'vue'
import { onLoad, onShow } from '@dcloudio/uni-app'
import CropEditor from '../../components/CropEditor.vue'
import ItemForm from '../../components/ItemForm.vue'
import { flattenSpaces, formFrom, itemPayload, validateBox } from '../../lib/policies.js'
import { notify, request, requireSession } from '../../lib/client.js'

const jobId = ref(''), candidateId = ref(''), job = ref(null), photoIndex = ref(0), box = ref([0, 0, 100, 100]), form = reactive(formFrom()), spaces = ref([]), busy = ref(false), ready = ref(false), conflict = ref(false)
const photo = computed(() => job.value?.photos[photoIndex.value])
onLoad(options => { jobId.value = options.jobId || ''; candidateId.value = options.id || '' })
onShow(() => { if (requireSession() && !ready.value) load() })
async function load() {
  ready.value = false
  try {
    const [data, tree] = await Promise.all([request('/registration-jobs/' + jobId.value), request('/spaces/tree')])
    if (data.status !== 'ready') throw new Error('该任务已不可编辑，请返回登记任务查看')
    job.value = data; spaces.value = flattenSpaces(tree)
    const candidate = data.candidates.find(c => c.id === candidateId.value)
    if (candidateId.value && !candidate) throw new Error('候选已移除，请返回登记任务')
    Object.assign(form, formFrom(candidate?.fields || { current_space_id: data.current_space_id }))
    photoIndex.value = candidate ? Math.max(0, data.photos.findIndex(p => p.id === candidate.photo_id)) : 0
    box.value = candidate ? candidate.bbox.map(v => Math.round(v * 10000) / 100) : [0, 0, 100, 100]
    conflict.value = false; ready.value = true
  } catch (e) { notify(e) }
}
function selectPhoto(event) { photoIndex.value = Number(event.detail.value); box.value = [0, 0, 100, 100] }
async function save() {
  if (busy.value || !ready.value || conflict.value) return
  busy.value = true
  try {
    const body = { ...itemPayload(form), photo_id: photo.value.id, bbox: validateBox(box.value), expected_version: job.value.version }
    await request('/registration-jobs/' + jobId.value + '/candidates' + (candidateId.value ? '/' + candidateId.value : ''), { method: candidateId.value ? 'PUT' : 'POST', body })
    uni.navigateBack({ fail: () => uni.reLaunch({ url: '/pages/registration/index?id=' + jobId.value }) })
  } catch (e) { if (e.status === 409) conflict.value = true; notify(e) } finally { busy.value = false }
}
function back() { uni.navigateBack({ fail: () => uni.reLaunch({ url: '/pages/registration/index?id=' + jobId.value }) }) }
</script>
<template>
  <view class="page">
    <text class="eyebrow">CAPTURE / 照片候选</text><text class="page-title">先确认，再收好</text>
    <view v-if="!ready" class="empty">正在读取照片…<button class="text-button" @click="load">重新读取</button></view>
    <view v-else class="card">
      <view class="field"><text class="field-label">来源照片</text><picker :range="job.photos.map((_, index) => '照片 ' + (index + 1))" :value="photoIndex" @change="selectPhoto"><view class="picker-value">照片 {{ photoIndex + 1 }} ⌄</view></picker></view>
      <CropEditor v-model="box" :photo="photo" />
      <ItemForm :form="form" :spaces="spaces" />
      <view v-if="conflict" class="notice">任务已变化，请重新读取后核对。<button class="text-button" @click="load">重新读取候选</button></view>
      <button class="primary" :disabled="busy || conflict" :loading="busy" @click="save">保存候选，暂不入库</button>
      <text class="muted small centered">保存后返回任务，统一检查并确认入库。</text>
    </view>
    <button class="secondary" :disabled="busy" @click="back">返回登记任务</button>
  </view>
</template>
