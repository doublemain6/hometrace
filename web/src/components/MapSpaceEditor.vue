<script setup>
import {computed,nextTick,onMounted,ref} from 'vue'
import {request} from '../lib/api.js'
import {spaceLabels,suggestSpaceKind} from '../lib/spaces.js'
import {excludedSpaces} from '../lib/map-gesture.js'
const props=defineProps({space:Object,parentId:String,spaces:Array}),emit=defineEmits(['close','saved'])
const dialog=ref(),name=ref(props.space?.name||''),parent=ref(props.space?.parent_id||props.parentId||''),manual=ref(props.space?.kind||''),busy=ref(false),error=ref('')
const root=computed(()=>props.space&&!props.space.parent_id),choices=computed(()=>props.spaces.filter(s=>!excludedSpaces(props.spaces,props.space?.id).has(s.id)))
const kind=computed(()=>root.value?'home':manual.value||suggestSpaceKind(name.value,props.spaces.find(s=>s.id===parent.value)?.kind))
onMounted(async()=>{await nextTick();dialog.value.showModal()})
async function save(){busy.value=true;error.value='';try{const body={name:name.value.trim(),kind:kind.value,parent_id:root.value?null:parent.value};if(props.space)body.expected_parent_id=props.space.parent_id;await request('/spaces'+(props.space?'/'+props.space.id:''),{method:props.space?'PATCH':'POST',body});emit('saved')}catch(e){error.value=e.message}finally{busy.value=false}}
</script>
<template><dialog ref="dialog" class="editor-dialog" @cancel.prevent="!busy&&emit('close')"><form @submit.prevent="save"><header class="dialog-header"><h2>{{ space?'编辑空间':'新增下级空间' }}</h2><button type="button" class="text-button" :disabled="busy" @click="emit('close')">取消</button></header><div class="dialog-fields"><label>空间名称<input v-model="name" required maxlength="200" placeholder="例如：书房、书桌、左侧抽屉"/></label><template v-if="!root"><label>上级位置<select v-model="parent" required><option v-for="s in choices" :key="s.id" :value="s.id">{{ s.location_path }}</option></select></label><label>位置类型<select v-model="manual"><option value="">自动推荐：{{ spaceLabels[kind] }}</option><option v-for="(label,key) in spaceLabels" :key="key" :value="key" :disabled="key==='home'">{{ label }}</option></select></label></template><p v-if="error" role="alert" class="error-message">{{ error }}</p></div><footer class="dialog-footer"><button class="button primary" :disabled="busy">保存空间</button></footer></form></dialog></template>
