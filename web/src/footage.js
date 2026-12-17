const youtubeHosts = new Set([
  'youtube.com', 'www.youtube.com', 'm.youtube.com', 'youtu.be',
  'youtube-nocookie.com', 'www.youtube-nocookie.com',
])

export function parseVideoUrl(value) {
  let url
  try {
    url = new URL(value.trim())
  } catch {
    throw new Error('Enter a full HTTP(S) video or YouTube URL.')
  }
  if (!['https:', 'http:'].includes(url.protocol) || url.username || url.password) {
    throw new Error('Use an HTTP(S) URL without embedded credentials.')
  }
  if (!youtubeHosts.has(url.hostname)) return { type: 'video', url: url.href }
  const parts = url.pathname.split('/').filter(Boolean)
  const id = url.hostname === 'youtu.be' ? parts[0]
    : ['embed', 'shorts', 'live'].includes(parts[0]) ? parts[1]
    : url.searchParams.get('v')
  if (!/^[a-zA-Z0-9_-]{11}$/.test(id ?? '')) throw new Error('Use a link to a specific YouTube video.')
  return { type: 'youtube', id }
}

export function syncTarget(time, offset, duration) {
  const requested = time + offset
  const limit = Number.isFinite(duration) && duration > 0 ? duration : Infinity
  return { time: Math.min(limit, Math.max(0, requested)), inRange: requested >= 0 && requested < limit }
}

export function syncPlan(time, offset, duration, current, playing, rate) {
  const target = syncTarget(time, offset, duration)
  const play = Boolean(playing && target.inRange)
  const tolerance = play ? Math.max(0.3, rate * 0.17) : 0.035
  return { ...target, play, seek: !Number.isFinite(current) || Math.abs(target.time - current) > tolerance }
}
