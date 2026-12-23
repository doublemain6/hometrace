<script setup>
import { Box, DoorOpen, House, Library, Table2 } from 'lucide-vue-next'

defineProps({ nodes: { type: Array, required: true }, selectedId: { type: String, default: '' } })
defineEmits(['select'])
const icons = { home: House, room: DoorOpen, furniture: Table2, container: Box, drawer: Library, shelf: Library }
</script>

<template>
  <ul class="space-tree"><li v-for="node in nodes" :key="node.id"><button :class="{ selected: selectedId === node.id }" :aria-label="`选择空间 ${node.location_path}`" :aria-current="selectedId === node.id ? 'true' : undefined" @click="$emit('select', node.id)"><component :is="icons[node.kind] || Box" :size="17" /><span>{{ node.name }}</span><small>{{ node.item_count }}</small></button><SpaceTree v-if="node.children?.length" :nodes="node.children" :selected-id="selectedId" @select="$emit('select', $event)" /></li></ul>
</template>
