<script setup>
import { onUnmounted, ref, watch } from 'vue'
import { ImageOff } from 'lucide-vue-next'
import { imageBlob, privateMedia } from '../lib/api.js'

const props = defineProps({ src: { type: String, default: '' }, alt: { type: String, default: '' } })
const url = ref('')
const failed = ref(false)
let ownUrl = ''
let sequence = 0
watch(() => props.src, async src => {
  const current = ++sequence
  if (ownUrl) URL.revokeObjectURL(ownUrl)
  ownUrl = ''; url.value = ''; failed.value = false
  if (!src) return
  if (!privateMedia(src)) { url.value = src; return }
  try {
    const blob = await imageBlob(src)
    if (current !== sequence) return
    ownUrl = URL.createObjectURL(blob)
    url.value = ownUrl
  } catch { if (current === sequence) failed.value = true }
}, { immediate: true })
onUnmounted(() => { sequence++; if (ownUrl) URL.revokeObjectURL(ownUrl) })
</script>

<template><div class="protected-image"><img v-if="url && !failed" :src="url" :alt="alt" @error="failed = true" /><span v-else-if="failed" class="media-fallback" :aria-label="`${alt}：图片不可用`"><ImageOff :size="24" /></span><span v-else class="media-fallback" aria-label="正在读取照片"><span class="spinner"></span></span></div></template>
