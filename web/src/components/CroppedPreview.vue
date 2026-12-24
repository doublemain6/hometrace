<script setup>
import { computed, onUnmounted, ref, watch } from 'vue'
import { imageBlob } from '../lib/api.js'

const props = defineProps({ photo: { type: Object, required: true }, bbox: { type: Array, required: true }, alt: { type: String, default: '框选物品' } })
const url = ref('')
const clipId = 'crop-' + crypto.randomUUID()
let owned = '', sequence = 0
const rectangle = computed(() => ({ x: props.bbox[0] * props.photo.width, y: props.bbox[1] * props.photo.height,
  width: (props.bbox[2] - props.bbox[0]) * props.photo.width, height: (props.bbox[3] - props.bbox[1]) * props.photo.height }))
const viewBox = computed(() => {
  const [l, t, r, b] = props.bbox
  return [l * props.photo.width, t * props.photo.height, (r - l) * props.photo.width, (b - t) * props.photo.height].join(' ')
})
watch(() => props.photo.id, async () => {
  const current = ++sequence
  if (owned) URL.revokeObjectURL(owned)
  owned = ''; url.value = ''
  try { const blob = await imageBlob(props.photo.url); if (current !== sequence) return
    owned = URL.createObjectURL(blob); url.value = owned }
  catch { /* 原图加载失败时保留中性占位，不显示其他家庭的图片。 */ }
}, { immediate: true })
onUnmounted(() => { sequence++; if (owned) URL.revokeObjectURL(owned) })
</script>

<template><div class="cropped-preview"><svg v-if="url" :viewBox="viewBox" preserveAspectRatio="xMidYMid meet" role="img" :aria-label="alt"><defs><clipPath :id="clipId" clipPathUnits="userSpaceOnUse"><rect v-bind="rectangle" /></clipPath></defs><g :clip-path="`url(#${clipId})`"><image :href="url" :width="photo.width" :height="photo.height" /></g></svg><span v-else class="spinner" aria-label="正在读取头像预览"></span></div></template>
