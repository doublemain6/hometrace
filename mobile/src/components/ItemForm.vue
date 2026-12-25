<script setup>
import { colors } from '../lib/policies.js'
import SpacePicker from './SpacePicker.vue'
const props = defineProps({ form: Object, spaces: Array })
function toggle(value) {
  const selected = props.form.colors
  props.form.colors = selected.includes(value) ? selected.filter(c => c !== value) : [...selected, value]
}
</script>
<template>
  <view class="field"><text class="field-label">物品名称 *</text><input v-model="form.name" placeholder="例如：黑色转接头" maxlength="200" /></view>
  <view class="field"><text class="field-label">类别</text><input v-model="form.category" placeholder="例如：数码配件" maxlength="100" /></view>
  <view class="field"><text class="field-label">颜色（可多选）</text><view class="chips">
    <button v-for="[value, label, hex] in colors" :key="value" :class="['chip', { chosen: form.colors.includes(value) }]" @click="toggle(value)"><text class="color-dot" :style="{ background: hex }" />{{ label }}</button>
  </view></view>
  <view class="field"><text class="field-label">形状</text><input v-model="form.shape" placeholder="例如：细长、圆形、方形" maxlength="100" /></view>
  <view class="form-row"><view class="field"><text class="field-label">数量 *</text><input v-model="form.quantity" type="number" placeholder="数量" /></view>
    <view class="field"><text class="field-label">单位</text><input v-model="form.unit" placeholder="个" maxlength="50" /></view></view>
  <SpacePicker v-model="form.current_space_id" :spaces="spaces" />
  <view class="field"><text class="field-label">标签</text><input v-model="form.tags" placeholder="用逗号分隔，例如：办公，常用" maxlength="1000" /></view>
  <view class="field"><text class="field-label">备注</text><textarea v-model="form.description" placeholder="补充外观或用途，方便以后寻找" maxlength="1000" /></view>
</template>
