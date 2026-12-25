import test from 'node:test'
import assert from 'node:assert/strict'
import { spaceLabels, suggestSpaceKind } from '../src/lib/spaces.js'
import { spaceLabels as webLabels, suggestSpaceKind as webSuggest } from '../../web/src/lib/spaces.js'

test('space suggestions distinguish rooms, furniture and small storage while retaining the API contract on both clients', () => {
  assert.deepEqual(Object.keys(spaceLabels), ['home', 'room', 'furniture', 'container', 'drawer', 'shelf'])
  assert.deepEqual(spaceLabels, webLabels)
  for (const [name, parent, expected] of [
    ['柜子', 'room', 'furniture'], ['柜子', 'home', 'furniture'], ['书柜', 'room', 'furniture'],
    ['左侧抽屉', 'furniture', 'drawer'], ['柜子第二层', 'furniture', 'shelf'],
    ['桌上收纳盒', 'furniture', 'container'], ['工具箱', 'room', 'container'],
    ['书房', 'home', 'room'], ['厨房', '', 'room'], ['宿舍', '', 'home'],
    ['', '', 'home'], ['', 'home', 'room'], ['', 'room', 'furniture'], ['', 'furniture', 'shelf'],
  ]) {
    assert.equal(suggestSpaceKind(name, parent), expected, name + '/' + parent)
    assert.equal(webSuggest(name, parent), expected, name + '/' + parent)
  }
})
