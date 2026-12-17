export const tiers = [
  { label: 'Unscored', color: '#9eacb2' },
  { label: 'Nominal', color: '#00a558' },
  { label: 'Elevated', color: '#e4b522' },
  { label: 'High', color: '#f58e3a' },
  { label: 'Red zone', color: '#f53b3a' },
]

export function anatomyViewerUrl(tier) {
  const index = Math.max(0, Math.min(3, (tier ?? 0) - 1))
  return `/anatomy.html?tier=${index}&cam=decel`
}

export function frameIndex(frames, t) {
  if (!frames.length) return -1
  let lower = 0
  let upper = frames.length - 1
  while (lower < upper) {
    const mid = Math.ceil((lower + upper) / 2)
    if (frames[mid].t <= t) lower = mid
    else upper = mid - 1
  }
  return lower
}

export function getFrame(frames, t) {
  return frames[frameIndex(frames, t)] ?? null
}

export function watchlist(frames, active, roster) {
  if (!active) return []
  const histories = new Map()
  // Sample at half-second intervals so both replays use the same time windows.
  for (let n = 1; n <= 20; n++) {
    const prior = getFrame(frames, active.t - n / 2 + 0.01)
    if (prior.p !== active.p || Math.abs(active.t - prior.t - n / 2) > 0.04) break
    for (const [id, , , speed, score] of prior.players) {
      if (!histories.has(id)) histories.set(id, [])
      histories.get(id).push({ n, speed, score })
    }
  }
  return active.players.map(([id, x, y, speed, score, tier]) => {
    const history = histories.get(id) ?? []
    const previous = history.filter(row => row.score != null)
    const mean = previous.length >= 4 ? previous.reduce((sum, row) => sum + row.score, 0) / previous.length : null
    const recentSpeed = history.find(row => row.n === 1)?.speed
    const drop = recentSpeed != null && speed != null ? recentSpeed - speed : null
    const player = roster.get(id)
    let distance = Infinity
    for (const [other, a, b] of active.players) {
      const opponent = roster.get(other)
      if (opponent && player && opponent.team_id !== player.team_id) distance = Math.min(distance, Math.hypot(x - a, y - b))
    }
    const possibleContact = distance <= 2 && drop >= 1.5
    const delta = score != null && mean != null ? Math.round(score - mean) : null
    return { player, id, speed, score, tier, drop, distance, possibleContact, delta }
  }).sort((a,b) => (b.score ?? -1) - (a.score ?? -1) || (b.delta ?? 0) - (a.delta ?? 0))
}

export function interpolate(frames, t) {
  const index = frameIndex(frames, t)
  const a = frames[index]
  if (!a) return null
  const b = frames[index + 1]
  if (!b || b === a || a.p !== b.p || b.t - a.t > 0.51) return a
  const mix = Math.max(0, Math.min(1, (t - a.t) / (b.t - a.t)))
  const blend = (x, y) => (x == null || y == null ? x : x + (y - x) * mix)
  const next = new Map(b.players.map((row) => [row[0], row]))
  return {
    ...a, t,
    ball: a.ball.map((value, index) => blend(value, b.ball[index])),
    players: a.players.map((row) => {
      const other = next.get(row[0])
      return other ? [row[0], blend(row[1], other[1]), blend(row[2], other[2]), ...row.slice(3)] : row
    }),
  }
}

export function matchSeconds(frames, t) {
  const firstSecondHalf = getFrame(frames, t)?.p === 2 ? frames.find((f) => f.p === 2) : null
  return firstSecondHalf ? 45 * 60 + t - firstSecondHalf.t : t
}

export function clock(seconds) {
  const whole = Math.max(0, Math.floor(seconds + 0.0001))
  return `${String(Math.floor(whole / 60)).padStart(2, '0')}:${String(whole % 60).padStart(2, '0')}`
}

export function percentOfPsv99(speed, psv99) {
  return speed != null && psv99 > 0 ? Math.round(speed * 3.6 / psv99 * 100) : null
}

export function movementVector(frames, t, playerId) {
  const active = getFrame(frames, t)
  if (playerId == null) return null
  const origin = active?.players.find((row) => row[0] === playerId)
  if (origin?.[3] == null) return null
  const neighbours = [0.51, -0.01].map((delta) => {
    const other = getFrame(frames, active.t + delta)
    if (other === active || other.p !== active.p || Math.abs(other.t - active.t) > 0.52) return null
    const next = other.players.find((row) => row[0] === playerId)
    if (!next) return null
    const dt = other.t - active.t
    const velocity = [(next[1] - origin[1]) / dt, (next[2] - origin[2]) / dt]
    return Math.hypot(...velocity) <= 13 ? { velocity, scored: next[3] != null } : null
  })
  const scored = neighbours.find((entry) => entry?.scored)
  if (scored) return scored.velocity
  const [next, previous] = neighbours
  if (next && previous) {
    const [x, y] = next.velocity
    const [a, b] = previous.velocity
    if (x * a + y * b > 0) return [(x + a) / 2, (y + b) / 2]
  }
  return null
}

export function scoringRow(sample, player, context) {
  const [acceleration, hsr_distance_60s, sprint_distance_60s, hard_decels_60s] = sample[8]
  return {
    ...context, ...player.season_baselines, player_id: sample[0], speed: sample[3],
    acceleration, hsr_distance_60s, sprint_distance_60s, hard_decels_60s,
  }
}

export function getImpactContext(frames, time, playerId, playerById) {
  const active = getFrame(frames, time)
  const player = active?.players.find((row) => row[0] === playerId)
  const team = playerById.get(playerId)?.team_id
  if (!player || team == null) return {}
  const neighbours = [-0.49, 0.51].map((delta) => {
    const frame = getFrame(frames, active.t + delta)
    const row = frame.players.find((item) => item[0] === playerId)
    return frame !== active && frame.p === active.p && Math.abs(frame.t - active.t) <= 0.52 && row?.[3] != null ? { row, t: frame.t } : null
  })
  const [earlier, later] = neighbours
  const result = {}
  const distances = active.players.flatMap(([id, x, y]) => {
    const opponent = playerById.get(id)
    return opponent && opponent.team_id !== team ? [Math.hypot(x - player[1], y - player[2])] : []
  })
  if (distances.length) result.nearest_opponent_m = Math.min(...distances)
  if (earlier && player[3] != null) result.acceleration = (player[3] - earlier.row[3]) / (active.t - earlier.t)
  if (earlier && later && player[3] != null) {
    const incoming = [(player[1] - earlier.row[1]) / (active.t - earlier.t), (player[2] - earlier.row[2]) / (active.t - earlier.t)]
    const outgoing = [(later.row[1] - player[1]) / (later.t - active.t), (later.row[2] - player[2]) / (later.t - active.t)]
    const speed = Math.hypot(...incoming)
    if (speed >= 1 && speed <= 13 && Math.hypot(...outgoing) <= 13) {
      result.cut_acceleration = Math.abs(incoming[0] * outgoing[1] - incoming[1] * outgoing[0]) / speed / ((later.t - earlier.t) / 2)
    }
  }
  return result
}
