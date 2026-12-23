<script setup>
import { onMounted, onUnmounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'

const route = useRoute()
const router = useRouter()
function expired() {
  if (route.path !== '/login') router.replace({ path: '/login', query: { next: route.fullPath } })
}
onMounted(() => window.addEventListener('hometrace:unauthorized', expired))
onUnmounted(() => window.removeEventListener('hometrace:unauthorized', expired))
</script>

<template><RouterView /></template>
