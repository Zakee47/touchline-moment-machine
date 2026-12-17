import assert from 'node:assert/strict'
import test from 'node:test'
import { parseVideoUrl, syncPlan, syncTarget } from './footage.js'

test('accepts a direct media URL, watch link, shortened link, and embed URL', () => {
  const id = 'e7c2GFMzmvU'
  for (const url of [
    `https://www.youtube.com/watch?v=${id}`, `https://youtu.be/${id}`,
    `https://www.youtube-nocookie.com/embed/${id}`,
  ]) assert.deepEqual(parseVideoUrl(url), { type: 'youtube', id })
  assert.deepEqual(parseVideoUrl(' https://example.com/feed.mp4 '), { type: 'video', url: 'https://example.com/feed.mp4' })
})

test('rejects empty, credentialed, unsupported and invalid provider URLs', () => {
  for (const url of ['', 'javascript:alert(1)', 'https://name:password@example.com/video', 'https://youtube.com/watch?v=x']) {
    assert.throws(() => parseVideoUrl(url), Error)
  }
})

test('uses offset, rate-aware drift correction and exact pause seeks', () => {
  assert.deepEqual(syncPlan(120, -110, 60, 9.9, true, 1), { time: 10, inRange: true, play: true, seek: false })
  assert.deepEqual(syncPlan(120, -110, 60, 9.9, false, 1), { time: 10, inRange: true, play: false, seek: true })
  assert.deepEqual(syncPlan(10, 0, 60, 8.5, true, 4), { time: 10, inRange: true, play: true, seek: true })
})

test('clamps outside a clip and does not play when the match clock is out of range', () => {
  assert.deepEqual(syncTarget(2, -4, 60), { time: 0, inRange: false })
  assert.deepEqual(syncPlan(75, 1, 60, 10, true, 1), { time: 60, inRange: false, play: false, seek: true })
  assert.deepEqual(syncTarget(75, 1, 0), { time: 76, inRange: true })
})
