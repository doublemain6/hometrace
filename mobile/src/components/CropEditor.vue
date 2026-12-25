<script setup>
import { computed } from 'vue'
import PhotoImage from './PhotoImage.vue'
import { validateBox } from '../lib/policies.js'
const props = defineProps({ photo: Object, modelValue: Array })
const emit = defineEmits(['update:modelValue'])
const names = ['左边界 %', '上边界 %', '右边界 %', '下边界 %']
function change(index, value) { const next = [...props.modelValue]; next[index] = value; emit('update:modelValue', next) }
const overlay = computed(() => {
  try {
    const [l, t, r, b] = validateBox(props.modelValue)
    return { left: l * 100 + '%', top: t * 100 + '%', width: (r - l) * 100 + '%', height: (b - t) * 100 + '%' }
  } catch { return { display: 'none' } }
})
</script>
<template>
  <view v-if="photo" class="field">
    <text class="field-label">调整头像范围</text>
    <view class="crop-frame" :style="{ paddingTop: (photo.height / photo.width * 100) + '%' }">
      <PhotoImage :src="photo.url" mode="scaleToFill" /><view class="crop-outline" :style="overlay" />
    </view>
    <text class="muted small">拖动滑块或输入百分比，让绿色边框围住这一件物品。</text>
    <view v-for="(label, index) in names" :key="label" class="crop-control">
      <text>{{ label }}</text><slider :value="Number(modelValue[index]) || 0" min="0" max="100" activeColor="#56725c" @changing="change(index, $event.detail.value)" @change="change(index, $event.detail.value)" />
      <input :value="modelValue[index]" type="digit" :placeholder="label" @input="change(index, $event.detail.value)" />
    </view>
  </view>
</template>
