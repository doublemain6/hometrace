import { test, expect } from '@playwright/test'
import { randomUUID } from 'node:crypto'

const password = 'Browser-test-only-2026'

async function register(page, household = '测试小家') {
  const username = `web_${randomUUID().replaceAll('-', '').slice(0, 16)}`
  await page.goto('/login')
  await page.getByRole('button', { name: '创建账号', exact: true }).click()
  await page.getByLabel('用户名', { exact: true }).fill(username)
  await page.getByLabel('密码', { exact: true }).fill(password)
  await page.getByLabel('家庭名称', { exact: true }).fill(household)
  await page.getByRole('button', { name: '创建账号并进入', exact: true }).click()
  await expect(page.getByRole('heading', { name: '物品清单.' })).toBeVisible()
  return username
}

test('register, reload, logout, and login with real account', async ({ page }) => {
  const username = await register(page)
  await expect(page.getByRole('heading', { name: '给第一件物品一个归处' })).toBeVisible()
  await page.reload()
  await expect(page.getByRole('heading', { name: '物品清单.' })).toBeVisible()
  await page.getByRole('button', { name: '退出登录' }).click()
  await expect(page.getByRole('heading', { name: '欢迎回家' })).toBeVisible()
  await page.getByLabel('用户名', { exact: true }).fill(username)
  await page.getByLabel('密码', { exact: true }).fill('incorrect-password')
  await page.getByRole('button', { name: '登录寻家' }).click()
  await expect(page.getByRole('alert')).toContainText('用户名或密码不正确')
  await page.getByLabel('密码', { exact: true }).fill(password)
  await page.getByRole('button', { name: '登录寻家' }).click()
  await expect(page.getByRole('heading', { name: '物品清单.' })).toBeVisible()
})

test('integrated map creates nested rooms and opens existing item editor', async ({page}) => {
  await register(page)
  await page.getByRole('link',{name:'家庭地图',exact:true}).click()
  await page.getByRole('button',{name:'新增下级空间',exact:true}).click()
  await page.getByRole('dialog').getByLabel('空间名称').fill('书房')
  await page.getByRole('dialog').getByRole('button',{name:'保存空间'}).click()
  await expect(page.getByRole('dialog')).toHaveCount(0)
  await page.getByRole('button',{name:'查看位置 书房',exact:true}).dblclick({delay:90})
  await expect(page.locator('.map-scene h2')).toHaveText('书房')
  await page.getByRole('button',{name:'新增下级空间',exact:true}).click()
  await page.getByRole('dialog').getByLabel('空间名称').fill('书柜')
  await page.getByRole('dialog').getByRole('button',{name:'保存空间'}).click()
  await expect(page.getByRole('dialog')).toHaveCount(0)
  const token=await page.evaluate(()=>sessionStorage.getItem('hometrace.access-token')),headers={Authorization:'Bearer '+token}
  const tree=await(await page.request.get('/api/v1/spaces/tree',{headers})).json(),room=tree[0].children[0]
  expect(room.children[0].kind).toBe('furniture')
  const record=await(await page.request.post('/api/v1/items',{headers,data:{name:'地图钥匙',current_space_id:room.id,idempotency_key:randomUUID()}})).json()
  await page.locator('.map-breadcrumbs button').last().click()
  await expect(page.locator('.map-item')).toContainText('地图钥匙')
  await page.locator('.map-item').getByRole('link',{name:'编辑',exact:true}).click()
  await expect(page.getByRole('dialog')).toBeVisible()
  await page.getByRole('dialog').getByLabel(/物品名称/).fill('地图备用钥匙')
  await page.getByRole('button',{name:'保存物品',exact:true}).click()
  await expect(page.getByRole('heading',{name:'地图备用钥匙',exact:true})).toBeVisible()
  expect((await(await page.request.get('/api/v1/items/'+record.id,{headers})).json()).version).toBe(1)
  expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBeTruthy()
})
test('batch changes place for selected inventory and warns before unassigned save',async({page})=>{
  await register(page)
  const token=await page.evaluate(()=>sessionStorage.getItem('hometrace.access-token')),headers={Authorization:'Bearer '+token}
  const root=(await(await page.request.get('/api/v1/spaces/tree',{headers})).json())[0]
  const room=await(await page.request.post('/api/v1/spaces',{headers,data:{name:'目标书房',parent_id:root.id}})).json()
  for(const name of ['批量一','批量二'])await page.request.post('/api/v1/items',{headers,data:{name,idempotency_key:randomUUID()}})
  await page.reload()
  await page.getByRole('button',{name:'批量修改地点'}).click()
  await page.getByRole('checkbox',{name:'选择批量一',exact:true}).check()
  await page.getByRole('checkbox',{name:'选择批量二',exact:true}).check()
  await page.getByLabel('统一移动到').selectOption(room.id)
  page.once('dialog',d=>d.accept())
  await page.getByRole('button',{name:'移动所选物品'}).click()
  await expect(page.getByRole('status')).toContainText('位置已批量更新')
  const records=await(await page.request.get('/api/v1/items',{headers})).json()
  expect(records.results.every(i=>i.current_space_id===room.id)).toBeTruthy()
  await page.getByRole('button',{name:'登记物品',exact:true}).click()
  await page.getByRole('dialog').getByLabel(/物品名称/).fill('未指定测试')
  page.once('dialog',async d=>{expect(d.message()).toContain('暂不指定位置');await d.dismiss()})
  await page.getByRole('button',{name:'保存物品'}).click()
  await expect(page.getByRole('dialog')).toBeVisible()
})

test('moving workflow reuses photo candidates and updates only confirmed existing items', async ({ page }) => {
  await register(page)
  const token = await page.evaluate(() => sessionStorage.getItem('hometrace.access-token')), headers = { Authorization:'Bearer ' + token }
  const homes = await (await page.request.get('/api/v1/spaces/tree', {headers})).json()
  const created = []
  for (const name of ['红色盒子','剪刀']) {
    created.push(await (await page.request.post('/api/v1/items', { headers, data:{ name, quantity:name==='红色盒子'?2:1,
      colors:['red'], shape:'方形', current_space_id:homes[0].id, idempotency_key:randomUUID() } })).json())
  }
  await page.getByRole('link',{name:'搬家核验',exact:true}).click()
  await page.getByRole('button',{name:'创建搬家清单',exact:true}).click()
  await expect(page.locator('.workflow-stats')).toContainText('清单 2')
  await page.getByRole('link',{name:'拍照核验这批物品'}).click()
  const image = await page.evaluate(() => {
    const canvas=document.createElement('canvas');canvas.width=120;canvas.height=80
    canvas.getContext('2d').fillRect(0,0,120,80);return canvas.toDataURL('image/png').split(',')[1]
  })
  await page.getByLabel('选择上传照片').setInputFiles({name:'moving-test.png',mimeType:'image/png',buffer:Buffer.from(image,'base64')})
  await page.getByRole('button',{name:'开始手动框选'}).click()
  await page.getByRole('button',{name:'框选第一件物品'}).click()
  const editor=page.getByRole('dialog',{name:'框选一件物品'})
  await editor.getByLabel(/物品名称/).fill('红色盒子')
  for (const [label,value] of [['左边界百分比','0'],['上边界百分比','0'],['右边界百分比','100'],['下边界百分比','100']]) {
    await editor.getByRole('spinbutton',{name:label}).fill(value)
  }
  await editor.getByRole('button',{name:'保存候选'}).click()
  await page.getByRole('button',{name:'提交搬家核验 1 件'}).click()
  const entry=page.locator('.moving-entry').filter({hasText:'红色盒子'})
  await expect(entry).toContainText('照片候选')
  await expect(entry).toContainText('旧清单数量 2')
  const first=created[0]
  expect((await (await page.request.get('/api/v1/items/'+first.id,{headers})).json()).current_space_id).toBe(homes[0].id)
  page.once('dialog',dialog=>dialog.accept())
  await entry.getByRole('button',{name:'已找到，确认新位置'}).click()
  await expect(entry).toContainText('已找到并更新')
  expect((await (await page.request.get('/api/v1/items',{headers})).json()).total).toBe(2)
  const remaining=page.locator('.moving-entry').filter({hasText:'剪刀'})
  await expect(remaining).toContainText('待核验')
  page.once('dialog',dialog=>dialog.accept())
  await remaining.getByRole('button',{name:'没有搬走'}).click()
  await expect(remaining).toContainText('未搬走')
  page.once('dialog',dialog=>dialog.accept())
  await page.getByRole('button',{name:'完成本次搬家'}).click()
  await expect(page.locator('.pill').getByText('已完成',{exact:true})).toBeVisible()
  expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true)
  await page.screenshot({path:test.info().outputPath('moving-workflow.png'),fullPage:true})
  await page.getByRole('link',{name:'智能找物',exact:true}).click()
  await page.getByLabel('想找什么？').fill('红色盒子')
  await page.getByRole('button',{name:'按名称查找'}).click()
  await expect(page.getByRole('heading',{name:'找到 1 件档案'})).toBeVisible()
  await page.getByRole('link',{name:'在地图中定位'}).click()
  await expect(page.locator('.map-detail')).toContainText('红色盒子')
})

test('invalid session returns to login and no prior household data leaks', async ({ page }) => {
  await register(page, '第一个家庭')
  await page.getByRole('button', { name: '登记物品', exact: true }).click()
  const dialog = page.getByRole('dialog', { name: '登记一件物品' })
  await dialog.getByLabel(/物品名称/).fill('第一个家庭的专属物品')
  page.once('dialog',d=>d.accept())
  await dialog.getByRole('button', { name: '保存物品' }).click()
  await expect(page.getByRole('heading', { name: '第一个家庭的专属物品', exact: true })).toBeVisible()
  await page.getByRole('button', { name: '退出登录' }).click()
  await register(page, '第二个家庭')
  await expect(page.getByRole('heading', { name: '给第一件物品一个归处' })).toBeVisible()
  await expect(page.getByText('第一个家庭的专属物品', { exact: true })).toHaveCount(0)
  await page.evaluate(() => sessionStorage.setItem('hometrace.access-token', 'invalid-session'))
  await page.reload()
  await expect(page.getByRole('heading', { name: '欢迎回家' })).toBeVisible()
})

test('upload two views, crop candidates, resume, merge and confirm a private avatar', async ({ page }) => {
  await register(page)
  await page.goto('/registration')
  const data = await page.evaluate(() => {
    const canvas = document.createElement('canvas'); canvas.width = 300; canvas.height = 200
    const context = canvas.getContext('2d')
    context.fillStyle = '#e92c35'; context.fillRect(0, 0, 150, 200)
    context.fillStyle = '#2869d3'; context.fillRect(150, 0, 150, 200)
    return canvas.toDataURL('image/png').split(',')[1]
  })
  const image = Buffer.from(data, 'base64')
  await page.getByLabel('选择上传照片').setInputFiles([
    { name: 'front.png', mimeType: 'image/png', buffer: image },
    { name: 'side.png', mimeType: 'image/png', buffer: image },
  ])
  await expect(page.getByAltText('已上传照片 2')).toBeVisible()
  await expect(page.getByRole('button', { name: 'AI 识别候选' })).toBeDisabled()
  await page.getByRole('button', { name: '开始手动框选' }).click()
  await page.getByRole('button', { name: '框选第一件物品' }).click()

  async function fillCandidate(name, photoIndex) {
    const dialog = page.getByRole('dialog', { name: '框选一件物品' })
    await dialog.getByLabel('来源照片').selectOption({ index: photoIndex })
    const surface = dialog.locator('.crop-surface')
    await expect(surface.locator('img')).toBeVisible()
    await surface.scrollIntoViewIfNeeded()
    const bounds = await surface.boundingBox()
    await page.mouse.move(bounds.x + bounds.width * .05, bounds.y + bounds.height * .05)
    await page.mouse.down()
    await page.mouse.move(bounds.x + bounds.width * .45, bounds.y + bounds.height * .9, { steps: 5 })
    await page.mouse.up()
    for (const [label, value] of [['左边界百分比', '0'], ['上边界百分比', '0'], ['右边界百分比', '50'], ['下边界百分比', '100']]) {
      const input = dialog.getByRole('spinbutton', { name: label })
      await input.fill(value); await input.press('Tab')
    }
    await dialog.getByLabel(/物品名称/).fill(name)
    await dialog.getByLabel('类别', { exact: true }).fill('收纳')
    await dialog.getByRole('checkbox', { name: '红色', exact: true }).check()
    await dialog.getByRole('button', { name: '保存候选' }).click()
    await expect(page.getByRole('heading', { name, exact: true })).toBeVisible()
  }
  await fillCandidate('红盒正面', 0)
  const taskUrl = page.url()
  await page.getByRole('link', { name: '物品清单', exact: true }).click()
  await expect(page.getByRole('heading', { name: '给第一件物品一个归处' })).toBeVisible()
  await page.goto(taskUrl)
  await expect(page.getByRole('heading', { name: '红盒正面', exact: true })).toBeVisible()
  await page.getByRole('button', { name: '框选物品', exact: true }).click()
  await fillCandidate('红盒侧面', 1)
  await page.getByRole('button', { name: '合并为同一物品' }).click()
  await expect(page.getByText('已合并 2 个角度', { exact: false })).toBeVisible()
  await expect(page.locator('.candidate-card')).toHaveCount(1)
  await page.screenshot({ path: test.info().outputPath('photo-candidates.png'), fullPage: true })
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true)
  page.once('dialog',d=>d.accept())
  await page.getByRole('button', { name: '确认入库 1 件' }).click()
  await expect(page.getByRole('heading', { name: '1 件物品已入库' })).toBeVisible()
  await page.reload()
  await expect(page.getByRole('heading', { name: '1 件物品已入库' })).toBeVisible()
  await page.getByRole('link', { name: '查看物品清单' }).click()
  const avatar = page.getByAltText('红盒正面', { exact: true })
  await expect(avatar).toBeVisible()
  await expect(avatar).toHaveJSProperty('naturalWidth', 150)
  await expect(page.locator('.item-card')).toHaveCount(1)
  await page.screenshot({ path: test.info().outputPath('photo-avatar.png'), fullPage: true })
})
