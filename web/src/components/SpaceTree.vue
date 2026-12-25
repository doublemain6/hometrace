<script setup>
import { Box, DoorOpen, House, Library, Plus, Table2 } from 'lucide-vue-next'

defineProps({ nodes: { type: Array, required: true }, selectedId: { type: String, default: '' } })
defineEmits(['select', 'create-child'])
const icons = { home: House, room: DoorOpen, furniture: Table2, container: Box, drawer: Library, shelf: Library }
</script>

<template>
  <ul class="space-tree">
    <li v-for="node in nodes" :key="node.id">
      <div class="space-tree-row">
        <button class="space-tree-select" :class="{ selected: selectedId === node.id }" :aria-label="`选择空间 ${node.location_path}`" :aria-current="selectedId === node.id ? 'true' : undefined" @click="$emit('select', node.id)"><component :is="icons[node.kind] || Box" :size="17" /><span>{{ node.name }}</span><small>{{ node.item_count }}</small></button>
        <button class="space-tree-add" :aria-label="`在「${node.location_path}」添加下级`" title="添加下级位置" @click="$emit('create-child', node.id)"><Plus :size="16" /></button>
      </div>
      <SpaceTree v-if="node.children?.length" :nodes="node.children" :selected-id="selectedId" @select="$emit('select', $event)" @create-child="$emit('create-child', $event)" />
    </li>
  </ul>
</template>
