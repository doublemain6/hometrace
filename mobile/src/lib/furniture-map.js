export const furnitureIcons = { cabinet: '柜子/抽屉', desk: '桌子', bed: '床', sofa: '沙发', box: '收纳盒', shelf: '置物架/隔层', room: '房间/区域' }

export function iconFor(space) {
  const name = space.name || ''
  if (/抽屉|柜/.test(name)) return 'cabinet'
  if (/桌/.test(name)) return 'desk'
  if (/床/.test(name)) return 'bed'
  if (/沙发|椅/.test(name)) return 'sofa'
  if (/架|隔层|层板/.test(name) || space.kind === 'shelf') return 'shelf'
  if (/箱|盒|篮|筐|袋/.test(name) || space.kind === 'container') return 'box'
  return ['home', 'room'].includes(space.kind) ? 'room' : 'cabinet'
}

export function arrange(children, saved = []) {
  const byId = new Map(saved.map(p => [p.space_id, p]))
  const rows = Math.max(1, Math.ceil(children.length / 3))
  return children.map((space, index) => {
    const old = byId.get(space.id)
    return old ? { ...old } : { space_id: space.id, x: (index % 3) * 50, y: rows === 1 ? 50 : Math.floor(index / 3) * 100 / (rows - 1), icon: iconFor(space) }
  })
}

export const tileStyle = placement => ({ left: (12.5 + placement.x * .75) + '%', top: (12.5 + placement.y * .75) + '%' })
export function ancestors(spaces, id) {
  const result = [], seen = new Set()
  let node = spaces.find(s => s.id === id)
  while (node && !seen.has(node.id)) {
    result.unshift(node); seen.add(node.id)
    node = spaces.find(s => s.id === node.parent_id)
  }
  return result
}
