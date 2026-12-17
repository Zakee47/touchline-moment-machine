import * as THREE from 'three'

function shirtNumber(number, color) {
  const canvas = document.createElement('canvas')
  canvas.width = canvas.height = 128
  const ctx = canvas.getContext('2d')
  ctx.fillStyle = color
  ctx.font = '900 96px sans-serif'
  ctx.textAlign = 'center'
  ctx.fillText(number, 64, 100)
  const map = new THREE.CanvasTexture(canvas)
  map.colorSpace = THREE.SRGBColorSpace
  return new THREE.MeshBasicMaterial({ map, transparent: true, depthWrite: false })
}

// The tracks specify centres only. Limb motion illustrates a gait, not a measured pose.
export function squad() {
  const sphere = new THREE.SphereGeometry(1, 14, 10)
  const materials = new Map()
  const shapes = new Map()
  function piece(parent, geo, color, x, y, z) {
    if (!materials.has(color)) materials.set(color, new THREE.MeshStandardMaterial({ color, roughness: 0.82 }))
    const mesh = new THREE.Mesh(geo, materials.get(color))
    mesh.position.set(x, y, z)
    parent.add(mesh)
    return mesh
  }
  function oval(parent, color, x, y, z, a, b, c) {
    const mesh = piece(parent, sphere, color, x, y, z)
    mesh.scale.set(a, b, c)
    return mesh
  }
  function taper(parent, color, y, top, bottom, length, depth = 1) {
    const key = [top, bottom, length].join('/')
    if (!shapes.has(key)) shapes.set(key, new THREE.CylinderGeometry(top, bottom, length, 16))
    const mesh = piece(parent, shapes.get(key), color, 0, y, 0)
    mesh.scale.z = depth
    return mesh
  }
  function pivot(parent, x, y, z = 0) {
    const joint = new THREE.Group()
    joint.position.set(x, y, z)
    parent.add(joint)
    return joint
  }
  return function athlete(group, player, white) {
    const kit = white ? '#f6f7f5' : '#154bbe'
    const trim = white ? '#132e57' : '#eff7ff'
    const skin = ['#ae704c', '#ce8961', '#77412e', '#995b3d'][player.id % 4]
    const dark = '#17141a'
    const root = pivot(group, 0, 0.97)
    const chest = pivot(root, 0, 0)
    taper(chest, kit, 0.275, 0.225, 0.161, 0.49, 0.59)
    oval(chest, kit, 0, 0.50, 0, 0.234, 0.085, 0.126)
    taper(chest, trim, 0.57, 0.10, 0.105, 0.019, 0.82)
    taper(chest, skin, 0.61, 0.073, 0.078, 0.082)
    const head = pivot(chest, 0, 0.74, 0.028)
    oval(head, skin, 0, 0, 0, 0.10, 0.133, 0.111)
    oval(head, dark, 0, 0.06, -0.017, 0.106, 0.089, 0.112)
    oval(head, skin, 0, -0.016, 0.104, 0.019, 0.026, 0.019)
    oval(chest, trim, 0.084, 0.43, 0.111, 0.026, 0.032, 0.008)
    const number = new THREE.Mesh(new THREE.PlaneGeometry(0.26, 0.31), shirtNumber(player.number, trim))
    number.position.set(0, 0.333, -0.128)
    number.rotation.y = Math.PI
    number.rotation.x = -0.07
    chest.add(number)
    oval(root, kit, 0, 0.01, 0, 0.185, 0.128, 0.137)
    const limbs = [-1, 1].map(side => {
      oval(head, dark, side * 0.041, 0.013, 0.101, 0.013, 0.007, 0.005)
      const thigh = pivot(root, side * 0.098, 0)
      taper(thigh, skin, -0.30, 0.091, 0.059, 0.29)
      taper(thigh, kit, -0.101, 0.104, 0.109, 0.273, 1.1)
      taper(thigh, trim, -0.222, 0.11, 0.11, 0.014, 1.1)
      const shin = pivot(thigh, 0, -0.44)
      oval(shin, skin, 0, 0, 0, 0.062, 0.069, 0.067)
      taper(shin, kit, -0.248, 0.065, 0.036, 0.39)
      taper(shin, trim, -0.080, 0.066, 0.066, 0.022)
      oval(shin, dark, 0, -0.43, 0.063, 0.059, 0.059, 0.138)
      oval(shin, '#ff8143', 0, -0.466, 0.072, 0.057, 0.024, 0.131)
      const arm = pivot(chest, side * 0.206, 0.48)
      oval(arm, kit, 0, -0.03, 0, 0.075, 0.092, 0.081)
      taper(arm, kit, -0.102, 0.074, 0.067, 0.149)
      taper(arm, trim, -0.17, 0.069, 0.068, 0.014)
      taper(arm, skin, -0.23, 0.055, 0.045, 0.13)
      const elbow = pivot(arm, 0, -0.29)
      oval(elbow, skin, 0, 0, 0, 0.046, 0.048, 0.046)
      taper(elbow, skin, -0.132, 0.046, 0.029, 0.266)
      oval(elbow, skin, 0, -0.304, 0, 0.037, 0.068, 0.046)
      arm.rotation.z = side * 0.19
      return { thigh, shin, arm, elbow, side }
    })
    const shadow = new THREE.Mesh(new THREE.CircleGeometry(0.47, 24), new THREE.MeshBasicMaterial({
      color: '#0e210f', transparent: true, opacity: 0.39, depthWrite: false,
    }))
    shadow.rotation.x = -Math.PI / 2
    shadow.scale.set(0.66, 1.31, 1)
    shadow.position.set(0.10, 0.035, -0.12)
    group.add(shadow)
    let previous
    return (time, speed, direction) => {
      const dt = time - previous?.time
      const moving = Math.min(1, (speed ?? 0) / 6)
      const x = group.position.x, z = group.position.z
      const [dx, dz] = direction ?? [x - previous?.x, z - previous?.z]
      if (Math.hypot(dx, dz) > 0.002 && (direction || dt > 0 && dt < 0.6)) {
        const delta = Math.atan2(dx, dz) - root.rotation.y
        root.rotation.y += Math.atan2(Math.sin(delta), Math.cos(delta)) * (dt >= 0 && dt < 0.6 ? Math.min(1, dt * 14) : 1)
      }
      previous = { x, z, time }
      const phase = time * 11.4 + player.id
      const stride = Math.sin(phase) * moving
      chest.rotation.x = 0.055 + 0.29 * moving
      head.rotation.x = -chest.rotation.x * 0.8
      chest.rotation.y = stride * 0.24
      let reach = 0
      for (const { thigh, shin, arm, elbow, side } of limbs) {
        thigh.rotation.x = -0.08 - moving * 0.29 + stride * side * 0.81
        shin.rotation.x = 0.16 + moving * (0.66 + Math.cos(phase) * side * 0.58)
        arm.rotation.x = 0.14 + moving * 0.27 - stride * side * 0.87
        elbow.rotation.x = -0.31 - moving * 1.16
        reach = Math.max(reach, 0.44 * Math.cos(thigh.rotation.x) + 0.43 * Math.cos(thigh.rotation.x + shin.rotation.x))
      }
      root.position.y = Math.max(0.92, reach + 0.11) + 0.04 * stride ** 2
    }
  }
}
