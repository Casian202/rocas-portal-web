import { useRef, useState } from 'react'
import { Camera, Film, Loader2, Square, Play } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Progress } from '@/components/ui/progress'
import { rocas } from '@/api/rocas'
import { toast } from 'sonner'

const FRAME_TARGET = 18
const FRAME_MS = 1200

/* Scanare web (cerință owner): cameră cu ghidare + poze automate; upload video → cadre pe client. */
export default function CapturePanel({ projectId, onDone }) {
  const [mode, setMode] = useState('auto') // auto | video
  const [live, setLive] = useState(false)
  const [count, setCount] = useState(0)
  const [busy, setBusy] = useState(false)
  const videoRef = useRef(null)
  const streamRef = useRef(null)
  const framesRef = useRef([])
  const timerRef = useRef(null)
  const fileRef = useRef(null)

  const stopCam = () => { streamRef.current?.getTracks().forEach((t) => t.stop()); streamRef.current = null; setLive(false) }

  const startCam = async () => {
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ video: { width: 960, height: 720 } })
      streamRef.current = stream
      setLive(true)
      setCount(0)
      framesRef.current = []
      toast('Cameră pornită — plimbi obiectul în cerc; capturăm automat')
    } catch (e) {
      toast.error('Cameră indisponibilă: ' + (e.message || 'permisiune refuzată'))
    }
  }

  const grabFrame = () => {
    const vid = videoRef.current
    const canvas = document.createElement('canvas')
    const w = Math.min(960, vid.videoWidth || 960)
    canvas.width = w; canvas.height = Math.round(w * (vid.videoHeight / (vid.videoWidth || 720) || 0.75))
    const ctx = canvas.getContext('2d')
    ctx.drawImage(vid, 0, 0, canvas.width, canvas.height)
    return canvas.toDataURL('image/jpeg', 0.68).split(',')[1]
  }

  const shootLoop = () => {
    if (framesRef.current.length >= FRAME_TARGET) { finishAuto(); return }
    framesRef.current.push(grabFrame())
    setCount(framesRef.current.length)
    timerRef.current = setTimeout(shootLoop, FRAME_MS)
  }

  const finishAuto = () => {
    clearTimeout(timerRef.current)
    stopCam()
    submit(framesRef.current, 'auto', 'Scanare cameră')
  }

  const startAuto = () => { if (live) shootLoop() }

  const onVideoPick = async (file) => {
    setBusy(true)
    try {
      const url = URL.createObjectURL(file)
      const v = document.createElement('video')
      v.src = url; v.muted = true
      await new Promise((res, rej) => { v.onloadedmetadata = res; v.onerror = rej })
      const dur = v.duration || 0
      const n = Math.min(FRAME_TARGET, Math.max(8, Math.round(dur * 2)))
      const out = []
      for (let i = 0; i < n; i++) {
        v.currentTime = (dur * i) / n
        await new Promise((res) => { v.onseeked = res; setTimeout(res, 350) })
        const canvas = document.createElement('canvas')
        const w = Math.min(960, v.videoWidth || 960)
        canvas.width = w; canvas.height = Math.round(w * (v.videoHeight / v.videoWidth || 0.75))
        canvas.getContext('2d').drawImage(v, 0, 0, canvas.width, canvas.height)
        out.push(canvas.toDataURL('image/jpeg', 0.68).split(',')[1])
        setCount(i + 1)
      }
      URL.revokeObjectURL(url)
      await submit(out, 'video', `Scanare video — ${file.name}`)
    } catch (e) {
      toast.error('Video imposibil de procesat: ' + (e.message || ''))
    } finally { setBusy(false) }
  }

  const submit = async (framesB64, kind, name) => {
    setBusy(true)
    try {
      const res = await rocas.captureBatch(projectId, { name, kind, frames_b64: framesB64 })
      toast.success(`Captură salvată — ${res.artifacts} cadre · job pornit (progres în tab-ul Joburi)`)
      setCount(0)
      onDone?.()
    } catch (err) {
      toast.error(err.message || 'Captura nu a putut fi salvată')
    } finally { setBusy(false) }
  }

  const pct = Math.round((count / FRAME_TARGET) * 100)
  return (
    <div className="space-y-4">
      <div className="flex gap-1.5">
        {[['auto', 'Cameră (poze automate)', Camera], ['video', 'Upload video', Film]].map(([k, label, Icon]) => (
          <button key={k} onClick={() => { if (k === 'auto' && live) finishAuto(); setMode(k) }}
            className={`inline-flex items-center gap-1.5 rounded-md border px-3 py-2 text-xs ${
              mode === k ? 'border-cyan-700 bg-cyan-50 text-cyan-900' : 'border-slate-200 text-slate-600'}`}>
            <Icon className="h-3.5 w-3.5" /> {label}
          </button>
        ))}
      </div>

      {mode === 'auto' && (
        <div className="rounded-lg border bg-white p-4">
          <div className="relative mx-auto max-w-xl overflow-hidden rounded-lg bg-black" style={{ aspectRatio: '4/3' }}>
            <video ref={videoRef} autoPlay playsInline muted className="h-full w-full object-cover" />
            {/* ghidare: inel de acoperire + colțuri */}
            <div className="pointer-events-none absolute inset-0 flex items-center justify-center">
              <div className="h-44 w-44 rounded-full border-2 border-dashed border-cyan-300/80 opacity-90" />
            </div>
            <div className="pointer-events-none absolute inset-3 border border-white/30 rounded-lg" />
            {!live && (
              <div className="absolute inset-0 flex flex-col items-center justify-center gap-2 bg-black/70 text-slate-200">
                <Camera className="h-7 w-7" />
                <Button onClick={startCam} size="sm" className="bg-cyan-500 text-[#06283D] hover:bg-cyan-400">
                  Apasă aici pentru a porni camera
                </Button>
                <p className="max-w-xs text-center text-[11px] text-slate-400">
                  Pozele se fac automat la fiecare 1,2 s când plimbi obiectul în cerc.
                </p>
              </div>
            )}
            {live && <div className="absolute left-3 top-3 rounded bg-black/60 px-2 py-1 text-[11px] text-cyan-200">cadru {count}/{FRAME_TARGET}</div>}
          </div>
          <div className="mt-3 flex items-center justify-between gap-3">
            <div className="flex-1"><Progress value={pct} className="h-1.5" /></div>
            {live && (timerRef.current ? (
              <Button size="sm" variant="outline" onClick={() => { clearTimeout(timerRef.current); finishAuto() }}>
                <Square className="h-3.5 w-3.5 mr-1" /> Stop & salvează
              </Button>
            ) : (
              <Button size="sm" onClick={startAuto} className="bg-[#0A1A3C] hover:bg-[#12306B]">
                <Play className="h-3.5 w-3.5 mr-1" /> Începe scanarea (poze automate)
              </Button>
            ))}
          </div>
          {busy && <p className="mt-2 flex items-center gap-2 text-xs text-slate-500"><Loader2 className="h-3.5 w-3.5 animate-spin" /> Se trimite captura…</p>}
        </div>
      )}

      {mode === 'video' && (
        <div
          onClick={() => !busy && fileRef.current?.click()}
          onKeyDown={(e) => { if (e.key === 'Enter') fileRef.current?.click() }}
          role="button" tabIndex={0}
          className="cursor-pointer rounded-lg border border-dashed border-slate-300 bg-white px-6 py-8 text-center hover:border-cyan-600 transition-colors">
          <Film className="h-7 w-7 mx-auto text-slate-400" />
          <div className="mt-2 text-sm text-slate-700">Alege videoclipul cu obiectul (poartă camera în jurul lui)</div>
          <div className="text-xs text-slate-500">MP4 / WebM · extragem cadrele direct aici, în browser</div>
          {busy && <p className="mt-2 flex items-center justify-center gap-2 text-xs text-cyan-800"><Loader2 className="h-3.5 w-3.5 animate-spin" /> extragere cadre {count}…</p>}
          <input ref={fileRef} type="file" accept="video/mp4,video/webm" className="hidden"
            onChange={(e) => { const f = e.target.files?.[0]; if (f) onVideoPick(f) }} />
        </div>
      )}
    </div>
  )
}
