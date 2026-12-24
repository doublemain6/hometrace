import test from 'node:test'
import assert from 'node:assert/strict'
import { clearSession, keyFor, mediaPath, request, session, setEndpoint, setSession, uploadPhoto } from '../src/lib/client.js'

function login() {
  globalThis.uni = { getStorageSync: () => '', setStorageSync() {}, removeStorageSync() {}, reLaunch(options) { options.complete?.() } }
  clearSession(); setEndpoint('https://home.example.test/api/v1')
  setSession({ access_token: 'synthetic-test-token', expires_in: 1800, user: { household_id: 'test-household' } })
}

test('late API response is discarded after switching server; new session stays untouched', async () => {
  login()
  let complete
  uni.request = options => { complete = options.success; assert.equal(options.header.Authorization, 'Bearer synthetic-test-token') }
  const pending = request('/items')
  setEndpoint('https://second.example.test')
  setSession({ access_token: 'new-test-token', expires_in: 1800, user: { household_id: 'other-household' } })
  complete({ statusCode: 401, data: {} })
  await assert.rejects(pending, error => error.status === -1)
  assert.equal(session.token, 'new-test-token')
})

test('authentication failure clears local state and redirects; login failure does not carry a token', async () => {
  login()
  let launched = ''
  uni.reLaunch = options => { launched = options.url; options.complete?.() }
  uni.request = options => options.success({ statusCode: 401, data: { error: { message: '登录过期' } } })
  await assert.rejects(request('/items'), error => error.status === 401)
  assert.equal(session.token, '')
  assert.equal(launched, '/pages/auth/index')
  uni.request = options => { assert.equal(options.header.Authorization, undefined); options.success({ statusCode: 401, data: {} }) }
  await assert.rejects(request('/auth/login', { publicRequest: true, method: 'POST', body: {} }))
})

test('native photo upload attaches bearer without overriding multipart boundary and parses errors', async () => {
  login()
  uni.uploadFile = options => {
    assert.equal(options.name, 'file'); assert.equal(options.filePath, '/temporary/camera.jpg')
    assert.equal(options.header.Authorization, 'Bearer synthetic-test-token')
    assert.equal(options.header['Content-Type'], undefined)
    options.success({ statusCode: 201, data: '{"id":"photo-id"}' })
  }
  assert.deepEqual(await uploadPhoto('/temporary/camera.jpg'), { id: 'photo-id' })
  uni.uploadFile = options => options.success({ statusCode: 413, data: '{"error":{"message":"照片过大"}}' })
  await assert.rejects(uploadPhoto('/temporary/camera.jpg'), /照片过大/)
})

test('private photos download with bearer, cache within session and never attach credentials to external URLs', async () => {
  login()
  let calls = 0
  const src = '/api/v1/photo-crops/abcdef-1234/content'
  uni.downloadFile = options => { calls++; assert.equal(options.header.Authorization, 'Bearer synthetic-test-token'); options.success({ statusCode: 200, tempFilePath: '/temporary/crop.jpg' }) }
  assert.equal(await mediaPath(src), '/temporary/crop.jpg')
  assert.equal(await mediaPath(src), '/temporary/crop.jpg')
  assert.equal(await mediaPath('https://legacy.example.test/image.jpg'), 'https://legacy.example.test/image.jpg')
  assert.equal(await mediaPath('//untrusted.example.test/image.jpg'), '')
  assert.equal(calls, 1)
  setSession({ access_token: 'synthetic-test-token', expires_in: 1800, user: {} })
  await mediaPath(src)
  assert.equal(calls, 2)
})

test('idempotency keys survive network retries and reset across households', () => {
  login()
  const payload = { candidate_ids: ['one'], expected_version: 1 }
  const key = keyFor('confirm:job', payload)
  assert.equal(keyFor('confirm:job', payload), key)
  assert.notEqual(keyFor('confirm:job', { ...payload, expected_version: 2 }), key)
  clearSession()
  assert.notEqual(keyFor('confirm:job', payload), key)
})
