// 保留后端 kind 契约；类型只是提示，不限制用户跳级或嵌套收纳。
export const spaceLabels = { home: '地点', room: '房间/区域', furniture: '家具', container: '收纳容器', drawer: '抽屉', shelf: '隔层' }

export function suggestSpaceKind(name, parentKind = '') {
  const value = String(name || '').trim()
  if (/抽屉/.test(value)) return 'drawer'
  if (/隔层|层板|第[一二三四五六七八九十\d]+层|[上下中]层/.test(value)) return 'shelf'
  if (/箱|盒|篮|筐|袋/.test(value)) return 'container'
  if (/柜|桌|书架|货架|置物架|床|沙发|椅/.test(value)) return 'furniture'
  if (/房|卧室|客厅|厨房|餐厅|阳台|卫生间|浴室|走廊|玄关|区域/.test(value)) return 'room'
  if (!parentKind && /家|住宅|公寓|住处|办公室|宿舍/.test(value)) return 'home'
  return { home: 'room', room: 'furniture', furniture: 'shelf', container: 'shelf', drawer: 'container', shelf: 'container' }[parentKind] || 'home'
}
