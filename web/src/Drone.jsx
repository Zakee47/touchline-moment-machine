import { useEffect, useRef, useState } from 'react'
import { tiers } from './playback'

export function Drone({ visible, sample, player, media, playing, rate, onFrame, onStop, onSelect, frame, fps }) {
  const [wide, setWide] = useState(false)
  const [error, setError] = useState(false)
  const callbacks = useRef()
  callbacks.current = { onFrame, onStop }
  useEffect(() => {
    const video = media.current
    video.playbackRate = rate
    if (!playing) return
    let id, active = true
    const native = !!video.requestVideoFrameCallback
    function update(_, metadata) {
      if (!active) return
      if (!video.seeking) callbacks.current.onFrame(metadata?.mediaTime ?? video.currentTime)
      id = native ? video.requestVideoFrameCallback(update) : requestAnimationFrame(update)
    }
    video.play().catch(() => {
      if (active) { setError(true); callbacks.current.onStop() }
    })
    update()
    return () => {
      active = false
      if (native) video.cancelVideoFrameCallback(id)
      else cancelAnimationFrame(id)
      video.pause()
    }
  }, [media, playing, rate])
  const x = sample?.[6] ?? 0.5
  const y = sample?.[7] ?? 0.5
  const scale = wide ? 1 : 4
  const shift = value => Math.max(1 - scale, Math.min(0, 0.5 - value * scale))
  const place = row => ({ left: `${(shift(x) + row[6] * scale) * 100}%`, top: `${(shift(y) + row[7] * scale) * 100}%` })
  return <section className="feed-panel" hidden={!visible} aria-label="SoccerTrack match footage">
    <div className="pane-heading"><span>01 · Match footage</span>
      <div className="view-select">{['Follow', 'Wide'].map((label, i) =>
        <button key={label} aria-pressed={wide === Boolean(i)} onClick={() => setWide(Boolean(i))}>{label}</button>)}</div>
    </div>
    <div className="pitch-wrap drone">
      <div className="film">
        <video ref={media} muted playsInline preload="auto" src="/soccertrack/opening.mp4"
          onLoadedMetadata={e => { e.currentTarget.currentTime = frame.t + 0.25 / fps }}
          onError={() => { setError(true); onStop() }} onEnded={onStop}
          style={{ transform: `translate(${shift(x)*100}%,${shift(y)*100}%) scale(${scale})` }} />
        {!error && frame.players.map(row => <button key={row[0]} aria-label={`Follow track ${row[0]}`}
          className={`track-target${sample === row ? ' chosen' : ''}`} onClick={() => onSelect(row[0])}
          style={{ ...place(row), '--risk': tiers[row[5] ?? 0].color }}>
          {sample === row && <b>{player.name} · {row[4] ?? '—'}/100</b>}
        </button>)}
      </div>
      {error && <div className="scene-error">4K video unavailable. Switch to the full match replay.</div>}
      <span className="feed-caption">Frame {Math.round(frame.t * fps) + 1} · {frame.t.toFixed(2)} s · {sample?.[3]?.toFixed(1) ?? '—'} m/s</span>
    </div>
    <div className="footage-tools">SoccerTrack · Scott et al. · 4K drone · {fps} fps</div>
  </section>
}
