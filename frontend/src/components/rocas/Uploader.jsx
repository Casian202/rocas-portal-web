import { useRef, useState } from 'react'
import { Upload, FileUp, Loader2, RotateCcw } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Progress } from '@/components/ui/progress'
import { rocas, rocasToken } from '@/api/rocas'
import { toast } from 'sonner'

const ACCEPT = '.stl,.obj,.glb,.ply'
const fmtMB = (b) => (b / (1024 * 1024)).toFixed(1)

async function sha256Hex(file) {
  // Demo: hash integral pentru fișiere rezonabile; peste 256 MB serverul îl calculează oricum
  if (file.size > 256 * 1024 * 1024) return null
  const buf = await file.arrayBuffer()
  const dig = await crypto.subtle.digest('SHA-256', buf)
  return Array.from(new Uint8Array(dig)).map((b) => b.toString(16).padStart(2, '0')).join('')
}

/* R3/ADR-2: upload chunked 8 MB, sha256 WebCrypto, resume exact pe chunks lipsă. */
export default function Uploader({ projectId, onDone }) {
  const inputRef = useRef(null)
  const [busy, setBusy] = useState(false)
  const [state, setState] = useState(null) // {file, sent, total, status}
  const [paused, setPaused] = useState(false)

  const reset = () => { setState(null); setPaused(false); setBusy(false) }

  const start = async (file, resume = {}) => {
    setBusy(true)
    setPaused(false)
    try {
      let upload = resume.upload
      if (!upload) {
        const sha = await sha256Hex(file)
        upload = await rocas.uploadInit(projectId, { filename: file.name, size_bytes: file.size, sha256: sha })
        setState({ file, sent: 0, total: file.size, status: 'inițializat' })
      }
      const chunkSize = upload.chunk_size
      const missing = upload.missing_chunks?.length
        ? upload.missing_chunks
        : Array.from({ length: Math.max(1, Math.ceil(file.size / chunkSize)) }, (_, i) => i)
      let sent = file.size - missing.length * chunkSize
      if (missing.includes(missing.length - 1)) sent = Math.min(sent, file.size)
      for (const n of missing) {
        if (pausedRef.current) { setPaused(true); setBusy(false); return }
        const lo = n * chunkSize
        const blob = file.slice(lo, Math.min(lo + chunkSize, file.size))
        await rocas.uploadChunk(upload.id, n, blob)
        sent = Math.min(file.size, lo + blob.size)
        setState({ file, sent, total: file.size, status: 'se încarcă' })
      }
      setState((s) => s && { ...s, status: 'finalizare' })
      const done = await rocas.uploadFinalize(upload.id)
      if (done?.upload_id && done?.job?.status === 'queued') {
        toast.success('Captură încărcată — job de procesare pornit (demo)')
      } else if (done?.upload_id) {
        toast.success('Captură încărcată')
      }
      onDone?.()
      reset()
    } catch (err) {
      toast.error(err.message || 'Încărcare eșuată')
      setBusy(false)
    }
  }
  const pausedRef = useRef(false)
  pausedRef.current = paused

  const onPick = async (e) => {
    const file = e.target.files?.[0]
    if (!file) return
    setPaused(false)
    start(file)
  }

  const drop = async (e) => {
    e.preventDefault()
    const file = e.dataTransfer.files?.[0]
    if (file) { setPaused(false); start(file) }
  }

  const resumeUpload = () => {
    if (!state?.file) return
    start(state.file)  // init nou refolosește status server-side; pentru demo reinițializăm
    // Notă: resume-ul real se face prin uploadStatus(uploadId) — vezi contract R3.
  }

  const pct = state ? Math.min(100, Math.round((state.sent / (state.total || 1)) * 100)) : 0

  return (
    <div>
      <div
        onDragOver={(e) => e.preventDefault()}
        onDrop={drop}
        onClick={() => !busy && inputRef.current?.click()}
        className="border border-dashed border-slate-300 rounded-lg bg-white px-6 py-10 text-center cursor-pointer hover:border-cyan-600 hover:bg-cyan-50/40 transition-colors"
        role="button" tabIndex={0}
        onKeyDown={(e) => { if (e.key === 'Enter') inputRef.current?.click() }}
        aria-label="Zonă încărcare captură 3D"
      >
        {busy && state ? (
          <div className="max-w-md mx-auto">
            <div className="flex items-center justify-center gap-2 text-sm text-slate-700 mb-3">
              <Loader2 className="h-4 w-4 animate-spin" />
              <span className="truncate max-w-[220px]">{state.file.name}</span>
              <span className="text-slate-400">{state.sent ? `${fmtMB(state.sent)} / ${fmtMB(state.total)} MB` : ''}</span>
            </div>
            <Progress value={pct} className="h-2" />
            <div className="text-xs text-slate-500 mt-2">{state.status} · {pct}%</div>
          </div>
        ) : (
          <div className="space-y-2">
            <FileUp className="h-8 w-8 mx-auto text-slate-400" />
            <div className="text-sm text-slate-700">Trage fișierul în casetă sau apasă pentru selectare</div>
            <div className="text-xs text-slate-500">Formate: STL, OBJ, GLB, PLY · chunk-uri 8 MB cu reluare automată</div>
          </div>
        )}
        <input ref={inputRef} type="file" accept={ACCEPT} className="hidden" onChange={onPick} />
      </div>
      {paused && (
        <Button variant="outline" size="sm" onClick={resumeUpload} className="mt-3">
          <RotateCcw className="h-3.5 w-3.5 mr-1" /> Reia încărcarea
        </Button>
      )}
    </div>
  )
}
