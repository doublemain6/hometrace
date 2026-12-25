<script setup>
import { computed, getCurrentInstance, nextTick, onUnmounted, reactive, ref } from 'vue'
import { onBackPress, onLoad, onShow } from '@dcloudio/uni-app'
import PageHead from '../../components/PageHead.vue'
import MobileNav from '../../components/MobileNav.vue'
import SpacePicker from '../../components/SpacePicker.vue'
import SpaceEditor from '../../components/SpaceEditor.vue'
import PhotoImage from '../../components/PhotoImage.vue'
import { flattenSpaces } from '../../lib/policies.js'
import { ancestors, arrange, furnitureIcons, iconFor, tileStyle } from '../../lib/furniture-map.js'
import { createMapGesture, excludedSpaces } from '../../lib/map-gesture.js'
import { confirmAction, go, keyFor, notify, query, request, requireSession } from '../../lib/client.js'
const instance=getCurrentInstance()
const nodes=ref([]),currentId=ref(''),selected=ref(null),placements=ref([]),itemPlacements=ref([]),version=ref(0)
const loading=ref(false),error=ref(''),saving=ref(false),editor=ref(null),editorOpen=ref(false)
const items=ref([]),total=ref(0),scrollTop=ref(0),scrollPosition=ref(0),viewportHeight=ref(500)
const spaces=computed(()=>flattenSpaces(nodes.value)),current=computed(()=>spaces.value.find(s=>s.id===currentId.value))
const children=computed(()=>current.value?.children||[]),crumbs=computed(()=>ancestors(spaces.value,currentId.value))
const childHeight=computed(()=>Math.max(150,Math.ceil(children.value.length/3)*135))
const itemHeight=computed(()=>Math.max(150,Math.ceil(items.value.length/3)*140))
const drag=reactive({active:false,subject:null,x:0,y:0,hover:''})
let initialId='',focusId='',sequence=0,canvasRects={},lastTouchY=null
const asset=icon=>'/static/furniture/'+icon+'.png'
function defaultItems(records,saved){
  const old=new Map(saved.map(p=>[p.item_id,p])),rows=Math.max(1,Math.ceil(records.length/3))
  return records.map((item,index)=>old.get(item.id)||{item_id:item.id,x:index%3*50,y:rows===1?50:Math.floor(index/3)*100/(rows-1)})
}
onLoad(options=>{initialId=options.spaceId||'';focusId=options.focusSpaceId||''})
onShow(()=>{if(requireSession())load().catch(notify)})
onBackPress(()=>{
  if(drag.active){gesture.end(true);return true}
  if(editorOpen.value){editorOpen.value=false;return true}
  if(selected.value){selected.value=null;return true}
  if(current.value?.parent_id){open(current.value.parent_id);return true}
  return false
})
async function load(){
  if(drag.active)return
  nodes.value=await request('/spaces/tree')
  const focus=spaces.value.find(s=>s.id===focusId),target=focus?.id||currentId.value||initialId||nodes.value[0]?.id
  focusId=''
  await open(spaces.value.some(s=>s.id===target)?target:nodes.value[0]?.id)
}
async function open(id,carry=false){
  if(!id||saving.value)return
  const requestId=++sequence
  loading.value=true;error.value='';currentId.value=id;selected.value=null
  try{
    const [map,data]=await Promise.all([request('/spaces/'+id+'/map'),request('/items?'+query({space_id:id,limit:100}))])
    if(requestId!==sequence)return
    placements.value=arrange(children.value,map.placements);version.value=map.version
    items.value=data.results;total.value=data.total;itemPlacements.value=defaultItems(items.value,map.item_placements||[])
    scrollTop.value=scrollPosition.value+1;await nextTick();scrollTop.value=0;scrollPosition.value=0
    if(!carry)drag.subject=null
  }catch(e){if(requestId===sequence){error.value=e.message;if(carry)throw e}}
  finally{if(requestId===sequence)loading.value=false}
}
async function more(){
  if(loading.value||drag.active)return
  loading.value=true
  try{
    const data=await request('/items?'+query({space_id:currentId.value,limit:100,offset:items.value.length}))
    items.value.push(...data.results);total.value=data.total;itemPlacements.value=defaultItems(items.value,itemPlacements.value)
  }catch(e){notify(e)}finally{loading.value=false}
}
async function saveLayout(){
  saving.value=true
  try{
    const result=await request('/spaces/'+currentId.value+'/map',{method:'PUT',body:{expected_version:version.value,placements:placements.value,item_placements:itemPlacements.value}})
    version.value=result.version;uni.showToast({title:'地图已保存',icon:'success'})
  }catch(e){notify(e);saving.value=false;await open(currentId.value)}finally{saving.value=false}
}
function openEditor(space=null){selected.value=null;editor.value=space;editorOpen.value=true}
async function savedSpace(){editorOpen.value=false;await load()}
async function removeSpace(space){
  if(!space?.parent_id)return notify(new Error('家的根位置不能删除'))
  if(!await confirmAction('删除「'+space.name+'」？有下级位置或物品时不能删除。'))return
  try{await request('/spaces/'+space.id,{method:'DELETE'});if(space.id===currentId.value)currentId.value=space.parent_id;selected.value=null;await load()}catch(e){notify(e)}
}
function changeIcon(space){uni.showActionSheet({itemList:Object.values(furnitureIcons),success:async({tapIndex})=>{
  const p=placements.value.find(p=>p.space_id===space.id)
  if(p){p.icon=Object.keys(furnitureIcons)[tapIndex];await saveLayout()}
}})}
function point(event){const p=event.touches?.[0]||event.changedTouches?.[0]||event;return{x:p.clientX??p.pageX,y:p.clientY??p.pageY}}
function scrollBy(delta){const maximum=Math.max(0,childHeight.value+itemHeight.value+190-viewportHeight.value);scrollTop.value=Math.max(0,Math.min(maximum,scrollTop.value+delta))}
function start(event){lastTouchY=point(event).y;if(!editorOpen.value)gesture.start(point(event)).catch(notify)}
function move(event){const p=point(event);if(!drag.active&&lastTouchY!==null)scrollBy(lastTouchY-p.y);lastTouchY=p.y;gesture.move(p);event.preventDefault?.()}
function end(){lastTouchY=null;gesture.end().catch(notify)}
function measure(){return new Promise(resolve=>{
  const q=uni.createSelectorQuery().in(instance.proxy)
  q.selectAll('.scene-target').boundingClientRect();q.select('.map-scroll').boundingClientRect();q.select('.child-canvas').boundingClientRect();q.select('.item-canvas').boundingClientRect()
  q.exec(results=>{
    const targets=(results[0]||[]).map(rect=>{
      if(rect.id==='parent-gate')return{kind:'parent',id:current.value?.parent_id,rect}
      const kind=rect.id.startsWith('space-')?'space':'item',id=rect.id.slice(kind==='space'?6:5)
      return{kind,id,rect}
    })
    canvasRects={space:results[2],item:results[3]};viewportHeight.value=results[1]?.height||500
    resolve({targets,viewport:results[1]})
  })
})}
const gesture=createMapGesture({state:drag,measure,busy:()=>loading.value||saving.value||editorOpen.value,
  begin(target){
    const record=target.kind==='space'?children.value.find(s=>s.id===target.id):items.value.find(i=>i.id===target.id)
    if(!record)return null
    selected.value=null
    return{...target,record:{...record},sourceId:currentId.value,excluded:target.kind==='space'?excludedSpaces(spaces.value,target.id):new Set()}
  },
  canEnter:(target,subject)=>!!target.id&&!subject.excluded.has(target.id),
  navigate:id=>open(id,true),
  scroll:scrollBy,
  tap(target,twice){
    if(target.kind==='parent'){open(target.id);return}
    const record=target.kind==='space'?children.value.find(s=>s.id===target.id):items.value.find(i=>i.id===target.id)
    if(!record)return
    if(twice){selected.value=null;target.kind==='space'?open(target.id):go('/pages/item-edit/index?id='+target.id)}
    else selected.value={kind:target.kind,record}
  },
  async drop(subject,target,position){
    if(!subject)return
    const entrance=target&&target.kind!=='item'&&!subject.excluded.has(target.id)&&target.id!==subject.id
    const destination=entrance?target.id:currentId.value
    if(!destination||subject.excluded.has(destination))return notify(new Error('不能放入自身或其下级位置'))
    if(destination===subject.sourceId){
      const rect=canvasRects[subject.kind],list=subject.kind==='space'?placements.value:itemPlacements.value
      const p=list.find(p=>(p.space_id||p.item_id)===subject.id)
      if(rect&&p){p.x=Math.max(0,Math.min(100,((position.x-rect.left)/rect.width*100-12.5)/.75));p.y=Math.max(0,Math.min(100,((position.y-rect.top)/rect.height*100-12.5)/.75));await saveLayout()}
      return
    }
    const targetSpace=spaces.value.find(s=>s.id===destination)
    if(!await confirmAction('将「'+subject.record.name+'」移动到「'+targetSpace?.location_path+'」？'+(subject.kind==='space'?'其下级空间和物品会一同保留。':''))){await load();return}
    saving.value=true
    try{
      if(subject.kind==='space')await request('/spaces/'+subject.id,{method:'PATCH',body:{parent_id:destination,expected_parent_id:subject.record.parent_id}})
      else{const body={new_space_id:destination,expected_version:subject.record.version,evidence:{source:'map_drag'}};await request('/items/'+subject.id+'/move',{method:'POST',body:{...body,idempotency_key:keyFor('map-move:'+subject.id,body)}})}
      uni.showToast({title:'位置已更新',icon:'success'})
    }catch(e){notify(e)}finally{saving.value=false;await load()}
  },cancel:()=>load().catch(notify),error:notify,
})
onUnmounted(()=>gesture.dispose())
</script>
<template>
  <view class="page with-nav furniture-page unified-map">
    <PageHead title="家的收纳地图" subtitle="双击进入，长按拖动；空间和物品都在这里管理。" />
    <SpacePicker :model-value="currentId" :spaces="spaces" required label="当前地图位置" @update:model-value="!drag.active&&open($event)" />
    <view class="map-crumbs"><button v-for="crumb in crumbs" :key="crumb.id" class="text-button" :disabled="drag.active||saving" @click="open(crumb.id)">{{ crumb.name }} ›</button></view>
    <view class="map-toolbar action-grid"><button class="primary" :disabled="!current||drag.active||saving" @click="openEditor()">＋ 新增下级空间</button><button class="secondary" :disabled="!current||drag.active||saving" @click="openEditor(current)">编辑当前空间</button></view>
    <view v-if="error" class="notice">{{ error }}<button class="text-button" @click="load">重试</button></view>
    <text v-if="loading" class="muted small block">正在读取地图…</text>
    <view class="map-drag-status" :class="{carrying:drag.active}">{{ drag.active?'正在移动「'+drag.subject?.record.name+'」 · 悬停入口可进入，松手后确认':'单击选择 · 双击打开 · 长按拖动 · 悬停进入位置' }}</view>
    <scroll-view class="map-scroll" scroll-y :scroll-top="scrollTop" :scroll-with-animation="false" @scroll="scrollPosition=$event.detail.scrollTop">
      <view class="scene-content">
        <view class="scene-hit-layer" :class="{dragging:drag.active}" @touchstart="start" @touchmove.stop.prevent="move" @touchend="end" @touchcancel="gesture.end(true)" />
        <view v-if="current?.parent_id" id="parent-gate" class="scene-target parent-gate" :class="{hovering:drag.hover==='parent:'+current.parent_id}"><text>↰ 上级位置</text><text class="muted small">{{ spaces.find(s=>s.id===current.parent_id)?.name }} · 悬停进入</text></view>
        <view v-else class="parent-gate root-gate"><text>⌂ {{ current?.name||'我的家' }}</text><text class="muted small">家的根位置</text></view>
        <text class="canvas-heading">下级空间（{{ children.length }}）</text>
        <view class="furniture-board child-canvas" :style="{height:childHeight+'px'}">
          <text v-if="!children.length" class="map-empty">还没有下级空间，点上方新增</text>
          <view v-for="p in placements" :id="'space-'+p.space_id" :key="p.space_id" class="scene-target furniture-tile" :class="{chosen:selected?.record.id===p.space_id,hovering:drag.hover==='space:'+p.space_id,carried:drag.active&&drag.subject?.id===p.space_id}" :style="tileStyle(p)">
            <image :src="asset(p.icon)" mode="aspectFit" class="furniture-sprite"/><text class="furniture-name">{{ children.find(s=>s.id===p.space_id)?.name }}</text>
          </view>
        </view>
        <text class="canvas-heading">直接存放的物品（{{ total }}）</text>
        <view class="furniture-board item-canvas" :style="{height:itemHeight+'px'}">
          <text v-if="!items.length" class="map-empty">这里没有直接存放的物品</text>
          <view v-for="p in itemPlacements" :id="'item-'+p.item_id" :key="p.item_id" class="scene-target furniture-tile photo-tile-map" :class="{chosen:selected?.record.id===p.item_id,carried:drag.active&&drag.subject?.id===p.item_id}" :style="tileStyle(p)">
            <view class="map-photo-square"><PhotoImage :src="items.find(i=>i.id===p.item_id)?.avatar_url"/></view><text class="furniture-name">{{ items.find(i=>i.id===p.item_id)?.name }}</text>
          </view>
        </view>
      </view>
      <button v-if="items.length<total" class="secondary" :disabled="loading||drag.active" @click="more">加载更多物品（{{ items.length }}/{{ total }}）</button>
    </scroll-view>
    <view v-if="selected&&!drag.active" class="card map-selection">
      <view class="head-row"><text class="section-title">{{ selected.record.name }}</text><button class="text-button" @click="selected=null">取消选中</button></view>
      <text class="muted small block">{{ selected.record.location_path }}</text>
      <view v-if="selected.kind==='space'" class="action-grid"><button class="primary" @click="open(selected.record.id)">进入这个位置</button><button class="secondary" @click="openEditor(selected.record)">编辑空间</button><button class="secondary" @click="changeIcon(selected.record)">更换图案</button><button class="secondary danger-text" @click="removeSpace(selected.record)">删除空间</button></view>
      <button v-else class="primary" @click="go('/pages/item-edit/index?id='+selected.record.id)">查看 / 编辑物品</button>
    </view>
    <view class="action-grid"><button class="secondary" :disabled="drag.active" @click="go('/pages/item-edit/index?spaceId='+currentId)">＋ 登记到这里</button><button class="secondary danger-text" :disabled="!current?.parent_id||drag.active" @click="removeSpace(current)">删除当前空间</button></view>
    <view v-if="drag.active" class="map-drag-ghost" :style="{left:drag.x+'px',top:drag.y+'px'}"><image v-if="drag.subject?.kind==='space'" :src="asset(iconFor(drag.subject.record))" mode="aspectFit"/><view v-else class="map-photo-square"><PhotoImage :src="drag.subject?.record.avatar_url"/></view><text>{{ drag.subject?.record.name }}</text></view>
    <SpaceEditor v-if="editorOpen" :space="editor" :parent-id="currentId" :spaces="spaces" @close="editorOpen=false" @saved="savedSpace"/>
    <MobileNav active="map"/>
  </view>
</template>
