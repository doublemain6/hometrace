<script setup>
defineProps({ active: String })
const entries = [['items', '物品', '◈'], ['spaces', '空间', '⌂'], ['map', '地图', '▧'], ['moves', '搬家', '⇄'], ['registration', '拍照登记', '＋']]
function open(key) { uni.reLaunch({ url: '/pages/' + key + '/index' }) }
</script>
<template>
  <view class="bottom-nav">
    <view v-for="[key, label, icon] in entries" :key="key" :class="['nav-entry', { active: active === key }]" @click="active !== key && open(key)">
      <text class="nav-symbol">{{ icon }}</text><text>{{ label }}</text>
    </view>
  </view>
</template>
