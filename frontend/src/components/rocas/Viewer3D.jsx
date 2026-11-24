import { useEffect, useRef, useState } from 'react'
import * as THREE from 'three'
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js'
import { STLLoader } from 'three/examples/jsm/loaders/STLLoader.js'
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js'
import { OBJLoader } from 'three/examples/jsm/loaders/OBJLoader.js'
import { PLYLoader } from 'three/examples/jsm/loaders/PLYLoader.js'
import { Loader2 } from 'lucide-react'

const fmtMB = (b) => (b / (1024 * 1024)).toFixed(2)

/* R9: viewer 3D pentru artefacte (STL/GLB/OBJ/PLY) — three.js, scenă persistentă, fără stub-uri. */
export default function Viewer3D({ artifact, token }) {
  const mountRef = useRef(null)
  const boxRef = useRef({})          // { renderer, scene, camera, controls, raf, obj }
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  // ── inițializare scena (o singură dată) ──────────────────────────────────
  useEffect(() => {
    const mount = mountRef.current
    if (!mount) return undefined
    const box = boxRef.current
    const renderer = new THREE.WebGLRenderer({ antialias: true })
    const size = () => ({ w: mount.clientWidth || 480, h: mount.clientHeight || 360 })
    let { w, h } = size()
    renderer.setSize(w, h)
    renderer.setPixelRatio(Math.min(2, window.devicePixelRatio))
    renderer.setClearColor(0xf6f8fc)
    mount.appendChild(renderer.domElement)

    const scene = new THREE.Scene()
    const camera = new THREE.PerspectiveCamera(45, w / h, 0.1, 20000)
    camera.position.set(140, 100, 160)
    scene.add(new THREE.HemisphereLight(0xffffff, 0xd6dde8, 1.05))
    const dir = new THREE.DirectionalLight(0xffffff, 1.5)
    dir.position.set(180, 240, 140)
    scene.add(dir)
    const grid = new THREE.GridHelper(500, 50, 0xc3cce0, 0xe3e9f4)
    grid.position.y = -0.5
    scene.add(grid)

    const controls = new OrbitControls(camera, renderer.domElement)
    controls.enableDamping = true
    controls.dampingFactor = 0.08

    const loop = () => {
      box.raf = requestAnimationFrame(loop)
      controls.update()
      renderer.render(scene, camera)
    }
    loop()

    const onResize = () => {
      const s = size()
      camera.aspect = s.w / s.h
      camera.updateProjectionMatrix()
      renderer.setSize(s.w, s.h)
    }
    const ro = new ResizeObserver(onResize)
    ro.observe(mount)

    Object.assign(box, { renderer, scene, camera, controls })
    return () => {
      cancelAnimationFrame(box.raf)
      ro.disconnect()
      controls.dispose()
      renderer.dispose()
      if (renderer.domElement.parentElement === mount) mount.removeChild(renderer.domElement)
    }
  }, [])

  // ── încărcare artefact activ ──────────────────────────────────────────────
  useEffect(() => {
    const box = boxRef.current
    if (!box.scene) return undefined
    // curățenie obiectul precedent
    if (box.obj) {
      box.scene.remove(box.obj)
      box.obj.traverse?.((m) => { m.geometry?.dispose?.(); m.material?.dispose?.() })
      box.obj = null
    }
    if (!artifact) { setError(''); setLoading(false); return undefined }

    let cancelled = false
    const load = async () => {
      setLoading(true)
      setError('')
      try {
        const res = await fetch(artifact.download_url, { headers: { Authorization: `Bearer ${token}` } })
        if (!res.ok) throw new Error(`Descărcare ${artifact.format} eșuată (${res.status})`)
        const buf = await res.arrayBuffer()
        if (cancelled) return
        const fmt = (artifact.format || '').toLowerCase()
        let object3d
        if (fmt === 'stl') {
          const geo = new STLLoader().parse(buf)
          geo.computeVertexNormals()
          object3d = new THREE.Mesh(geo, new THREE.MeshStandardMaterial({ color: 0x0e5077, metalness: 0.1, roughness: 0.6 }))
        } else if (fmt === 'ply') {
          const geo = new PLYLoader().parse(buf)
          geo.computeVertexNormals()
          object3d = new THREE.Mesh(geo, new THREE.MeshStandardMaterial({ color: 0x0e5077, metalness: 0.1, roughness: 0.6 }))
        } else if (fmt === 'glb') {
          const gltf = await new Promise((resolve, reject) =>
            new GLTFLoader().parse(buf, '', (g) => resolve(g), reject))
          object3d = gltf.scene
        } else if (fmt === 'obj') {
          object3d = new OBJLoader().parse(new TextDecoder().decode(buf))
          object3d.traverse?.((m) => { if (m.isMesh) m.material = new THREE.MeshStandardMaterial({ color: 0x0e5077, metalness: 0.15, roughness: 0.55 }) })
        } else {
          throw new Error('Format nesuportat pentru vizualizare')
        }
        // centrat + scalat ~100 unități
        const boxBounds = new THREE.Box3().setFromObject(object3d)
        const sizeV = boxBounds.getSize(new THREE.Vector3())
        const centerV = boxBounds.getCenter(new THREE.Vector3())
        const maxDim = Math.max(sizeV.x, sizeV.y, sizeV.z) || 1
        const scale = 100 / maxDim
        object3d.scale.setScalar(scale)
        object3d.position.set(
          -centerV.x * scale, -centerV.y * scale + (sizeV.y * scale) / 2, -centerV.z * scale)
        box.scene.add(object3d)
        box.obj = object3d
        // camera fit: țintim centrul real al obiectului (stă pe grilă), distanță confortabilă
        const dist = 240
        box.camera.position.set(dist * 0.72, dist * 0.55, dist * 0.9)
        box.controls.target.set(0, sizeV.y * scale / 2, 0)
        box.controls.update()
      } catch (e) {
        setError(e.message || 'Artefactul nu a putut fi încărcat')
      } finally {
        if (!cancelled) setLoading(false)
      }
    }
    load()
    return () => { cancelled = true }
  }, [artifact?.id, token]) // eslint-disable-line react-hooks/exhaustive-deps

  return (
    <div className="relative overflow-hidden rounded-lg border bg-[#0A1220]" style={{ height: 380 }}>
      {/* mount persistent — scena WebGL se inițializează o singură dată */}
      <div ref={mountRef} className="absolute inset-0" />
      {!artifact && (
        <div className="absolute inset-0 flex items-center justify-center text-sm text-slate-400">
          Selectează un artefact pentru vizualizare 3D (STL, OBJ, GLB, PLY).
        </div>
      )}
      {artifact && loading && (
        <div className="absolute inset-0 flex items-center justify-center gap-2 bg-slate-900/80/60 text-sm text-slate-400">
          <Loader2 className="h-4 w-4 animate-spin" /> Încărcare {artifact.name}…
        </div>
      )}
      {artifact && (
        <div className="absolute right-2 top-2 rounded bg-slate-900/80/85 px-2 py-0.5 text-[11px] text-slate-400">
          {artifact.name} · {fmtMB(artifact.size_bytes)} MB · {artifact.format.toUpperCase()}
        </div>
      )}
      {error && <div className="absolute inset-x-0 bottom-0 bg-red-50 px-3 py-1.5 text-xs text-red-700">{error}</div>}
    </div>
  )
}
