import {test,expect} from '@playwright/test'
import {randomUUID} from 'node:crypto'
const button=(page,text)=>page.locator('uni-button:visible').filter({hasText:text})
const input=(page,text)=>page.locator('uni-input:visible').filter({has:page.locator('.uni-input-placeholder').filter({hasText:text})}).locator('input')
async function setup(page){
  await page.goto('/');await page.getByText('没有账号？创建家庭',{exact:true}).click()
  await input(page,'3～32 位字母或数字等').fill('map_'+randomUUID().replaceAll('-','').slice(0,12));await input(page,'至少 8 位密码').fill('Map-workflow-only-2026')
  const response=page.waitForResponse(r=>r.url().endsWith('/auth/register')&&r.request().method()==='POST');await button(page,'注册并开始收纳').click()
  const auth=await(await response).json(),headers={Authorization:'Bearer '+auth.access_token}
  async function create(path,data){const r=await page.request.post('/api/v1/'+path,{headers,data});expect(r.ok()).toBeTruthy();return r.json()}
  const home=(await(await page.request.get('/api/v1/spaces/tree',{headers})).json())[0]
  return{headers,create,home,get:async path=>(await page.request.get('/api/v1/'+path,{headers})).json()}
}
async function point(locator){const r=await locator.boundingBox();return{x:r.x+r.width/2,y:r.y+r.height/2}}
async function tap(page,locator,twice=false){const p=await point(locator);await page.touchscreen.tap(p.x,p.y);if(twice){await page.waitForTimeout(90);await page.touchscreen.tap(p.x,p.y)}}
async function touch(cdp,type,p){await cdp.send('Input.dispatchTouchEvent',{type,touchPoints:type==='touchEnd'?[]:[{x:p.x,y:p.y}]})}
async function enter(page,id){await tap(page,page.locator('#space-'+id),true);await expect(page.locator('#space-'+id)).toHaveCount(0)}
async function openMap(page){await page.locator('.nav-entry').filter({hasText:'家庭地图'}).click();await expect(page.getByText('家的收纳地图',{exact:true})).toBeVisible();await expect(page.locator('.furniture-tile').first()).toBeVisible()}

test('map manages child spaces, displays room art and direct photos after children, double tap opens item editor',async({page})=>{
  const api=await setup(page)
  // Empty root remains useful; create the first room through the integrated editor.
  await page.locator('.nav-entry').filter({hasText:'家庭地图'}).click()
  await button(page,'新增下级空间').click();await input(page,'例如：书房、书桌、左侧抽屉').fill('书房')
  await button(page,'保存空间').click();await expect(page.locator('.map-editor-backdrop')).toHaveCount(0)
  const tree=await api.get('spaces/tree'),room=tree[0].children[0]
  expect(room.parent_id).toBe(api.home.id)
  await expect(page.locator('#space-'+room.id+' .furniture-sprite img')).toHaveAttribute('src',/\/static\/furniture\/room.png$/)
  await enter(page,room.id)
  await button(page,'新增下级空间').click();await input(page,'例如：书房、书桌、左侧抽屉').fill('柜子')
  await expect(page.locator('.map-editor-sheet')).toContainText('家具')
  await button(page,'保存空间').click();await expect(page.locator('.map-editor-backdrop')).toHaveCount(0)
  const png='iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jRZkAAAAASUVORK5CYII='
  const upload=await page.request.post('/api/v1/photos',{headers:api.headers,multipart:{file:{name:'synthetic.png',mimeType:'image/png',buffer:Buffer.from(png,'base64')}}})
  expect(upload.ok()).toBeTruthy();const photo=await upload.json()
  const item=await api.create('items',{name:'门口钥匙',current_space_id:room.id,avatar_url:photo.url,idempotency_key:randomUUID()})
  await page.locator('.map-crumbs uni-button').last().click()
  await expect(page.locator('#item-'+item.id+' .photo-image uni-image')).toBeVisible()
  const childBox=await page.locator('.child-canvas').boundingBox(),itemBox=await page.locator('.item-canvas').boundingBox();expect(itemBox.y).toBeGreaterThan(childBox.y+childBox.height)
  await page.locator('.map-scroll').scrollIntoViewIfNeeded();await tap(page,page.locator('#item-'+item.id),true)
  await expect(page.getByText('记录它的近况',{exact:true})).toBeVisible()
  await input(page,'例如：黑色转接头').fill('门口备用钥匙');await button(page,'保存物品').click()
  await expect(page.getByText('门口备用钥匙',{exact:true})).toBeVisible()
})

test('long press carries item into child or parent only after confirmation and edge auto scrolls',async({page})=>{
  test.setTimeout(90000)
  const api=await setup(page),room=await api.create('spaces',{name:'书房',kind:'room',parent_id:api.home.id}),cabinet=await api.create('spaces',{name:'书柜',kind:'furniture',parent_id:room.id})
  const item=await api.create('items',{name:'需要搬动的钥匙',current_space_id:room.id,idempotency_key:randomUUID()})
  await openMap(page);await enter(page,room.id);await page.locator('.map-scroll').scrollIntoViewIfNeeded()
  const cdp=await page.context().newCDPSession(page)
  const board=await page.locator('.child-canvas').boundingBox(),original=await point(page.locator('#space-'+cabinet.id))
  await touch(cdp,'touchStart',original);await page.waitForTimeout(430)
  await touch(cdp,'touchMove',{x:board.x+board.width*.82,y:board.y+board.height*.35});await touch(cdp,'touchEnd',original)
  await expect.poll(async()=>(await api.get('spaces/'+room.id+'/map')).placements[0]?.x||0).toBeGreaterThan(50)
  async function dragInto(confirm){
    const from=await point(page.locator('#item-'+item.id)),to=await point(page.locator('#space-'+cabinet.id))
    await touch(cdp,'touchStart',from);await page.waitForTimeout(430);await expect(page.locator('.map-drag-ghost')).toBeVisible()
    await touch(cdp,'touchMove',to);await page.waitForTimeout(850)
    await expect(page.locator('.map-crumbs uni-button').last()).toHaveText('书柜 ›')
    const rect=await page.locator('.child-canvas').boundingBox();await touch(cdp,'touchMove',{x:rect.x+rect.width*.85,y:rect.y+rect.height*.7});await touch(cdp,'touchEnd',to)
    await expect(page.locator('.uni-modal')).toBeVisible()
    expect((await api.get('items/'+item.id)).current_space_id).toBe(room.id)
    await page.locator(confirm?'.uni-modal__btn_primary':'.uni-modal__btn_default').click()
    await expect(page.locator('.uni-modal')).toBeHidden()
  }
  await dragInto(false);expect((await api.get('items/'+item.id)).current_space_id).toBe(room.id)
  await tap(page,page.locator('#parent-gate'));await expect(page.locator('#item-'+item.id)).toBeVisible()
  await dragInto(true);await expect.poll(async()=>(await api.get('items/'+item.id)).current_space_id).toBe(cabinet.id)
  // Carry it back through the parent gateway; no implicit updates while hovering.
  await expect(page.locator('#item-'+item.id)).toBeVisible()
  let from=await point(page.locator('#item-'+item.id)),to=await point(page.locator('#parent-gate'))
  await touch(cdp,'touchStart',from);await page.waitForTimeout(430);await touch(cdp,'touchMove',to);await page.waitForTimeout(850)
  await expect(page.locator('.map-crumbs uni-button').last()).toHaveText('书房 ›')
  const r=await page.locator('.child-canvas').boundingBox();await touch(cdp,'touchMove',{x:r.x+r.width*.9,y:r.y+r.height*.85});await touch(cdp,'touchEnd',to);await page.locator('.uni-modal__btn_primary').click()
  await expect.poll(async()=>(await api.get('items/'+item.id)).current_space_id).toBe(room.id)
  for(let i=0;i<18;i++)await api.create('spaces',{name:'测试抽屉'+i,kind:'drawer',parent_id:room.id})
  await page.locator('.nav-entry').filter({hasText:'物品'}).click();await openMap(page);await enter(page,room.id)
  await expect(page.locator('.child-canvas .scene-target')).toHaveCount(19)
  await page.locator('.map-scroll').scrollIntoViewIfNeeded()
  const first=page.locator('.child-canvas .scene-target').nth(1),v=await page.locator('.map-scroll').boundingBox()
  from=await point(first);await touch(cdp,'touchStart',from);await page.waitForTimeout(430);await expect(page.locator('.map-drag-ghost')).toBeVisible();await touch(cdp,'touchMove',{x:v.x+v.width*.32,y:v.y+v.height-15});await page.waitForTimeout(700)
  await expect.poll(()=>page.locator('.map-scroll .uni-scroll-view').evaluateAll(els=>Math.max(...els.map(el=>el.scrollTop)))).toBeGreaterThan(20)
  await cdp.send('Input.dispatchTouchEvent',{type:'touchCancel',touchPoints:[]});await expect(page.locator('.map-drag-ghost')).toHaveCount(0)
  await expect.poll(()=>page.locator('.map-scroll .uni-scroll-view').evaluateAll(els=>Math.max(...els.map(el=>el.scrollTop)))).toBe(0)
  const carried=page.locator('.child-canvas .scene-target').nth(1),carriedId=(await carried.getAttribute('id')).slice(6)
  from=await point(carried);to=await point(page.locator('#parent-gate'))
  await touch(cdp,'touchStart',from);await page.waitForTimeout(430);await touch(cdp,'touchMove',to);await page.waitForTimeout(850)
  await expect(page.locator('.map-crumbs uni-button').last()).toHaveText('我的家 ›')
  const rootBoard=await page.locator('.child-canvas').boundingBox();await touch(cdp,'touchMove',{x:rootBoard.x+rootBoard.width*.85,y:rootBoard.y+rootBoard.height*.8});await touch(cdp,'touchEnd',to)
  await page.locator('.uni-modal__btn_primary').click()
  await expect.poll(async()=>(await api.get('spaces/'+carriedId)).parent_id).toBe(api.home.id)
  await expect(page.locator('.uni-modal')).toBeHidden();await cdp.detach()
  await page.screenshot({path:'test-results/map-long-press.png',fullPage:true})
})

test('batch location change uses selected versions and unassigned registration asks confirmation',async({page})=>{
  const api=await setup(page),room=await api.create('spaces',{name:'书房',kind:'room',parent_id:api.home.id})
  const first=await api.create('items',{name:'批量钥匙一',idempotency_key:randomUUID()}),second=await api.create('items',{name:'批量钥匙二',idempotency_key:randomUUID()})
  await page.locator('.nav-entry').filter({hasText:'家庭地图'}).click();await page.locator('.nav-entry').filter({hasText:'物品'}).click()
  await button(page,'批量修改地点').click();await page.getByText('批量钥匙一',{exact:true}).click();await page.getByText('批量钥匙二',{exact:true}).click()
  await expect(page.locator('.batch-panel')).toContainText('已选择 2 件')
  await page.locator('.batch-panel .picker-value').click();await page.locator('.uni-picker-toggle .uni-picker-view-content').getByText('我的家 / 书房',{exact:true}).click();await page.locator('.uni-picker-toggle .uni-picker-action-confirm').click()
  await button(page,'移动所选物品').click();await page.locator('.uni-modal__btn_primary').click()
  await expect.poll(async()=>(await api.get('items/'+first.id)).current_space_id).toBe(room.id)
  expect((await api.get('items/'+second.id)).current_space_id).toBe(room.id)
  await button(page,'手动登记').click();await input(page,'例如：黑色转接头').fill('暂时不定位的物品');await button(page,'保存物品').click()
  await expect(page.locator('.uni-modal')).toContainText('暂不指定位置')
  await page.locator('.uni-modal__btn_default').click();await expect(page.getByText('收好一件小物',{exact:true})).toBeVisible()
  await page.setViewportSize({width:320,height:760});expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBeTruthy()
})
