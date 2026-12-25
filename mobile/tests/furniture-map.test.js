import test from 'node:test'
import assert from 'node:assert/strict'
import { ancestors, arrange, iconFor, tileStyle } from '../src/lib/furniture-map.js'
import { arrange as webArrange, iconFor as webIcon } from '../../web/src/lib/furniture-map.js'

test('map preserves saved placements by ID after rename/reorder, discards removed furniture and lays out new children', () => {
  const children = [{ id: 'new', name: '书桌', kind: 'furniture' }, { id: 'saved', name: '改名的柜子', kind: 'furniture' }]
  const stored = [{ space_id: 'saved', x: 77, y: 33, icon: 'shelf' }, { space_id: 'removed', x: 0, y: 0, icon: 'box' }]
  const result = arrange(children, stored)
  assert.deepEqual(result, webArrange(children, stored))
  assert.equal(result[0].icon, 'desk')
  assert.deepEqual(result[1], stored[0])
  result[1].x = 99
  assert.equal(stored[0].x, 77)
  assert.deepEqual(tileStyle({ x: 0, y: 100 }), { left: '12.5%', top: '87.5%' })
})

test('furniture appearance and search deep-link ancestry agree across clients', () => {
  for (const [name, kind, icon] of [['书柜', 'room', 'cabinet'], ['书桌', 'furniture', 'desk'], ['床', 'furniture', 'bed'], ['沙发', 'furniture', 'sofa'], ['收纳盒', 'container', 'box'], ['第二隔层', 'shelf', 'shelf'], ['客厅', 'room', 'room']]) {
    assert.equal(iconFor({ name, kind }), icon)
    assert.equal(webIcon({ name, kind }), icon)
  }
  const tree = [{ id: 'room', parent_id: '' }, { id: 'cabinet', parent_id: 'room' }, { id: 'drawer', parent_id: 'cabinet' }]
  assert.deepEqual(ancestors(tree, 'drawer').map(s => s.id), ['room', 'cabinet', 'drawer'])
})
