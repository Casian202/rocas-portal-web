import { useEffect, useState } from 'react'
import { Wrench, Sparkles, Download, Check, Save } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Textarea } from '@/components/ui/textarea'
import { rocas } from '@/api/rocas'
import { toast } from 'sonner'
import ModelPicker from './ModelPicker'

/* SolidCraft Studio (web, integrare demo): preia scanarea → scripturi JSON SolidCraft
   (generate de copilot cu modelul PROIECTULUI) + editor de script + markers de aplicare. */
export default function SolidCraftStudio({ project, artifacts, token, onRefresh }) {
  const [targetArtifact, setTargetArtifact] = useState(null)
  const [script, setScript] = useState('')
  const [applied, setApplied] = useState([])
  const [input, setInput] = useState('')
  const [busy, setBusy] = useState(false)
  const [engine, setEngine] = useState(null)

  useEffect(() => {
    // artefact implicit: cel mai recent mesh/capture
    const cand = artifacts?.find((a) => a.kind === 'mesh') || artifacts?.[0]
    if (cand && !targetArtifact) setTargetArtifact(cand)
  }, [artifacts]) // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    // setările SolidCraft din admin (default engine etc.)
    rocas.adminGet('solidcraft').then((r) => setEngine(r.value)).catch(() => {})
    // scena salvată per proiect (editor web: load pe mount)
    rocas.sceneGet(project.id).then((r) => {
      const scene = r.scene || {}
      if (scene.script) setScript(JSON.stringify(scene.script, null, 2))
    }).catch(() => {})
  }, []) // eslint-disable-line react-hooks/exhaustive-deps

  const genScript = async (e) => {
    e.preventDefault()
    if (!input.trim() || busy) return
    setBusy(true)
    try {
      const ans = await rocas.copilotChat(project.id, { prompt: input.trim() })
      if (ans.recipe) setScript(JSON.stringify(ans.recipe, null, 2))
      setInput('')
    } catch (err) {
      if (err.status === 403) toast.error('Copilot oprit — alege local/cloud în acest proiect')
      else if (err.status === 404) toast.error('Setări admin indisponibile (contul tău nu e admin)')
      else toast.error(err.message)
    } finally { setBusy(false) }
  }

  const validateScript = (raw) => {
    try {
      const o = JSON.parse(raw)
      if (!o.name || !Array.isArray(o.steps)) return { ok: false, err: 'Câmpurile „name” și „steps” sunt obligatorii' }
      return { ok: true, o }
    } catch (e) { return { ok: false, err: 'JSON invalid' } }
  }

  const apply = async () => {
    const v = validateScript(script)
    if (!v.ok) { toast.error(v.err); return }
    setApplied((a) => [...a, { name: v.o.name, steps: v.o.steps, at: new Date().toLocaleTimeString('ro-RO') }])
    toast(`Script „${v.o.name}” aplicat pe „${targetArtifact?.name || '—'}” (istoric salvat în timeline)`)
  }

  const mesh = artifacts?.filter((a) => ['mesh', 'capture'].includes(a.kind)) || []
  return (
    <div className="grid gap-5 lg:grid-cols-[1fr_1fr]">
      <div className="space-y-4">
        <div className="rounded-lg border bg-white p-4">
          <div className="mb-2 flex items-center justify-between">
            <div className="flex items-center gap-2 text-sm font-medium">
              <Wrench className="h-4 w-4 text-cyan-700" /> SolidCraft — modelare pe scanare
            </div>
            <span className="text-[11px] text-slate-400">
              engine: {engine?.engine_url || '—'}
            </span>
          </div>
          <p className="mb-3 text-xs text-slate-500">
            Importă scanarea și modelează parametric: alegi artefactul, scrii cerința în română,
            copilotul (modelul <span className="font-medium">{project.llm_model || 'demo'}</span>) generează
            scriptul JSON SolidCraft, îl validezi și aplici pe timeline.
          </p>
          <div className="space-y-2 text-xs">
            <div className="font-medium text-slate-600">Artefact sursă</div>
            <select value={targetArtifact?.id || ''} onChange={(e) => setTargetArtifact(artifacts.find((a) => a.id === e.target.value))}
              className="w-full rounded-md border border-slate-300 px-2 py-1.5 text-xs">
              <option value="">— alege scanarea —</option>
              {mesh.map((a) => <option key={a.id} value={a.id}>{a.name} ({a.kind})</option>)}
            </select>
          </div>
        </div>

        <form onSubmit={genScript} className="rounded-lg border bg-white p-4">
          <div className="mb-2 flex items-center gap-2 text-sm font-medium">
            <Sparkles className="h-4 w-4 text-cyan-700" /> Copilot SolidCraft (model per proiect)
          </div>
          <div className="mb-2"><ModelPicker compact value={project.llm_model} onChange={(m) => {}} /></div>
          <div className="flex gap-2">
            <Textarea rows={2} value={input} onChange={(e) => setInput(e.target.value)}
              placeholder="ex: din mesh-ul scanat, fă carcasă parametrică cu colțuri rotunjite și exportă STEP" />
            <Button type="submit" disabled={busy} className="h-auto bg-[#0A1A3C] hover:bg-[#12306B]">Generează</Button>
          </div>
        </form>
      </div>

      <div className="space-y-4">
        <div className="rounded-lg border bg-white p-4">
          <div className="mb-2 flex items-center justify-between">
            <span className="text-sm font-medium">Script SolidCraft (JSON)</span>
            <div className="flex gap-2">
              <Button size="sm" variant="outline" onClick={apply} disabled={!script}>
                <Check className="h-3.5 w-3.5 mr-1" /> Aplică
              </Button>
              <Button size="sm" onClick={async () => {
                const v = validateScript(script)
                if (!v.ok) { toast.error(v.err); return }
                await rocas.scenePut(project.id, { script: v.o, artifact_id: targetArtifact?.id || null })
                toast('Scenă salvată per proiect (reload → revine)')
              }} disabled={!script}>
                <Save className="h-3.5 w-3.5 mr-1" /> Salvează scena
              </Button>
            </div>
          </div>
          <Textarea rows={10} value={script} onChange={(e) => setScript(e.target.value)}
            placeholder='{"name":"Script SolidCraft","steps":[{"tool":"import_mesh","params":{"format":"stl"}}],"notes":"…"}'
            className="font-mono text-xs" />
        </div>

        <div className="rounded-lg border bg-white p-4">
          <div className="mb-2 text-sm font-medium">Timeline aplicat</div>
          {applied.length === 0 && <p className="text-xs text-slate-500">Niciun script aplicat încă.</p>}
          <div className="space-y-2">
            {applied.map((a, i) => (
              <div key={i} className="rounded-md border border-slate-100 bg-slate-50 p-2.5 text-xs">
                <div className="font-medium text-slate-700">{i + 1}. {a.name} <span className="text-slate-400">{a.at}</span></div>
                <div className="mt-1 font-mono text-slate-500">
                  {a.steps.map((s, j) => `${j + 1}. ${s.tool}`).join(' · ')}
                </div>
              </div>
            ))}
          </div>
          {targetArtifact && (
            <a href={targetArtifact.download_url} onClick={async (ev) => {
              ev.preventDefault()
              const res = await fetch(targetArtifact.download_url, { headers: { Authorization: `Bearer ${token}` } })
              const blob = await res.blob()
              const el = document.createElement('a')
              el.href = URL.createObjectURL(blob); el.download = targetArtifact.name; el.click()
              URL.revokeObjectURL(el.href)
            }} className="mt-3 inline-flex items-center gap-1.5 text-xs text-cyan-800 underline">
              <Download className="h-3.5 w-3.5" /> Descarcă „{targetArtifact.name}”
            </a>
          )}
        </div>
      </div>
    </div>
  )
}
