<script setup>
import { onUnmounted, ref, watch } from 'vue'
import { mediaPath, session } from '../lib/client.js'
const props = defineProps({ src: String, mode: { type: String, default: 'aspectFill' } })
const local = ref(''), failed = ref(false)
let sequence = 0
watch(() => [props.src, session.epoch], async () => {
  const current = ++sequence
  local.value = ''; failed.value = false
  if (!props.src || !session.token) return
  try { const path = await mediaPath(props.src); if (current === sequence) local.value = path }
  catch { if (current === sequence) failed.value = true }
}, { immediate: true })
onUnmounted(() => sequence++)
</script>
<template>
  <view class="photo-image">
    <image v-if="local" :src="local" :mode="mode" class="full-image" @error="failed = true; local = ''" />
    <view v-else class="image-placeholder"><text>{{ failed ? '图片暂不可用' : '寻家' }}</text></view>
  </view>
</template>
