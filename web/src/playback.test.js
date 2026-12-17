import assert from 'node:assert/strict'
import test from 'node:test'
import { anatomyViewerUrl, clock, getFrame, getImpactContext, interpolate, matchSeconds, movementVector, percentOfPsv99, scoringRow, watchlist } from './playback.js'
import { readFileSync } from 'node:fs'

test('anatomy uses zero-based viewer tiers with a low-load fallback for unscored frames', () => {
  for (const [tier, index] of [[null, 0], [0, 0], [1, 0], [2, 1], [3, 2], [4, 3]]) {
    assert.equal(anatomyViewerUrl(tier), `/anatomy.html?tier=${index}&cam=decel`)
  }
})

const frames = [
  { t: 0, p: 1, ball: [0, 2, 4], players: [[7, 0, 0, 8, 85, 4]] },
  { t: 0.5, p: 1, ball: [2, 4, 6], players: [[7, 4, -2, null, null, null]] },
  { t: 1, p: 1, ball: [4, 6, 8], players: [] },
  { t: 1.1, p: 2, ball: [0, 0, null], players: [] },
]

test('interpolates spatial values without changing the tier between observed frames', () => {
  const frame = interpolate(frames, 0.25)
  assert.deepEqual(frame.players, [[7, 2, -1, 8, 85, 4]])
  assert.deepEqual(frame.ball, [1, 3, 5])
  assert.equal(interpolate(frames, 0.495).players[0][1], 3.96)
  assert.equal(getFrame(frames, 0.5), frames[1])
})

test('does not interpolate across halves and resets the display match clock', () => {
  assert.deepEqual(interpolate(frames, 1.05), frames[2])
  assert.equal(clock(matchSeconds(frames, 1.1)), '45:00')
})

test('empty feed and null observations are handled without invented values', () => {
  assert.equal(interpolate([], 0), null)
  assert.deepEqual(interpolate(frames, 0.5).players[0].slice(3), [null, null, null])
})

test('converts live speed to a percentage of season PSV99 in km/h', () => {
  assert.equal(percentOfPsv99(8.2, 27.8), 106)
  assert.equal(percentOfPsv99(null, 27.8), null)
  assert.equal(percentOfPsv99(8.2, 0), null)
})

test('uses nearby scored samples to estimate direction without crossing periods', () => {
  const scored = [{ ...frames[1], players: [[7, 4, -2, 8, 80, 4]] }]
  const feed = [frames[0], ...scored, frames[2], frames[3]]
  assert.deepEqual(movementVector(feed, 0, 7), [8, -4])
  assert.deepEqual(movementVector(feed, 0.5, 7), [8, -4])
  assert.equal(movementVector(frames, 0, 7), null)
  assert.equal(movementVector(frames, 0, null), null)
  assert.equal(movementVector([], 0, 7), null)
  assert.equal(movementVector([{ ...frames[0] }, { ...scored[0], p: 2 }], 0, 7), null)
  const twoSided = [
    { ...frames[0], players: [[7, 0, 0, null, null, null]] },
    scored[0],
    { ...frames[2], players: [[7, 6, -3, null, null, null]] },
  ]
  assert.deepEqual(movementVector(twoSided, 0.5, 7), [6, -3])
  twoSided[2].players[0][1] = 0
  assert.equal(movementVector(twoSided, 0.5, 7), null)
})

test('impact context ignores teammates and missing exposure', () => {
  const ids = new Map([[7, {team_id: 1}], [8, {team_id: 1}], [9, {team_id: 2}]])
  const run = [
    {t: 0, p: 1, players: [[7, 0, 0, 8]]},
    {t: 0.5, p: 1, players: [[7, 4, 0, 6], [8, 4.1, 0], [9, 4, 1]]},
    {t: 1, p: 1, players: [[7, 4, 2, 4]]},
  ]
  assert.deepEqual(getImpactContext(run, 0.5, 7, ids), {nearest_opponent_m: 1, acceleration: -4, cut_acceleration: 8})
  assert.deepEqual(getImpactContext([], 0.5, 7, ids), {})
  assert.deepEqual(getImpactContext(run, 0.5, 99, ids), {})
})

test('Valadon at 25:23 retains his own workload between frames, not the featured player’s', () => {
  const match = JSON.parse(readFileSync(new URL('../../data/match_summary.json', import.meta.url)))
  const frames = JSON.parse(readFileSync(new URL('../../data/playback_frames.json', import.meta.url)))
  const player = match.players.find(p => p.name === 'J. Valadon')
  const sample = interpolate(frames, 1523.25).players.find(row => row[0] === player.id)
  assert.deepEqual(sample.slice(4, 6), [75, 3])
  assert.deepEqual(scoringRow(sample, player, { acceleration: 0, nearest_opponent_m: 2 }), {
    ...player.season_baselines, player_id: player.id, speed: 3.9831414, acceleration: -7.635803,
    hsr_distance_60s: 1.2217646, sprint_distance_60s: 0, hard_decels_60s: 2, nearest_opponent_m: 2,
  })
})

test('White 2 frame 206: both markers and the workload flag use the same observation', () => {
  const { summary, frames } = JSON.parse(readFileSync(new URL('../public/soccertrack/clip.json', import.meta.url)))
  const roster = new Map(summary.players.map(p => [p.id, p]))
  const frame = frames[205]
  assert.equal(getFrame(frames, summary.key_moments[1].t), frame)
  const rows = watchlist(frames, frame, roster)
  assert.equal(rows.length, 22)
  assert.equal(rows[0].player.name, 'White 2')
  assert.equal(rows[0].score, 85)
  assert.deepEqual(scoringRow(frame.players.find(r => r[0] === 102), roster.get(102), {}),
    summary.key_moments[1].kinematics)
  assert.equal(rows[0].possibleContact, true)
  assert.ok(rows[0].delta > 0)
  assert.ok(Math.abs(getImpactContext(frames, frame.t, 102, roster).acceleration + 5.162) < .01)
})

test('contact needs both an opponent and a speed drop within the same half', () => {
  const roster = new Map([[1,{ team_id: 0 }],[2,{ team_id: 0 }],[3,{ team_id: 1 }]])
  const before = { t: 0, p: 1, players: [[1, 0, 0, 8]] }
  const now = { t: .5, p: 1, players: [[1, 0, 0, 5, 80], [2, 1, 0, 0, 10]] }
  const first = () => watchlist([before, now], now, roster)[0]
  assert.equal(first().possibleContact, false)
  now.players[1][0] = 3
  assert.equal(first().possibleContact, true)
  before.p = 2
  assert.equal(first().possibleContact, false)
  before.p = 1
  before.players[0][3] = 5
  assert.equal(first().possibleContact, false)
})
