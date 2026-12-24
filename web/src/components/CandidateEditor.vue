<script setup>
import { computed, nextTick, onMounted, reactive, ref } from 'vue'
import { Check, Crop, X } from 'lucide-vue-next'
import CropSelector from './CropSelector.vue'
import { colors, request } from '../lib/api.js'

const props = defineProps({ job: { type: Object, required: true }, candidate: { type: Object, default: null }, spaces: { type: Array, required: true } })
const emit = defineEmits(['close', 'saved'])
const dialog = ref(null), busy = ref(false), error = ref('')
const fields = props.candidate?.fields || {}
const form = reactive({ name: fields.name || '', category: fields.category || '', colors: [...(fields.colors || [])], shape: fields.shape || '',
  quantity: fields.quantity || 1, unit: fields.unit || '个', tags: (fields.tags || []).join('，'),
  description: fields.description || '', current_space_id: fields.current_space_id || props.job.current_space_id || '' })
const photoId = ref(props.candidate?.photo_id || props.job.photos[0].id)
const bbox = ref(props.candidate ? [...props.candidate.bbox] : [0, 0, 1, 1])
const photo = computed(() => props.job.photos.find(p => p.id === photoId.value))
onMounted(async () => { await nextTick(); dialog.value.showModal() })
function close() { if (!busy.value) { dialog.value.close(); emit('close') } }
async function save() {
  busy.value = true; error.value = ''
  const body = { ...form, photo_id: photoId.value, bbox: bbox.value, expected_version: props.job.version,
    category: form.category || null, shape: form.shape || null, description: form.description || null,
    current_space_id: form.current_space_id || null, tags: form.tags.split(/[,，]/).map(v => v.trim()).filter(Boolean) }
  try {
    const path = `/registration-jobs/${props.job.id}/candidates${props.candidate ? '/' + props.candidate.id : ''}`
    const updated = await request(path, { method: props.candidate ? 'PUT' : 'POST', body })
    emit('saved', updated); dialog.value.close(); emit('close')
  } catch (e) { error.value = e.message }
  finally { busy.value = false }
}
</script>

<template>
  <dialog ref="dialog" class="editor-dialog candidate-dialog" aria-labelledby="candidate-editor-title" @cancel.prevent="close"><header class="dialog-header"><div class="dialog-title"><span class="dialog-icon"><Crop :size="21" /></span><div><h2 id="candidate-editor-title">{{ candidate ? '编辑候选物品' : '框选一件物品' }}</h2><p>保存为待确认候选，最后确认时才会入库。</p></div></div><button class="icon-button" :disabled="busy" aria-label="关闭候选窗口" @click="close"><X :size="20" /></button></header><form @submit.prevent="save"><div class="candidate-editor-columns"><div class="candidate-photo-panel"><label>来源照片<select v-model="photoId" @change="bbox = [0, 0, 1, 1]"><option v-for="(p, index) in job.photos" :key="p.id" :value="p.id">照片 {{ index + 1 }}</option></select></label><CropSelector v-if="photo" :key="photo.id" v-model="bbox" :photo="photo" /></div><div class="dialog-fields candidate-fields"><label>物品名称 <span class="required">*</span><input v-model="form.name" autofocus maxlength="200" required placeholder="为框选的物品起个名字" /></label><div class="form-grid"><label>类别<input v-model="form.category" maxlength="100" /></label><label>形状<input v-model="form.shape" maxlength="100" /></label></div><fieldset class="color-field"><legend>颜色</legend><div class="color-options"><label v-for="color in colors" :key="color.value" class="color-choice" :class="{ checked: form.colors.includes(color.value) }"><input v-model="form.colors" type="checkbox" :value="color.value" /><span class="color-dot" :style="{ backgroundColor: color.hex }"></span>{{ color.label }}</label></div></fieldset><div class="form-grid"><label>数量<input v-model.number="form.quantity" type="number" min="1" max="2147483647" required /></label><label>单位<input v-model="form.unit" maxlength="50" required /></label></div><label>放置位置<select v-model="form.current_space_id"><option value="">暂不指定</option><option v-for="space in spaces" :key="space.id" :value="space.id">{{ space.location_path }}</option></select></label><label>标签<input v-model="form.tags" placeholder="用逗号分隔" /></label><label>备注<textarea v-model="form.description" maxlength="1000" rows="2"></textarea></label><p v-if="error" role="alert" class="error-message">{{ error }}</p></div></div><footer class="dialog-footer"><button class="button secondary" type="button" :disabled="busy" @click="close">取消</button><button class="button primary" type="submit" :disabled="busy"><Check :size="17" />{{ busy ? '保存中…' : '保存候选' }}</button></footer></form></dialog>
</template>
