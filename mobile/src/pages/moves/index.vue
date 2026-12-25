<script setup>
import { computed, ref } from 'vue'
import { onLoad, onShow } from '@dcloudio/uni-app'
import PageHead from '../../components/PageHead.vue'
import MobileNav from '../../components/MobileNav.vue'
import SpacePicker from '../../components/SpacePicker.vue'
import { flattenSpaces } from '../../lib/policies.js'
import { ancestors } from '../../lib/furniture-map.js'
import { confirmation, confidenceLabels, moveStatus, verificationStatus } from '../../lib/moving.js'
import { confirmAction, go, keyFor, notify, request, requireSession } from '../../lib/client.js'

const sessions = ref([]), spaces = ref([]), move = ref(null), moveId = ref('')
const name = ref('这次搬家'), sourceId = ref(''), newHomeName = ref('新家'), existingTarget = ref(false), targetId = ref(''), verificationTarget = ref('')
const busy = ref(false), loading = ref(false), notice = ref(''), filter = ref('all')
const active = computed(() => move.value && !['completed', 'cancelled'].includes(move.value.status))
const targets = computed(() => spaces.value.filter(s => !move.value?.target_space_id || ancestors(spaces.value, s.id).some(a => a.id === move.value.target_space_id)))
const entries = computed(() => (move.value?.items || []).filter(i => filter.value === 'all' || (filter.value === 'pending' ? ['unverified', 'suggested'].includes(i.verification_status) : i.verification_status === 'confirmed')))
const matches = computed(() => move.value?.latest_observation?.matches || [])
onLoad(options => { moveId.value = options.id || '' })
onShow(() => { if (requireSession()) load().catch(notify) })
async function load() {
  loading.value = true
  try {
    spaces.value = flattenSpaces(await request('/spaces/tree'))
    if (moveId.value) {
      move.value = await request('/moves/' + moveId.value)
      if (!targets.value.some(s => s.id === verificationTarget.value)) verificationTarget.value = move.value.latest_observation?.matches?.[0]?.suggested_space_id || move.value.target_space_id || ''
    } else sessions.value = await request('/moves')
  } finally { loading.value = false }
}
async function create() {
  if (busy.value) return
  if (!name.value.trim() || (existingTarget.value ? !targetId.value : !newHomeName.value.trim())) return notify(new Error('请填写搬家名称和新地点'))
  busy.value = true
  try {
    const data = await request('/moves', { method: 'POST', body: { name: name.value.trim(), source_space_id: sourceId.value || null,
      ...(existingTarget.value ? { target_space_id: targetId.value } : { new_home_name: newHomeName.value.trim() }) } })
    moveId.value = data.id; await load()
  } catch (e) { notify(e) } finally { busy.value = false }
}
function matchFor(entry) { return matches.value.find(m => m.move_item_id === entry.move_item_id) }
async function confirm(entry, result) {
  if (busy.value) return
  const selected = verificationTarget.value
  const match = matchFor(entry)
  let row
  try { row = confirmation(entry, result, selected, match) } catch (e) { return notify(e) }
  const message = result === 'found' ? '确认「' + entry.snapshot.name + '」共 ' + entry.current_quantity + ' ' + entry.current_unit + ' 均已找到，并放在「' + spaces.value.find(s => s.id === selected)?.location_path + '」？照片不全时，请先实际核对数量。'
    : result === 'lost' ? '明确将「' + entry.snapshot.name + '」标记为遗失？没在照片里看到，不一定是遗失。'
    : result === 'not_moved' ? '确认「' + entry.snapshot.name + '」没有搬走？原位置保持不变。' : '保留为待核验？'
  if (!await confirmAction(message)) return
  busy.value = true
  try {
    const payload = { confirmations: [row] }
    const result = await request('/moves/' + moveId.value + '/confirmations', { method: 'POST', body: { ...payload, idempotency_key: keyFor('move-confirm:' + moveId.value, payload) } })
    notice.value = result.conflicts.length ? '物品刚被修改，已刷新信息，请核对后重新确认。'
      : result.rejected.length ? '本条未能确认，请检查新位置、照片候选或条目状态后重试。' : '核验已保存'
    await load()
  } catch (e) { notify(e) } finally { busy.value = false }
}
async function setStatus(status) {
  if (busy.value || !await confirmAction(status === 'completed' ? '确认完成本次搬家核验？结束后不能继续修改。' : '取消这个搬家任务？已经确认的位置更新会保留。')) return
  busy.value = true
  try { move.value = await request('/moves/' + moveId.value, { method: 'PATCH', body: { status } }) }
  catch (e) { notify(e) } finally { busy.value = false }
}
function photograph() {
  if (!verificationTarget.value) return notify(new Error('请先选择拍照核验的位置'))
  go('/pages/registration/index?moveId=' + moveId.value + '&targetSpaceId=' + verificationTarget.value)
}
</script>
<template>
  <view class="page with-nav moving-page">
    <PageHead title="搬了家，也找得到" subtitle="保留旧清单，逐件核验，到新家继续有迹可循。" />
    <text v-if="notice" class="notice">{{ notice }}</text>
    <view v-if="!move && !moveId">
      <view class="card"><text class="section-title">建立搬家清单</text>
        <view class="field"><text class="field-label">搬家名称</text><input v-model="name" placeholder="例如：寒假搬回家" maxlength="200" /></view>
        <SpacePicker v-model="sourceId" :spaces="spaces" label="搬出位置（包含全部下级）" empty-label="全部已登记物品" />
        <button class="text-button" @click="existingTarget = !existingTarget">{{ existingTarget ? '改为创建新地点' : '新地点已经建好，直接选择' }}</button>
        <SpacePicker v-if="existingTarget" v-model="targetId" :spaces="spaces" label="搬入地点" />
        <view v-else class="field"><text class="field-label">新地点名称</text><input v-model="newHomeName" placeholder="例如：新家、学校宿舍" maxlength="200" /></view>
        <text class="muted small">清单冻结创建时的物品和旧位置。日后新增物品不会自动加入这份清单。</text>
        <button class="primary" :disabled="busy || loading" :loading="busy" @click="create">创建搬家清单</button>
      </view>
      <view v-if="sessions.length" class="card"><text class="section-title">搬家记录</text><view v-for="entry in sessions" :key="entry.id" class="recent-row" @click="moveId = entry.id; load().catch(notify)"><view><text>{{ entry.name }}</text><text class="muted small block">{{ moveStatus[entry.status] }} · {{ entry.summary.confirmed }}/{{ entry.summary.total }} 件档案已找到</text></view><text>›</text></view></view>
    </view>
    <view v-else-if="!move" class="empty">正在读取搬家清单…<button class="text-button" @click="load().catch(notify)">重试</button></view>
    <template v-else>
      <view class="card"><view class="head-row"><text class="section-title">{{ move.name }}</text><text class="badge">{{ moveStatus[move.status] }}</text></view>
        <text class="muted small block">新地点：{{ move.target_space_path || '确认时选择' }}</text>
        <view class="moving-summary"><text>清单 {{ move.summary.total }}</text><text>已找到 {{ move.summary.confirmed }}</text><text>待核验 {{ move.summary.unverified + move.summary.suggested }}</text><text>未搬 {{ move.summary.not_moved }} · 遗失 {{ move.summary.lost }}</text></view>
        <button class="text-button" :disabled="busy" @click="move = null; moveId = ''; verificationTarget = ''; load().catch(notify)">查看其他任务</button>
      </view>
      <view v-if="active" class="card"><text class="section-title">现在核验到哪里？</text><SpacePicker v-model="verificationTarget" :spaces="targets" label="物品的新位置 / 拍照位置" />
        <button class="primary" :disabled="busy || !verificationTarget" @click="photograph">拍照核验这批物品</button><text class="muted small block">可 AI 提取或手动框选，多角度照片先合并重复候选。提交照片不会直接移动物品。</text>
        <button class="text-button" @click="go('/pages/spaces/index')">新位置还没建好？管理收纳位置 ›</button>
      </view>
      <view v-if="move.latest_observation" class="notice"><text>{{ move.latest_observation.message }}</text><text v-for="row in move.latest_observation.unmatched_candidates" :key="row.candidate_id" class="small block">未匹配照片候选：{{ row.name }}，请人工核对。</text></view>
      <view class="chips section-head"><button v-for="[value,label] in [['all','全部'],['pending','待核验'],['confirmed','已找到']]" :key="value" :class="['chip', { chosen: filter === value }]" @click="filter = value">{{ label }}</button></view>
      <view v-for="entry in entries" :key="entry.move_item_id" class="card moving-entry">
        <view class="head-row"><text class="item-name">{{ entry.snapshot.name }}</text><text class="badge">{{ verificationStatus[entry.verification_status] }}</text></view>
        <text class="muted small block">旧位置：{{ entry.snapshot.old_space_path || '未指定' }} · {{ entry.snapshot.quantity }} {{ entry.snapshot.unit }}</text>
        <text v-if="entry.verification_status === 'confirmed'" class="small block">现位置：{{ entry.current_space_path }}</text>
        <view v-if="matchFor(entry)" class="notice small"><text>照片候选：{{ matchFor(entry).candidate_name }} · 匹配可信度{{ confidenceLabels[matchFor(entry).confidence] }}</text><text class="block">{{ matchFor(entry).reason }}</text><text v-if="matchFor(entry).quantity_warning" class="block">{{ matchFor(entry).quantity_warning }}</text></view>
        <template v-if="active && ['unverified','suggested'].includes(entry.verification_status)">
          <button class="primary" :disabled="busy" @click="confirm(entry, 'found')">已找到，确认新位置</button>
          <view class="moving-row-actions"><button class="text-button" :disabled="busy" @click="confirm(entry, 'not_moved')">没有搬走</button><button class="text-button" :disabled="busy" @click="confirm(entry, 'not_found')">暂未找到</button><button class="text-button danger-text" :disabled="busy" @click="confirm(entry, 'lost')">明确遗失</button></view>
        </template>
      </view>
      <view v-if="!entries.length" class="empty">当前筛选下没有条目。</view>
      <view v-if="active" class="card"><button class="primary" :disabled="busy || move.summary.unverified + move.summary.suggested > 0" @click="setStatus('completed')">完成本次搬家</button><text class="muted small">所有条目核验完毕后可结束。未找到的物品可继续保留待核验。</text><button class="text-button danger-text" :disabled="busy" @click="setStatus('cancelled')">取消搬家任务</button></view>
    </template>
    <MobileNav active="moves" />
  </view>
</template>
