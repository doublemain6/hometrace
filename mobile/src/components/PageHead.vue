<script setup>
import { go } from '../lib/client.js'
defineProps({ title: String, subtitle: String })
</script>
<template>
  <view class="page-head">
    <view class="head-row"><text class="eyebrow">HOMETRACE / 寻家</text><button class="text-button" @click="go('/pages/settings/index')">连接与账号</button></view>
    <text class="page-title">{{ title }}</text><text v-if="subtitle" class="muted subtitle">{{ subtitle }}</text>
  </view>
</template>
