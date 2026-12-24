<script setup>
import { computed, onUnmounted, ref, watch } from 'vue'
import { imageBlob } from '../lib/api.js'

const props = defineProps({ photo: { type: Object, required: true }, modelValue: { type: Array, required: true } })
const emit = defineEmits(['update:modelValue'])
const url = ref('')
const error = ref('')
const surface = ref(null)
const dragging = ref(null)
const preview = ref(null)
const box = computed(() => preview.value || props.modelValue)
const rectangleStyle = computed(() => ({ left: `${box.value[0] * 100}%`, top: `${box.value[1] * 100}%`,
  width: `${(box.value[2] - box.value[0]) * 100}%`, height: `${(box.value[3] - box.value[1]) * 100}%` }))
let currentUrl = ''
let sequence = 0
watch(() => props.photo.id, async () => {
  const current = ++sequence
  if (currentUrl) URL.revokeObjectURL(currentUrl)
  currentUrl = ''; url.value = ''; error.value = ''
  try { const blob = await imageBlob(props.photo.url); if (current !== sequence) return
    currentUrl = URL.createObjectURL(blob); url.value = currentUrl }
  catch (e) { if (current === sequence) error.value = e.message }
}, { immediate: true })
function point(event) {
  const rect = surface.value.getBoundingClientRect()
  return [Math.max(0, Math.min(1, (event.clientX - rect.left) / rect.width)), Math.max(0, Math.min(1, (event.clientY - rect.top) / rect.height))]
}
function start(event) {
  if (!url.value || event.button !== 0) return
  surface.value.setPointerCapture(event.pointerId)
  dragging.value = point(event)
  preview.value = null
}
function move(event) {
  if (!dragging.value) return
  const [x, y] = point(event), [sx, sy] = dragging.value
  preview.value = [Math.min(x, sx), Math.min(y, sy), Math.max(x, sx), Math.max(y, sy)]
}
function finish(event) {
  if (!dragging.value) return
  move(event)
  const value = preview.value
  if (value && value[2] - value[0] >= .005 && value[3] - value[1] >= .005) emit('update:modelValue', value.map(v => Number(v.toFixed(5))))
  dragging.value = null; preview.value = null
}
function numeric(index, event) {
  const values = [...props.modelValue]
  values[index] = Math.max(0, Math.min(1, Number(event.target.value) / 100))
  if (values[0] < values[2] && values[1] < values[3]) emit('update:modelValue', values)
}
onUnmounted(() => { sequence++; if (currentUrl) URL.revokeObjectURL(currentUrl) })
</script>

<template>
  <div class="crop-selector"><p class="field-hint">在照片上拖动框选物品，也可用下方数值精确调整。</p><p v-if="error" class="error-message" role="alert">{{ error }}</p><div class="crop-viewport"><div ref="surface" class="crop-surface" :style="{ aspectRatio: photo.width / photo.height }" @pointerdown.prevent="start" @pointermove="move" @pointerup="finish" @pointercancel="dragging = null; preview = null"><img v-if="url" :src="url" alt="待框选的原始照片" draggable="false" /><div v-if="url" class="crop-selection" :style="rectangleStyle"><span>头像范围</span></div></div></div><div class="crop-coordinates"><label v-for="(label, index) in ['左边界', '上边界', '右边界', '下边界']" :key="label">{{ label }} %<input type="number" :aria-label="`${label}百分比`" :value="Math.round(modelValue[index] * 100)" min="0" max="100" step="1" @change="numeric(index, $event)" /></label></div></div>
</template>
