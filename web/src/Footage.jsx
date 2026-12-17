import { useEffect, useRef, useState } from 'react'
import { Pitch } from './Scenes.jsx'
import { parseVideoUrl, syncPlan, syncTarget } from './footage.js'

let youtubeReady
function youtubeApi() {
  if (window.YT?.Player) return Promise.resolve(window.YT)
  if (!youtubeReady) {
    youtubeReady = new Promise((resolve, reject) => {
      const script = document.createElement('script')
      const previous = window.onYouTubeIframeAPIReady
      const fail = () => {
        clearTimeout(timeout)
        window.onYouTubeIframeAPIReady = previous
        script.remove()
        youtubeReady = undefined
        reject(new Error('The YouTube player could not load. Try a direct video URL or local file.'))
      }
      const timeout = window.setTimeout(fail, 12000)
      window.onYouTubeIframeAPIReady = () => {
        clearTimeout(timeout)
        window.onYouTubeIframeAPIReady = previous
        resolve(window.YT)
        previous?.()
      }
      script.src = 'https://www.youtube.com/iframe_api'
      script.onerror = fail
      document.head.append(script)
    })
  }
  return youtubeReady
}

export function Footage({ visible, frame, players, homeId, score, clock, t, playing, rate }) {
  const [source, setSource] = useState(null)
  const [url, setUrl] = useState('')
  const [offset, setOffset] = useState(0)
  const [duration, setDuration] = useState(0)
  const [open, setOpen] = useState(false)
  const [muted, setMuted] = useState(true)
  const [error, setError] = useState('')
  const [dragging, setDragging] = useState(false)
  const [ready, setReady] = useState(null)
  const fileInput = useRef(null)
  const nativePlayer = useRef(null)
  const ytHost = useRef(null)
  const ytPlayer = useRef(null)
  const lastSync = useRef(null)
  const appliedPlayback = useRef(null)
  const inRange = syncTarget(t, offset, duration).inRange

  useEffect(() => {
    if (source?.local) return () => URL.revokeObjectURL(source.url)
  }, [source])

  useEffect(() => {
    if (source?.type !== 'youtube') return
    let active = true
    let player
    const host = ytHost.current
    const mount = document.createElement('div')
    host.append(mount)
    youtubeApi().then((YT) => {
      if (!active) return
      player = new YT.Player(mount, {
        host: 'https://www.youtube-nocookie.com',
        videoId: source.id,
        playerVars: { origin: window.location.origin, playsinline: 1, controls: 0, disablekb: 1, rel: 0 },
        events: {
          onReady(event) {
            if (!active) return
            ytPlayer.current = event.target
            event.target.getIframe().title = 'Synchronized YouTube match footage'
            setDuration(event.target.getDuration() || 0)
            setReady(source)
          },
          onError() {
            if (active) setError('YouTube could not play this video. It may have embedding restrictions.')
          },
        },
      })
    }).catch((issue) => { if (active) setError(issue.message) })
    return () => {
      active = false
      ytPlayer.current = null
      player?.destroy()
      host.replaceChildren()
    }
  }, [source])

  useEffect(() => {
    if (!source || ready !== source) return
    const native = nativePlayer.current
    const youtube = ytPlayer.current
    if (native) {
      native.muted = muted
      native.playbackRate = rate
    } else if (youtube) {
      if (muted) youtube.mute()
      else youtube.unMute()
      const supported = youtube.getAvailablePlaybackRates()
      youtube.setPlaybackRate(Math.max(1, ...supported.filter((value) => value <= rate)))
    }
  }, [source, ready, rate, muted])

  useEffect(() => {
    if (!source || ready !== source) return
    const native = nativePlayer.current
    const youtube = ytPlayer.current
    const playingNow = visible && playing
    const target = syncTarget(t, offset, duration)
    const last = lastSync.current
    const now = performance.now()
    if (youtube && playingNow && last?.source === source && last.playing === playingNow &&
      last.offset === offset && last.inRange === target.inRange &&
      Math.abs(t - last.t) < 2 && now - last.now < 320) return
    lastSync.current = { source, t, offset, playing: playingNow, now, inRange: target.inRange }
    const current = native ? native.currentTime : youtube?.getCurrentTime()
    const plan = syncPlan(t, offset, duration, current, playingNow, rate)
    if (native && plan.seek) native.currentTime = plan.time
    if (youtube && plan.seek) youtube.seekTo(plan.time, true)
    const applied = appliedPlayback.current
    if (applied?.source === source && applied.play === plan.play) return
    appliedPlayback.current = { source, play: plan.play }
    if (native) {
      if (plan.play) native.play().catch((issue) => {
        if (issue.name === 'NotAllowedError') setError('Playback was blocked. Keep sound off, then press Play again.')
      })
      else native.pause()
    }
    if (youtube) {
      if (plan.play) youtube.playVideo()
      else youtube.pauseVideo()
    }
  }, [source, ready, visible, playing, offset, duration, rate, t])

  function setVideo(value) {
    setReady(null)
    setDuration(0)
    setError('')
    setSource(value)
    setOpen(false)
  }

  function openFile(file) {
    if (!file) return
    if (!/\.(mp4|webm)$/i.test(file.name)) {
      setError('Choose an MP4 or WebM video.')
      return
    }
    setVideo({ type: 'video', url: URL.createObjectURL(file), local: true, name: file.name })
  }

  function openUrl(event) {
    event.preventDefault()
    try { setVideo(parseVideoUrl(url)) }
    catch (issue) { setError(issue.message) }
  }

  return <section aria-label="Match reference" className="feed-panel" hidden={!visible}
    onDragOver={(event) => { if (event.dataTransfer.types.includes('Files')) { event.preventDefault(); setDragging(true) } }}
    onDragLeave={(event) => { if (!event.currentTarget.contains(event.relatedTarget)) setDragging(false) }}
    onDrop={(event) => { event.preventDefault(); setDragging(false); openFile(event.dataTransfer.files[0]) }}>
    <div className="pane-heading"><span><i className="dot mint" /> {source ? 'USER VIDEO' : 'BROADCAST RECONSTRUCTION'}</span><b>{clock}</b></div>
    <div className={`pitch-wrap footage-viewport${dragging ? ' is-dragging' : ''}`}>
      {source?.type === 'video' ? <video ref={nativePlayer} src={source.url} playsInline preload="metadata" muted={muted}
        onLoadedMetadata={(event) => { setDuration(event.target.duration); setReady(source) }}
        onError={() => setError('This source could not play. Try a direct MP4/WebM or a local file.')} />
        : source?.type === 'youtube' ? <div className="embedded-video" ref={ytHost} />
          : visible && <Pitch frame={frame} players={players} homeId={homeId} cameraMode="tv" name="Tracking-based broadcast reconstruction" />}
      {!source && <div className="scorebug"><span>MEL</span><b>{score[0]}–{score[1]}</b><span>AUK</span><time>{clock}</time></div>}
      <button className="video-load" type="button" aria-expanded={open} onClick={() => setOpen(!open)}>
        {source ? 'Change video' : 'Load Match Video'}
      </button>
      <span className="feed-caption"><i className="dot mint" /> {!source ? 'TRACKING ONLY · NOT VIDEO'
        : error ? 'VIDEO UNAVAILABLE' : ready !== source ? 'LOADING VIDEO' : !inRange ? 'OUTSIDE VIDEO RANGE' : 'SYNCED VIDEO'}</span>
      {dragging && <span className="drop-hint">Drop an MP4 or WebM here</span>}
      {open && <div className="video-loader">
        <input ref={fileInput} type="file" accept="video/mp4,video/webm,.mp4,.webm" hidden
          onChange={(event) => { openFile(event.target.files[0]); event.target.value = '' }} />
        <button type="button" onClick={() => fileInput.current?.click()}>Choose MP4 / WebM</button>
        <form onSubmit={openUrl}>
          <label className="sr-only" htmlFor="footage-url">Match video URL</label>
          <input id="footage-url" placeholder="Video URL or YouTube link" value={url} onChange={(event) => setUrl(event.target.value)} />
          <button type="submit">Load URL</button>
        </form>
        <p>Local files stay in this browser.</p>
      </div>}
    </div>
    {source ? <div className="footage-tools">
      <label htmlFor="footage-offset">Video offset</label>
      <input id="footage-offset" type="range" min="-7200" max="7200" step="0.1" value={offset} onChange={(event) => setOffset(Number(event.target.value))} />
      <label className="sr-only" htmlFor="offset-seconds">Video offset in seconds</label>
      <input id="offset-seconds" className="offset-number" type="number" min="-7200" max="7200" step="0.1" value={offset}
        onChange={(event) => setOffset(Math.max(-7200, Math.min(7200, Number(event.target.value))))} />
      <span>s</span>
      <button type="button" onClick={() => setOffset(Number((-t).toFixed(1)))}>Align clip start</button>
      <button type="button" aria-pressed={!muted} onClick={() => setMuted(!muted)}>{muted ? 'Muted' : 'Sound on'}</button>
      <button type="button" onClick={() => setVideo(null)}>Remove video</button>
      {ready === source && !inRange && <small>Clock is outside this clip. Adjust the offset.</small>}
    </div> : <div className="footage-tools">Simulated broadcast view · drop a video or add a URL to replace it.</div>}
    {error && <p className="footage-error" role="alert">{error}</p>}
  </section>
}
