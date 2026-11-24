import { useEffect, useMemo, useState } from 'react'
import { Wrench, Sparkles, Download, Plus, Save, Settings2, Check } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Textarea } from '@/components/ui/textarea'
import { rocas } from '@/api/rocas'
import Viewer3D from './Viewer3D'
import ModelPicker from './ModelPicker'
import { toast } from 'sonner'

/* SolidCraft Studio — motor real în portal:
   - import scanare din proiect (mesh/capture),
   - ops parametrice cu preview 3D (Viewer3D),
   - copilot (model AI ales la creare proiect) → script JSON SolidCraft,
   - APPLY → backend trimesh ⇒ artefact real nou în proiect,
   - EXPORT STEP (facet B-REP real ISO-10303-21) / STL / OBJ / GLB / PLY,
   - setări sincronizate cu Administrare (export_targets, engine). */

const OP_DEFS = [
  { tool: 'transform', label: 'Transformare', params: { scale: 1.0, rotate_z_deg: 0, translate: [0, 0, 0] } },
  { tool: 'mirror', label: 'Oglindire', params: { axis: 'y' } },
  { tool: 'decimate', label: 'Decimare', params: { ratio: 0.5 } },
  { tool: 'measure', label: 'Măsurători', params: {} },
  { tool: 'repair_info', label: 'Diagnostic', params: {} },
]

export default function SolidCraftStudio({ project, artifacts, token, onRefresh }) {
  const [target, setTarget] = useState(null)
  const [ops, setOps] = useState([])
  const [report, setReport] = useState([])
  const [busy, setBusy] = useState(false)
  const [exporting, setExporting] = useState('')
  const [settings, setSettings] = useState(null)
  const [canAdmin, setCanAdmin] = useState(false)
  const [engineUrlDraft, setEngineUrlDraft] = useState('')

  useEffect(() => {
    rocas.adminGet('solidcraft').then((r) => {
      setSettings(r.value || {})
      setCanAdmin(true)
    }).catch(() => setCanAdmin(false))
  }, [])

  useEffect(() => {
    // artefact sursă implicit: primul capture, apoi primul mesh
    const cand = artifacts?.find((a) => a.kind === 'capture') || artifacts?.find((a) => a.kind === 'mesh') || artifacts?.[0]
    if (cand && (!target || !artifacts.some((a) => a.id === target.id))) setTarget(cand)
  }, [artifacts]) // eslint-disable-line react-hooks/exhaustive-deps

  const addOp = (def) => setOps((o) => [...o, { tool: def.tool, params: structuredClone(def.params) }])
  const exportTargets = settings?.export_targets || ['step', 'stl', 'obj', 'glb', 'ply']

  const apply = async () => {
    if (!target || ops.length === 0) {
      toast('Alege artefactul și adaugă cel puțin o operație')
      return
    }
    setBusy(true)
    try {
      const res = await rocas.solidApply(project.id, {
        artifact_id: target.id, ops, name: 'solidcraft_' + Date.now().toString(36),
      })
      const failed = res.report.filter((r) => !r.ok)
      if (failed.length === 0) {
        const m = res.report.find((r) => r.tool === 'measure')
        toast.success(`Aplicat — artefact nou: ${res.artifact.name}` + (m ? ` · volum ${m.volume} mm³` : ''))
      } else {
        toast.warning('Aplicat parțial — verifică raportul')
      }
      setReport(res.report)
      onRefresh?.()
    } catch (e) {
      toast.error(e.message || 'Aplicarea nu a reușit')
    } finally { setBusy(false) }
  }

  const genScript = async (e) => {
    e.preventDefault()
    if (!project.llm_mode || project.llm_mode === 'off') {
      toast.error('Copilot oprit pentru acest proiect (Setări → copilot local/cloud)')
      return
    }
    const prompt = window.prompt(`Copilot (model: ${project.llm_model || 'demo'}) — ce vrei să faci pe scanare?`,
      'scale 1.2 + măsurători')
    if (!prompt) return
    setBusy(true)
    try {
      const ans = await rocas.copilotChat(project.id, { prompt })
      // mapăm rețeta în ops reali (doar tool-uri din allowlist-ul motorului)
      const mapped = (ans.recipe?.steps || [])
        .filter((s) => OP_DEFS.some((d) => d.tool === s.tool || ['decimate', 'transform'].includes(s.tool)))
        .map((s) => ({ tool: s.tool, params: s.params || {} }))
      setOps((o) => [...o, ...mapped])
      toast(`Script ${ans.source === 'llm' ? 'generat de ' + (project.llm_model || 'model') : 'demo'} — ${mapped.length} ops adăugate`)
    } catch (err) {
      toast.error(err.message || 'Copilot error')
    } finally { setBusy(false) }
  }

  const doExport = async (fmt) => {
    if (!target) return
    setExporting(fmt)
    try {
      const blob = await rocas.solidExport(project.id, { artifact_id: target.id, format: fmt })
      const mime = fmt === 'step' ? 'application/step' : 'application/octet-stream'
      const el = document.createElement('a')
      el.href = URL.createObjectURL(new Blob([blob], { type: mime }))
      el.download = `solidcraft_${(target.name || 'model').replace(/\.[^.]+$/, '')}.${fmt}`
      el.click()
      URL.revokeObjectURL(el.href)
      toast.success(`Export ${fmt.toUpperCase()} descărcat (${Math.round(blob.size / 1024)} KB)`)
    } catch (e) {
      if (e.status === 403) toast.warning(e.message)
      else toast.error(e.message || 'Export eșuat')
    } finally { setExporting('') }
  }

  const saveSettings = async () => {
    await rocas.adminPut('solidcraft', settings)
    toast('Setări salvate (sincronizate cu motorul portal)')
  }

  const mesh = (Array.isArray(artifacts) ? artifacts : []).filter((a) => ['mesh', 'capture'].includes(a.kind)) || []
  return (
    <div className="space-y-5 lg:grid lg:grid-cols-[1fr_1.15fr] lg:gap-5">
      <div className="space-y-4">
        {/* sursă */}
        <div className="rounded-lg border bg-slate-900/80 p-4">
          <div className="flex items-center gap-2 text-sm font-medium">
            <Wrench className="h-4 w-4 text-cyan-700" /> Import scanare din proiect
          </div>
          <div className="mt-2 space-y-1.5">
            <select value={target?.id || ''} onChange={(e) => setTarget(artifacts.find((a) => a.id === e.target.value))}
              className="w-full rounded-md border border-slate-700 px-2 py-1.5 text-xs">
              <option value="">— alege scanarea —</option>
              {mesh.map((a) => <option key={a.id} value={a.id}>{a.name} ({a.kind}, {(a.size_bytes / 1024).toFixed(0)} KB)</option>)}
            </select>
          </div>
          <div className="mt-3" style={{ height: 300 }}>
            <Viewer3D artifact={target} token={token} />
          </div>
        </div>

        {/* ops + apply */}
        <div className="rounded-lg border bg-slate-900/80 p-4">
          <div className="mb-2 flex items-center justify-between">
            <span className="text-sm font-medium">Operații parametrice (motor trimesh)</span>
            <form onSubmit={genScript}><Button size="sm" variant="outline" type="submit" disabled={busy}>
              <Sparkles className="h-3.5 w-3.5 mr-1" /> Copilot script
            </Button></form>
          </div>
          <div className="flex flex-wrap gap-1.5">
            {OP_DEFS.map((d) => (
              <button key={d.tool} onClick={() => addOp(d)} type="button"
                className="inline-flex items-center gap-1 rounded-md border border-slate-800 px-2.5 py-1.5 text-xs text-slate-400 hover:bg-slate-50">
                <Plus className="h-3 w-3" /> {d.label}
              </button>
            ))}
          </div>
          <div className="mt-3 space-y-2">
            {ops.length === 0 && <p className="text-xs text-slate-400">Nicio operație adăugată.</p>}
            {ops.map((o, i) => (
              <div key={i} className="rounded-md border border-slate-800 bg-slate-50 p-2.5 text-xs">
                <div className="flex items-center justify-between">
                  <span className="font-medium text-slate-300">{i + 1}. {o.tool}</span>
                  <button className="text-slate-400 hover:text-red-600" onClick={() => setOps((o) => o.filter((_, j) => j !== i))} aria-label="Elimină operația">✕</button>
                </div>
                {o.tool === 'transform' && (
                  <div className="mt-1.5 flex flex-wrap gap-1.5 items-center">
                    <Label className="text-[10px] text-slate-400">scală</Label>
                    <Input className="h-7 w-16 text-xs" type="number" step="0.1" value={o.params.scale}
                      onChange={(e) => setOps((all) => all.map((op, j) => j === i ? { ...op, params: { ...op.params, scale: Number(e.target.value) } } : op))} />
                    <Label className="text-[10px] text-slate-400">rotZ°</Label>
                    <Input className="h-7 w-16 text-xs" type="number" value={o.params.rotate_z_deg}
                      onChange={(e) => setOps((all) => all.map((op, j) => j === i ? { ...op, params: { ...op.params, rotate_z_deg: Number(e.target.value) } } : op))} />
                  </div>
                )}
                {o.tool === 'mirror' && (
                  <div className="mt-1.5 flex gap-1.5">
                    {['x', 'y', 'z'].map((ax) => (
                      <button key={ax} onClick={() => setOps((all) => all.map((op, j) => j === i ? { ...op, params: { axis: ax } } : op))}
                        className={`rounded px-2 py-1 text-xs ${o.params.axis === ax ? 'bg-cyan-50 text-cyan-900 border border-cyan-700' : 'border border-slate-800'}`}>{ax}</button>
                    ))}
                  </div>
                )}
                {o.tool === 'decimate' && (
                  <div className="mt-1.5 flex items-center gap-1.5">
                    <Label className="text-[10px] text-slate-400">racie</Label>
                    <Input className="h-7 w-16 text-xs" type="number" step="0.05" min="0.05" max="0.9" value={o.params.ratio}
                      onChange={(e) => setOps((all) => all.map((op, j) => j === i ? { ...op, params: { ...op.params, ratio: Number(e.target.value) } } : op))} />
                  </div>
                )}
              </div>
            ))}
          </div>
          <Button onClick={apply} disabled={busy} className="mt-3 bg-[#0A1A3C] hover:bg-[#12306B]">
            <Check className="h-4 w-4 mr-1.5" /> Aplică pe scanare
          </Button>
          {report.length > 0 && (
            <div className="mt-3 rounded-md bg-slate-50 border p-3 text-xs font-mono text-slate-400 space-y-1">
              {report.map((r, i) => <div key={i}>{i + 1}. {r.tool}: {r.ok ? (r.note || (r.volume !== undefined ? `vol ${r.volume} · ${r.watertight ? 'impermeabil' : 'deschis'}` : 'ok')) : (r.note || 'eșuat')}</div>)}
            </div>
          )}
        </div>

        {/* setări sincronizate */}
        <div className="rounded-lg border bg-slate-900/80 p-4">
          <div className="flex items-center gap-2 text-sm font-medium">
            <Settings2 className="h-4 w-4 text-cyan-700" /> Setări sincronizate
            {canAdmin && <BadgeSinc />}
          </div>
          {settings ? (
            <div className="mt-2 space-y-2 text-xs">
              <div className="flex items-center gap-1.5">
                <Label className="w-28 text-slate-400">motor</Label>
                <Input className="h-8 text-xs" value={settings.engine_url || ''}
                  onChange={(e) => setSettings({ ...settings, engine_url: e.target.value })} disabled={!canAdmin} />
              </div>
              <div className="flex items-center gap-1.5 items-center flex-wrap">
                <Label className="w-28 text-slate-400">export</Label>
                {exportTargets.map((t) => <span key={t} className="rounded bg-slate-100 px-1.5 py-0.5">{t}</span>)}
              </div>
              <div className="flex items-center gap-1.5">
                <Label className="w-28 text-slate-400">model folosit</Label>
                <span className="font-medium text-cyan-900">{project.llm_model || 'demo local'}</span>
                <span className="text-slate-400"> (mod {project.llm_mode})</span>
              </div>
              {canAdmin && (
                <Button size="sm" variant="outline" onClick={saveSettings}>
                  <Save className="h-3.5 w-3.5 mr-1" /> Salvează setările
                </Button>
              )}
            </div>
          ) : <p className="mt-2 text-xs text-slate-400">Setările SolidCraft sunt vizibile doar pentru administrator.</p>}
        </div>
      </div>

      {/* export */}
      <div className="rounded-lg border bg-slate-900/80 p-4 self-start">
        <div className="mb-3 flex items-center gap-2 text-sm font-medium">
          <Download className="h-4 w-4 text-cyan-700" /> Export de la scanarea selectată
        </div>
        <div className="flex flex-wrap gap-2">
          {(exportTargets.includes('step') ? ['step'] : []).concat(['stl', 'obj', 'glb', 'ply'].filter((f) => exportTargets.includes(f))).map((fmt) => (
            <Button key={fmt} size="sm" variant={fmt === 'step' ? 'default' : 'outline'}
              disabled={!target || exporting !== ''}
              className={fmt === 'step' ? 'bg-[#0A1A3C] hover:bg-[#12306B]' : ''}
              onClick={() => doExport(fmt)}>
              <Download className="h-3.5 w-3.5 mr-1" /> {fmt.toUpperCase()}
            </Button>
          ))}
        </div>
        {target && (
          <p className="mt-3 text-xs text-slate-400">
            Sursa: <span className="font-medium">{target.name}</span> · STEP-ul e model facet B-REP
            AP214 real (ISO-10303-21), deschizabil în Fusion 360 / Blender / FreeCAD.
          </p>
        )}
        {!target && <p className="mt-3 text-xs text-slate-400">Selectează scanarea pentru export.</p>}
      </div>
    </div>
  )
}

function BadgeSinc() {
  return <span className="rounded bg-emerald-50 px-1.5 py-0.5 text-[10px] font-medium uppercase text-emerald-700">sincronizat cu backend</span>
}
