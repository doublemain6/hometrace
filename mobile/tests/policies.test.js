import test from 'node:test'
import assert from 'node:assert/strict'
import { formFrom, itemPayload, normalizeEndpoint, privateMedia, validateBox } from '../src/lib/policies.js'

test('server addresses permit private development hosts, require HTTPS for public services and reject credential/query injection', () => {
  assert.equal(normalizeEndpoint(' http://192.168.1.8:8002/ '), 'http://192.168.1.8:8002/api/v1')
  assert.equal(normalizeEndpoint('http://10.0.2.2:8002/api/v1'), 'http://10.0.2.2:8002/api/v1')
  assert.equal(normalizeEndpoint('https://example.com/api/v1/'), 'https://example.com/api/v1')
  assert.equal(normalizeEndpoint('/api/v1', true), '/api/v1')
  for (const value of ['http://example.com', 'https://name:secret@example.com', 'https://example.com?token=abc', 'https://example.com/#token', 'javascript:alert(1)', 'http://127.0.0.1:99999', '/api/v1', 'https://example.com/other']) {
    assert.throws(() => normalizeEndpoint(value), value)
  }
})

test('crop ranges preserve real percent coordinates and reject empty, inverted or non-finite ranges', () => {
  assert.deepEqual(validateBox([0, '25.5', 50, 100]), [0, .255, .5, 1])
  for (const box of [[50, 0, 50, 100], [80, 0, 20, 100], ['', 0, 100, 100], [0, NaN, 100, 100], [0, 0, 101, 100]]) assert.throws(() => validateBox(box))
})

test('item payload validates integer quantities and explicitly clears optional fields on edit', () => {
  const form = formFrom({ name: ' 电池 ', quantity: 2, colors: ['red'], tags: ['常用'], current_space_id: 'space-id' })
  form.tags = '常用， 数码,常用'; form.current_space_id = ''
  assert.deepEqual(itemPayload(form), { name: '电池', category: null, colors: ['red'], shape: null, tags: ['常用', '数码'], description: null, quantity: 2, unit: '个', current_space_id: null })
  for (const quantity of ['', 0, -1, '1.2', '1x', 2147483648]) assert.throws(() => itemPayload({ ...form, quantity }))
})

test('only strict private media paths may receive the household credential', () => {
  assert.equal(privateMedia('/api/v1/photos/abcdef-1234/content'), true)
  for (const src of ['https://other.test/api/v1/photos/abc/content', '//other.test/api/v1/photos/abc/content', '/api/v1/photos/abc/content?token=secret', '/api/v1/photos/../content']) assert.equal(privateMedia(src), false)
})
