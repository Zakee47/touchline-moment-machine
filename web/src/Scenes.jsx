import { useEffect, useRef, useState } from 'react'
import * as THREE from 'three'
import { OrbitControls } from 'three/addons/controls/OrbitControls.js'
import { tiers } from './playback.js'
import { squad } from './athlete.js'

function setup(mount, camera, scene) {
  const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true })
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 1.75))
  mount.appendChild(renderer.domElement)
  const observer = new ResizeObserver(() => {
    const width = Math.max(mount.clientWidth, 1)
    const height = Math.max(mount.clientHeight, 1)
    renderer.setSize(width, height)
    camera.aspect = width / height
    camera.updateProjectionMatrix()
  })
  observer.observe(mount)
  return {
    renderer,
    dispose() {
      observer.disconnect()
      renderer.setAnimationLoop(null)
      const resources = new Set()
      scene.traverse((item) => {
        if (item.geometry) resources.add(item.geometry)
        if (!item.material) return
        for (const material of [item.material].flat()) {
          resources.add(material)
          if (material.map) resources.add(material.map)
        }
      })
      resources.forEach((resource) => resource.dispose())
      renderer.dispose()
      renderer.domElement.remove()
    },
  }
}

function pitchTexture() {
  const canvas = document.createElement('canvas')
  canvas.width = 1680
  canvas.height = 1088
  const ctx = canvas.getContext('2d')
  ctx.scale(16, 16)
  for (let stripe = 0; stripe < 14; stripe++) {
    ctx.fillStyle = stripe % 2 ? '#56883f' : '#4b7d39'
    ctx.fillRect(stripe * 7.5, 0, 7.5, 68)
  }
  const turf = ctx.getImageData(0, 0, canvas.width, canvas.height)
  for (let i = 0; i < turf.data.length; i += 4) {
    const noise = Math.random() * 30 - 15
    for (let channel = 0; channel < 3; channel++) turf.data[i + channel] += noise
  }
  ctx.putImageData(turf, 0, 0)
  ctx.strokeStyle = '#dfeddd'
  ctx.fillStyle = '#dfeddd'
  ctx.lineWidth = 0.19
  ctx.strokeRect(0.15, 0.15, 104.7, 67.7)
  ctx.beginPath()
  ctx.moveTo(52.5, 0); ctx.lineTo(52.5, 68)
  ctx.stroke()
  const arc = (x, y, radius, start = 0, end = Math.PI * 2, dot = false) => {
    ctx.beginPath(); ctx.arc(x, y, radius, start, end)
    if (dot) ctx.fill()
    else ctx.stroke()
  }
  arc(52.5, 34, 9.15)
  arc(52.5, 34, 0.26, 0, Math.PI * 2, true)
  for (const [x, sign] of [[0, 1], [105, -1]]) {
    ctx.strokeRect(x, 13.84, 16.5 * sign, 40.32)
    ctx.strokeRect(x, 24.84, 5.5 * sign, 18.32)
    arc(x + 11 * sign, 34, 0.26, 0, Math.PI * 2, true)
    const theta = Math.acos(5.5 / 9.15)
    arc(x + 11 * sign, 34, 9.15, sign === 1 ? -theta : Math.PI - theta, sign === 1 ? theta : Math.PI + theta)
  }
  for (const [x, y, start] of [[0, 0, 0], [105, 0, 0.5], [105, 68, 1], [0, 68, 1.5]]) {
    arc(x, y, 1, start * Math.PI, (start + 0.5) * Math.PI)
  }
  const texture = new THREE.CanvasTexture(canvas)
  texture.colorSpace = THREE.SRGBColorSpace
  texture.anisotropy = 8
  return texture
}

function pitchScene() {
  const scene = new THREE.Scene()
  scene.background = new THREE.Color('#b9d6e2')
  scene.fog = new THREE.Fog('#9db3bf', 90, 295)
  scene.add(new THREE.HemisphereLight('#fffaff', '#bdc69e', 1.78))
  const floodlight = new THREE.DirectionalLight('#fff7ea', 2.1)
  floodlight.position.set(-40, 80, 55)
  scene.add(floodlight)
  const slab = (width, depth, color, y, x = 0, z = 0) => {
    const mesh = new THREE.Mesh(new THREE.BoxGeometry(width, 0.35, depth), new THREE.MeshStandardMaterial({ color, roughness: 1 }))
    mesh.position.set(x, y, z)
    scene.add(mesh)
    return mesh
  }
  slab(123, 84, '#123a32', -0.22)
  slab(126, 87, '#0a171d', -0.6)
  const pitch = new THREE.Mesh(new THREE.PlaneGeometry(105, 68), new THREE.MeshBasicMaterial({ map: pitchTexture() }))
  pitch.rotation.x = -Math.PI / 2
  pitch.position.y = 0.02
  scene.add(pitch)
  for (const side of [-1, 1]) {
    for (let level = 0; level < 7; level++) {
      const shade = level % 2 ? '#243c42' : '#192b32'
      slab(124, 2, shade, level * 0.63, 0, side * (45 + level * 1.7))
      slab(2, 90, shade, level * 0.63, side * (65 + level * 1.7))
    }
    for (let n = -6; n <= 6; n++) {
      const panel = new THREE.Mesh(new THREE.BoxGeometry(6.6, 0.7, 0.14),
        new THREE.MeshBasicMaterial({ color: n % 3 === 0 ? '#7dc6a1' : '#263d45' }))
      panel.position.set(n * 8.9, 0.4, side * 40.5)
      scene.add(panel)
    }
    const frame = new THREE.LineSegments(new THREE.EdgesGeometry(new THREE.BoxGeometry(2.4, 2.44, 7.32)),
      new THREE.LineBasicMaterial({ color: '#ebfffa' }))
    frame.position.set(side * 53.7, 1.22, 0)
    scene.add(frame)
    const mesh = new THREE.Mesh(new THREE.BoxGeometry(2.4, 2.44, 7.32, 4, 4, 12),
      new THREE.MeshBasicMaterial({ color: '#c0ebd5', wireframe: true, transparent: true, opacity: 0.17 }))
    mesh.position.copy(frame.position)
    scene.add(mesh)
  }
  return scene
}

function numberSprite(number) {
  const canvas = document.createElement('canvas')
  canvas.width = canvas.height = 64
  const ctx = canvas.getContext('2d')
  ctx.fillStyle = '#0a1519'
  ctx.beginPath()
  ctx.roundRect(6, 8, 52, 48, 13)
  ctx.fill()
  ctx.font = '700 28px system-ui'
  ctx.fillStyle = '#f3f8f5'
  ctx.textAlign = 'center'
  ctx.textBaseline = 'middle'
  ctx.fillText(number, 32, 32)
  const sprite = new THREE.Sprite(new THREE.SpriteMaterial({ map: new THREE.CanvasTexture(canvas), depthTest: false }))
  sprite.scale.setScalar(3)
  sprite.position.y = 3.8
  return sprite
}

export function Pitch({ frame, players, homeId, selected, onSelect, cameraMode, velocity, name = 'Interactive 3D match pitch' }) {
  const host = useRef(null)
  const tag = useRef(null)
  const input = useRef({})
  const [error, setError] = useState(false)
  const sample = frame?.players.find((row) => row[0] === selected)
  input.current = { frame, selected, onSelect, cameraMode, velocity }
  useEffect(() => {
    if (!players.length) return
    const element = host.current
    const scene = pitchScene()
    const camera = new THREE.PerspectiveCamera(46, 1, 0.2, 260)
    const broadcast = new THREE.Vector3(-7, 27, 59)
    const full = new THREE.Vector3(0, 123, 93)
    const followOffset = new THREE.Vector3(-2.6, 2.05, 4.2)
    camera.position.copy(broadcast)
    let view
    try { view = setup(element, camera, scene) } catch { setError(true); return }
    const { renderer } = view
    const orbit = new OrbitControls(camera, renderer.domElement)
    orbit.enableDamping = true
    orbit.maxPolarAngle = Math.PI * 0.49
    orbit.minDistance = 3
    orbit.maxDistance = 240
    orbit.update()
    const dummy = new THREE.Vector3()
    const focus = new THREE.Vector3()
    const projected = new THREE.Vector3()
    const direction = new THREE.Vector3()
    const up = new THREE.Vector3(0, 1, 0)
    const arrow = new THREE.Group()
    const arrowMaterial = new THREE.MeshBasicMaterial({ color: '#72e4a0', transparent: true })
    const shaft = new THREE.Mesh(new THREE.CylinderGeometry(0.026, 0.026, 1, 8), arrowMaterial)
    const tip = new THREE.Mesh(new THREE.ConeGeometry(0.115, 0.27, 10), arrowMaterial)
    arrow.add(shaft, tip)
    arrow.visible = false
    scene.add(arrow)
    const markers = new Map()
    const targets = []
    const buildPlayer = squad()
    const bodyGeo = new THREE.CapsuleGeometry(0.46, 1.1, 4, 10)
    const targetMaterial = new THREE.MeshBasicMaterial({ visible: false })
    const ringGeo = new THREE.RingGeometry(0.81, 0.89, 64).rotateX(-Math.PI / 2)
    const haloGeo = new THREE.RingGeometry(0.95, 0.975, 64).rotateX(-Math.PI / 2)
    for (const player of players) {
      const group = new THREE.Group()
      const animate = buildPlayer(group, player, player.team_id === homeId)
      const body = new THREE.Mesh(bodyGeo, targetMaterial)
      body.position.y = 0.95
      body.userData.playerId = player.id
      targets.push(body)
      const ring = new THREE.Mesh(ringGeo, new THREE.MeshBasicMaterial({ transparent: true, side: THREE.DoubleSide }))
      ring.position.y = 0.045
      const halo = new THREE.Mesh(haloGeo, new THREE.MeshBasicMaterial({ transparent: true, side: THREE.DoubleSide, depthWrite: false }))
      halo.position.y = 0.05
      group.visible = false
      const jersey = numberSprite(player.number)
      group.add(body, ring, halo, jersey)
      scene.add(group)
      markers.set(player.id, { group, ring, halo, jersey, animate })
    }
    const ball = new THREE.Mesh(new THREE.SphereGeometry(0.115, 16, 12), new THREE.MeshStandardMaterial({ color: '#ffffff', emissive: '#536c61' }))
    scene.add(ball)
    const ray = new THREE.Raycaster()
    let down
    const press = (event) => { down = [event.clientX, event.clientY] }
    const pick = (event) => {
      if (!down || Math.hypot(event.clientX - down[0], event.clientY - down[1]) > 6) return
      const rect = renderer.domElement.getBoundingClientRect()
      ray.setFromCamera(new THREE.Vector2((event.clientX - rect.left) / rect.width * 2 - 1, 1 - (event.clientY - rect.top) / rect.height * 2), camera)
      const hit = ray.intersectObjects(targets).find(({ object }) => object.parent.visible)
      if (hit) input.current.onSelect?.(hit.object.userData.playerId)
    }
    renderer.domElement.addEventListener('pointerdown', press)
    renderer.domElement.addEventListener('pointerup', pick)
    let previousMode
    let previousTarget
    renderer.setAnimationLoop((ms) => {
      const current = input.current
      const mode = current.cameraMode
      const tv = mode === 'tv'
      const follow = mode === 'close'
      for (const marker of markers.values()) marker.group.visible = false
      for (const [id, x, y, speed, , tier] of current.frame?.players ?? []) {
        const marker = markers.get(id)
        if (!marker) continue
        const { group, ring, halo, jersey, animate } = marker
        const color = tiers[tier ?? 0].color
        const pulse = 0.5 + 0.5 * Math.sin(ms * 0.007)
        group.visible = true
        group.position.set(x, 0, y)
        animate(current.frame.t, speed, id === current.selected ? current.velocity : null)
        jersey.visible = !tv && !follow
        jersey.scale.setScalar(follow ? 1.12 : 3)
        jersey.position.y = follow ? 3.1 : 3.8
        ring.visible = !tv && (!follow || id === current.selected)
        ring.material.color.set(color)
        ring.material.opacity = tier == null ? 0.46 : 1
        ring.scale.setScalar(follow ? 0.84 : 1.55)
        halo.visible = !tv && id === current.selected
        halo.material.color.set(tier >= 4 ? color : '#effff6')
        halo.material.opacity = tier >= 4 ? 0.55 + pulse * 0.4 : 0.85
        halo.scale.setScalar(follow ? 0.88 + pulse * 0.16 : 2.1)
      }
      const [bx, by, bz] = current.frame?.ball ?? []
      ball.visible = bx != null && by != null
      ball.scale.setScalar(follow ? 1 : 2.6)
      if (ball.visible) ball.position.set(bx, Math.max(bz ?? 0, 0.14), by)
      const selectedMarker = markers.get(current.selected)?.group
      const subject = selectedMarker?.visible ? selectedMarker : ball.visible ? ball : null
      const switched = mode !== previousMode
      if (switched) {
        orbit.enabled = mode === 'full'
        camera.fov = follow ? 38 : tv ? 38 : mode === 'full' ? 48 : 45
        camera.updateProjectionMatrix()
        if (mode === 'full') {
          camera.position.copy(full)
          orbit.target.set(0, 0, 0)
        }
        previousMode = mode
      }
      if (follow && subject) {
        focus.copy(subject.position)
        focus.y = 1.04
        orbit.target.copy(focus)
        camera.position.copy(subject.position).add(followOffset)
      } else if (mode !== 'full' && (!follow || switched)) {
        const center = tv && ball.visible ? ball.position.x : 0
        const depth = tv && ball.visible ? ball.position.z : 0
        dummy.copy(broadcast)
        if (tv) dummy.set(center * 0.55 - 9, 22, 48)
        camera.position.lerp(dummy, switched ? 1 : 0.07)
        focus.set(tv ? center : 0, 0.7, tv ? depth : 0)
        orbit.target.lerp(focus, switched || orbit.target.distanceTo(focus) > 20 ? 1 : 0.11)
      }
      previousTarget = subject
      const v = current.velocity
      arrow.visible = follow && subject === selectedMarker && Boolean(subject && v && Math.hypot(...v) > 0.3)
      if (arrow.visible) {
        direction.set(v[0], 0, v[1]).normalize()
        arrow.position.copy(selectedMarker.position).addScaledVector(direction, 0.78)
        arrow.position.y = 0.09
        arrow.quaternion.setFromUnitVectors(up, direction)
        const length = Math.min(1.25, 0.18 + Math.hypot(...v) * 0.14)
        shaft.scale.y = length
        shaft.position.y = length / 2
        tip.position.y = length + 0.12
        const tier = current.frame?.players.find((row) => row[0] === current.selected)?.[5]
        arrowMaterial.color.set(tiers[tier ?? 0].color)
        arrowMaterial.opacity = 0.77 + 0.23 * Math.sin(ms * 0.005) ** 2
      }
      orbit.update()
      camera.updateMatrixWorld()
      if (tag.current && selectedMarker?.visible && follow) {
        projected.copy(selectedMarker.position)
        projected.y = 1.99
        projected.project(camera)
        tag.current.style.visibility = Math.abs(projected.x) < 0.84 && Math.abs(projected.y) < 0.86 ? 'visible' : 'hidden'
        tag.current.style.left = `${(projected.x + 1) * 50}%`
        tag.current.style.top = `${(1 - projected.y) * 50}%`
      }
      renderer.render(scene, camera)
    })
    return () => {
      renderer.domElement.removeEventListener('pointerdown', press)
      renderer.domElement.removeEventListener('pointerup', pick)
      orbit.dispose()
      view.dispose()
    }
  }, [players, homeId])
  const player = players.find((row) => row.id === selected)
  return <div className="scene" ref={host} aria-label={name}>
    {!error && cameraMode === 'close' && sample && player && <div ref={tag} className="follow-tag" style={{ '--risk': tiers[sample[5] ?? 0].color }}>
      <strong>{sample[6] == null && `#${player.number} `}{player.name}</strong>
      <span>{sample[5] ? `${sample[4]}/100 · ${tiers[sample[5]].label}` : 'Unscored'}{sample[3] != null ? ` · ${sample[3].toFixed(1)} m/s` : ''}</span>
    </div>}
    {error && <div className="scene-error">WebGL is unavailable on this device. The timeline and workload inspector remain usable.</div>}
  </div>
}

const bones = [
  ['nose', 'neck'], ['lEye', 'nose'], ['rEye', 'nose'], ['lEar', 'lEye'], ['rEar', 'rEye'], ['neck', 'midHip'],
  ...['l', 'r'].flatMap((s) => [
    ['neck', s + 'Shoulder'], [s + 'Shoulder', s + 'Elbow'], [s + 'Elbow', s + 'Wrist'],
    [s + 'Wrist', s + 'Thumb'], [s + 'Wrist', s + 'Pinky'], ['midHip', s + 'Hip'],
    [s + 'Hip', s + 'Knee'], [s + 'Knee', s + 'Ankle'], [s + 'Ankle', s + 'Heel'],
    [s + 'Ankle', s + 'BigToe'], [s + 'Ankle', s + 'SmallToe'],
  ]),
]

export function Skeleton({ clip }) {
  const host = useRef(null)
  const [error, setError] = useState(false)
  useEffect(() => {
    if (!clip?.frames?.length) return
    const scene = new THREE.Scene()
    const camera = new THREE.PerspectiveCamera(36, 1, 0.02, 20)
    camera.position.set(2.7, 1.35, 3.5)
    camera.lookAt(0, -0.1, 0)
    let view
    try { view = setup(host.current, camera, scene) } catch { setError(true); return }
    const grid = new THREE.GridHelper(5, 15, '#396561', '#20383a')
    grid.position.y = -0.98
    scene.add(grid)
    const sphere = new THREE.SphereGeometry(0.028, 10, 8)
    const joints = clip.joint_names.map((name) => {
      const highlight = /Hip|Knee|Ankle/.test(name)
      const color = /Knee/.test(name) ? '#ff626e' : /Ankle/.test(name) ? '#f4d56b' : /Hip/.test(name) ? '#ff9956' : '#89efd2'
      const mesh = new THREE.Mesh(sphere, new THREE.MeshBasicMaterial({ color }))
      if (highlight) {
        const glow = new THREE.Mesh(sphere, new THREE.MeshBasicMaterial({ color, transparent: true, opacity: 0.25, depthWrite: false }))
        glow.scale.setScalar(2.2)
        mesh.add(glow)
      }
      scene.add(mesh)
      return mesh
    })
    const segments = bones.map(([a, b]) => {
      const coords = new Float32Array(6)
      const geo = new THREE.BufferGeometry()
      geo.setAttribute('position', new THREE.BufferAttribute(coords, 3))
      const color = /Hip/.test(a) && /Knee/.test(b) ? '#ff9956' : /Knee/.test(a) && /Ankle/.test(b) ? '#f4d56b' : '#619d90'
      const line = new THREE.Line(geo, new THREE.LineBasicMaterial({ color }))
      line.frustumCulled = false
      scene.add(line)
      return { line, a: clip.joint_names.indexOf(a), b: clip.joint_names.indexOf(b) }
    }).filter(({ a, b }) => a >= 0 && b >= 0)
    let first
    view.renderer.setAnimationLoop((now) => {
      first ??= now
      const frame = clip.frames[Math.floor((now - first) * clip.fps / 1000) % clip.frames.length]
      for (let i = 0; i < frame.length; i++) {
        const [x, y, z] = frame[i]
        joints[i].position.set(x, z, -y)
      }
      for (const { line, a, b } of segments) {
        const attr = line.geometry.attributes.position
        const p = joints[a].position
        const q = joints[b].position
        attr.setXYZ(0, p.x, p.y, p.z)
        attr.setXYZ(1, q.x, q.y, q.z)
        attr.needsUpdate = true
      }
      view.renderer.render(scene, camera)
    })
    return () => view.dispose()
  }, [clip])
  return <div className="skeleton-canvas" ref={host}>{error && <div className="scene-error">Skeleton requires WebGL.</div>}</div>
}
