<script setup>
import { computed, nextTick, onMounted, reactive, ref } from 'vue'
import { Check, MapPin, PackagePlus, X } from 'lucide-vue-next'
import { colors, request } from '../lib/api.js'

const props = defineProps({ item: { type: Object, default: null }, spaces: { type: Array, required: true } })
const emit = defineEmits(['close', 'saved'])
const dialog = ref(null)
const busy = ref(false)
const error = ref('')
const key = crypto.randomUUID()
const form = reactive({
  name: props.item?.name || '', category: props.item?.category || '', colors: [...(props.item?.colors || [])],
  shape: props.item?.shape || '', quantity: props.item?.quantity || 1, unit: props.item?.unit || '个',
  current_space_id: props.item?.current_space_id || '', description: props.item?.description || '',
  tags: (props.item?.tags || []).join('，'),
})
const selectedPath = computed(() => props.spaces.find(s => s.id === form.current_space_id)?.location_path || '尚未指定位置')
onMounted(async () => { await nextTick(); dialog.value.showModal() })
function close() { if (!busy.value) { dialog.value.close(); emit('close') } }
async function save() {
  if (!form.current_space_id && !window.confirm('暂不指定位置？物品会保存到档案，但暂时无法在地图中定位。是否继续？')) return
  busy.value = true
  error.value = ''
  const values = { ...form, category: form.category || null, shape: form.shape || null,
    description: form.description || null, current_space_id: form.current_space_id || null,
    tags: form.tags.split(/[,，]/).map(v => v.trim()).filter(Boolean) }
  try {
    await request(props.item ? `/items/${props.item.id}` : '/items', { method: props.item ? 'PATCH' : 'POST',
      body: { ...values, ...(props.item ? { expected_version: props.item.version } : { idempotency_key: key }) } })
    emit('saved', props.item ? '物品已更新' : '物品已登记')
    dialog.value.close()
    emit('close')
  } catch (e) { error.value = e.status === 409 && props.item ? '物品已被修改。请关闭窗口并重新打开后再编辑。' : e.message }
  finally { busy.value = false }
}
</script>

<template>
  <dialog ref="dialog" class="editor-dialog" aria-labelledby="item-editor-title" @cancel.prevent="close">
    <header class="dialog-header"><div class="dialog-title"><span class="dialog-icon"><PackagePlus :size="21" /></span><div><h2 id="item-editor-title">{{ item ? '编辑物品' : '登记一件物品' }}</h2><p>记录小细节，下次更容易找到。</p></div></div><button class="icon-button" :disabled="busy" aria-label="关闭物品窗口" @click="close"><X :size="20" /></button></header>
    <form @submit.prevent="save">
      <div class="dialog-fields">
        <label>物品名称 <span class="required">*</span><input v-model="form.name" autofocus maxlength="200" placeholder="例如：红色圆形收纳盒" required /></label>
        <div class="form-grid"><label>类别<input v-model="form.category" maxlength="100" placeholder="例如：文具、数码、收纳" /></label><label>形状<input v-model="form.shape" maxlength="100" placeholder="例如：圆形、方形、细长" /></label></div>
        <fieldset class="color-field"><legend>颜色 <small>可多选</small></legend><div class="color-options"><label v-for="color in colors" :key="color.value" class="color-choice" :class="{ checked: form.colors.includes(color.value) }"><input v-model="form.colors" type="checkbox" :value="color.value" /><span :style="{ backgroundColor: color.hex }" class="color-dot"></span>{{ color.label }}</label></div></fieldset>
        <div class="form-grid quantity-grid"><label>数量<input v-model.number="form.quantity" type="number" min="1" max="2147483647" step="1" required /></label><label>单位<input v-model="form.unit" maxlength="50" required /></label></div>
        <label>放置位置<select v-model="form.current_space_id"><option value="">暂不指定</option><option v-for="space in spaces" :key="space.id" :value="space.id">{{ space.location_path }}</option></select></label>
        <p class="location-preview"><MapPin :size="14" />{{ selectedPath }}</p>
        <label>标签<input v-model="form.tags" placeholder="用逗号分隔，例如：旅行，常用" /></label>
        <label>备注<textarea v-model="form.description" rows="3" maxlength="1000" placeholder="记下一点特别之处……"></textarea></label>
        <p v-if="error" class="error-message" role="alert">{{ error }}</p>
      </div>
      <footer class="dialog-footer"><button class="button secondary" type="button" :disabled="busy" @click="close">取消</button><button type="submit" class="button primary" :disabled="busy"><Check :size="17" />{{ busy ? '保存中…' : '保存物品' }}</button></footer>
    </form>
  </dialog>
</template>
