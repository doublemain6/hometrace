<script setup>
import { computed } from 'vue'
const props = defineProps({ modelValue: String, spaces: { type: Array, default: () => [] }, label: { type: String, default: '放置位置' }, emptyLabel: { type: String, default: '暂不指定位置' }, required: Boolean })
const emit = defineEmits(['update:modelValue'])
const options = computed(() => props.required ? props.spaces : [{ id: '', location_path: props.emptyLabel }, ...props.spaces])
const index = computed(() => Math.max(0, options.value.findIndex(s => s.id === props.modelValue)))
</script>
<template>
  <view class="field"><text class="field-label">{{ label }}</text>
    <picker :range="options" range-key="location_path" :value="index" @change="emit('update:modelValue', options[Number($event.detail.value)].id)">
      <view class="picker-value">{{ options[index]?.location_path || options[index]?.name || '请选择位置' }} <text class="muted">⌄</text></view>
    </picker>
  </view>
</template>
