<script setup>
import { computed, ref } from 'vue'
import SpacePicker from './SpacePicker.vue'
import { spaceLabels, suggestSpaceKind } from '../lib/spaces.js'
import { excludedSpaces } from '../lib/map-gesture.js'
import { notify, request } from '../lib/client.js'
const props=defineProps({space:Object,parentId:String,spaces:Array}),emit=defineEmits(['close','saved'])
const name=ref(props.space?.name||''),parent=ref(props.space?.parent_id||props.parentId||''),manual=ref(props.space?.kind||''),busy=ref(false)
const root=computed(()=>props.space&&!props.space.parent_id)
const choices=computed(()=>props.spaces.filter(s=>!excludedSpaces(props.spaces,props.space?.id).has(s.id)))
const kind=computed(()=>root.value?'home':manual.value||suggestSpaceKind(name.value,props.spaces.find(s=>s.id===parent.value)?.kind))
const kinds=Object.keys(spaceLabels).filter(k=>k!=='home')
async function save(){
  if(!name.value.trim()||(!root.value&&!parent.value))return notify(new Error('请填写名称并选择上级位置'))
  busy.value=true
  try{
    const body={name:name.value.trim(),kind:kind.value,parent_id:root.value?null:parent.value}
    if(props.space)body.expected_parent_id=props.space.parent_id
    await request('/spaces'+(props.space?'/'+props.space.id:''),{method:props.space?'PATCH':'POST',body})
    emit('saved',parent.value)
  }catch(e){notify(e)}finally{busy.value=false}
}
</script>
<template>
  <view class="map-editor-backdrop" @click.self="!busy&&emit('close')"><scroll-view scroll-y class="map-editor-sheet">
    <view class="head-row"><text class="section-title">{{ space?'编辑空间':'新增下级空间' }}</text><button class="text-button" :disabled="busy" @click="emit('close')">取消</button></view>
    <view class="field"><text class="field-label">空间名称</text><input v-model="name" placeholder="例如：书房、书桌、左侧抽屉" maxlength="200" /></view>
    <SpacePicker v-if="!root" v-model="parent" :spaces="choices" required label="上级位置" />
    <view v-if="!root" class="field"><text class="field-label">位置类型：{{ spaceLabels[kind] }}</text><picker :range="kinds.map(k=>spaceLabels[k])" :value="Math.max(0,kinds.indexOf(kind))" @change="manual=kinds[Number($event.detail.value)]"><view class="picker-value">{{ spaceLabels[kind] }} ⌄</view></picker><button v-if="manual" class="text-button" @click="manual=''">使用自动推荐</button></view>
    <button class="primary" :disabled="busy" :loading="busy" @click="save">保存空间</button>
  </scroll-view></view>
</template>
