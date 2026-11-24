import { useCallback, useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { ArrowLeft, Download, Eye } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Progress } from '@/components/ui/progress'
import PortalLayout from '@/components/rocas/PortalLayout'
import Uploader from '@/components/rocas/Uploader'
import JobProgress from '@/components/rocas/JobProgress'
import CopilotPanel from '@/components/rocas/CopilotPanel'
import CapturePanel from '@/components/rocas/CapturePanel'
import SolidCraftStudio from '@/components/rocas/SolidCraftStudio'
import ModelPicker from '@/components/rocas/ModelPicker'
import Viewer3D from '@/components/rocas/Viewer3D'
import { rocas, rocasToken } from '@/api/rocas'
import { toast } from 'sonner'

const TABS = ['Capturi (draft)', 'Scanare', 'SolidCraft', 'Joburi', 'Artefacte', 'Copilot', 'Setări']
const fmtMB = (b) => (b / (1024 * 1024)).toFixed(2)
const fmtDate = (d) => new Date(d).toLocaleString('ro-RO', { dateStyle: 'medium', timeStyle: 'short' })
const LLM_CHIP = {
  off: 'bg-slate-100 text-slate-400', local: 'bg-emerald-50 text-emerald-700', cloud: 'bg-cyan-50 text-cyan-800',
}

/* Pagina de proiect: upload capture (R3), joburi live (R4), artefacte + viewer (R6, R9), copilot (R7). */
export default function RocasProject() {
  const { id } = useParams()
  const nav = useNavigate()
  const [tab, setTab] = useState(TABS[0])  // sincron cu lista de tab-uri (fix după rename)
  const [project, setProject] = useState(null)
  const [uploads, setUploads] = useState([])
  const [jobs, setJobs] = useState([])
  const [artifacts, setArtifacts] = useState([])
  const [selected, setSelected] = useState(null)

  const loadAll = useCallback(async () => {
    try {
      const p = await rocas.project(id)
      setProject(p)
      const [ups, jbs, arts] = await Promise.all([
        rocas.uploadSessions(id),
        rocas.jobs(id),
        rocas.artifacts(id),
      ])
      setUploads(ups)
      setJobs(jbs)
      setArtifacts((Array.isArray(arts) ? arts : []).map((a) => ({ ...a, download_url: rocas.downloadUrl(a.id) })))
    } catch (e) {
      if (e.status === 404) { toast.error('Proiect inexistent'); nav('/rocas') }
      else toast.error(e.message)
    }
  }, [id]) // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => { if (!rocasToken()) return nav('/LoginPage'); loadAll() }, [loadAll]) // eslint-disable-line

  const setLLM = async (m) => {
    const upd = await rocas.patchProject(id, { llm_mode: m })
    setProject(upd)
    toast(`Copilot modificat: ${m}`)
  }

  const removeProject = async () => {
    if (!window.confirm(`Ștergi definitiv „${project?.name}”?`)) return
    await rocas.deleteProject(id)
    nav('/rocas')
  }

  if (!project) return (
    <PortalLayout>
      <div className="py-20 text-sm text-slate-400">Se încarcă proiectul…</div>
    </PortalLayout>
  )

  return (
    <PortalLayout>
      <Link to="/rocas" className="inline-flex items-center gap-1.5 text-sm text-slate-400 hover:text-slate-200">
        <ArrowLeft className="h-4 w-4" /> Toate proiectele
      </Link>
      <div className="mt-3 flex flex-wrap items-start justify-between gap-3">
        <div>
          <div className="flex items-center gap-2.5">
            <h1 className="text-2xl font-semibold tracking-tight">{project.name}</h1>
            <span className={`rounded px-1.5 py-0.5 text-xs ${LLM_CHIP[project.llm_mode]}`}>
              copilot {project.llm_mode}
            </span>
          </div>
          <p className="mt-1 text-sm text-slate-400">{project.description || 'Fără descriere.'}</p>
        </div>
      </div>

      {/* Tab-uri */}
      <div className="mt-6 flex gap-1 overflow-x-auto border-b border-slate-800">
        {TABS.map((t) => (
          <button key={t} onClick={() => setTab(t)}
            className={`whitespace-nowrap border-b-2 px-4 py-2 text-sm transition-colors ${
              tab === t ? 'border-cyan-600 font-medium text-slate-200' : 'border-transparent text-slate-400 hover:text-slate-200'}`}>
            {t}
          </button>
        ))}
      </div>

      <div className="mt-5">
        {tab === 'Capturi (draft)' && (
          <div className="space-y-5">
            <Uploader projectId={id} onDone={loadAll} />
            <div className="rounded-lg border bg-slate-900/80">
              <div className="border-b px-4 py-2.5 text-sm font-medium">Capturi încărcate</div>
              <table className="w-full text-sm">
                <thead>
                  <tr className="text-left text-xs uppercase tracking-wide text-slate-400">
                    <th className="px-4 py-2 font-medium">Fișier</th>
                    <th className="px-4 py-2 font-medium">Dimensiune</th>
                    <th className="px-4 py-2 font-medium">Data</th>
                  </tr>
                </thead>
                <tbody>
                  {uploads.length === 0 && (
                    <tr><td colSpan={3} className="px-4 py-6 text-center text-slate-400">
                      Nicio captură încă — folosește zona de mai sus.
                    </td></tr>
                  )}
                  {uploads.map((u) => (
                    <tr key={u.id} className="border-t">
                      <td className="px-4 py-2.5">{u.filename}</td>
                      <td className="px-4 py-2.5 text-slate-400">{fmtMB(u.size_bytes)} MB</td>
                      <td className="px-4 py-2.5 text-slate-400">{fmtDate(u.created_date)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}

        {tab === 'Scanare' && (
          <CapturePanel projectId={id} onDone={loadAll} />
        )}

        {tab === 'SolidCraft' && (
          <SolidCraftStudio project={project} artifacts={artifacts} token={rocasToken()} />
        )}

        {tab === 'Joburi' && (
          <div className="space-y-3">
            {jobs.length === 0 && <div className="text-sm text-slate-400">Niciun job încă.</div>}
            {jobs.map((j) => <JobProgress key={j.id} job={j} onRefresh={loadAll} />)}
            <p className="pt-2 text-xs text-slate-400">
              Pipeline demo <span className="font-mono">scan_demo</span> — etapele SAM2 → COLMAP → OpenMVS →
              consolidare sunt <strong>simulate</strong> la portal; aplicația RoCasScan rulează procesarea reală pe GPU.
            </p>
          </div>
        )}

        {tab === 'Artefacte' && (
          <div className="grid gap-5 lg:grid-cols-[1fr_1.2fr]">
            <div className="space-y-2">
              {artifacts.length === 0 && (
                <div className="text-sm text-slate-400">Nicio artefact încă. Finalizează un upload + job.</div>
              )}
              {(Array.isArray(artifacts) ? artifacts : []).map((a) => (
                <div key={a.id} className={`flex items-center justify-between gap-3 rounded-lg border bg-slate-900/80 p-3.5 ${
                  selected?.id === a.id ? 'ring-1 ring-cyan-600' : ''}`}>
                  <button className="min-w-0 text-left" onClick={() => setSelected(a)}>
                    <div className="truncate text-sm font-medium">{a.name}</div>
                    <div className="text-xs text-slate-400">
                      {a.kind} · {fmtMB(a.size_bytes)} MB · {fmtDate(a.created_date)}
                    </div>
                  </button>
                  <div className="flex items-center gap-1 shrink-0">
                    <Button size="icon" variant="ghost" title="Vizualizează 3D" onClick={() => setSelected(a)}>
                      <Eye className="h-4 w-4" />
                    </Button>
                    <a href={a.download_url} download
                      onClick={async (ev) => {
                        ev.preventDefault()
                        const res = await fetch(a.download_url, { headers: { Authorization: `Bearer ${rocasToken()}` } })
                        const blob = await res.blob()
                        const url = URL.createObjectURL(blob)
                        const el = document.createElement('a')
                        el.href = url; el.download = a.name; el.click()
                        URL.revokeObjectURL(url)
                      }}
                      className="inline-flex h-9 w-9 items-center justify-center rounded-md hover:bg-slate-100" title="Descarcă">
                      <Download className="h-4 w-4" />
                    </a>
                  </div>
                </div>
              ))}
            </div>
            <Viewer3D artifact={selected} token={rocasToken()} />
          </div>
        )}

        {tab === 'Copilot' && (
          <CopilotPanel project={project} onProjectChange={setProject} />
        )}

        {tab === 'Setări' && (
          <div className="max-w-lg space-y-4 rounded-lg border bg-slate-900/80 p-5">
            <div>
              <div className="text-sm font-medium">Nume proiect</div>
              <div className="mt-1.5 flex gap-2">
                <input className="flex-1 rounded-md border border-slate-700 px-3 py-2 text-sm"
                  value={project.name} onChange={(e) => setProject({ ...project, name: e.target.value })} />
                <Button variant="outline" onClick={async () => {
                  await rocas.patchProject(id, { name: project.name }); toast('Salvat')
                }}>Salvează</Button>
              </div>
            </div>
            <div className="border-t pt-4">
              <div className="text-sm font-medium">Model LLM per proiect</div>
              <div className="mt-1.5"><ModelPicker value={project.llm_model} onChange={async (m) => {
                const upd = await rocas.patchProject(id, { llm_model: m })
                setProject(upd)
                toast(`Model setat: ${m || '—'}`)
              }} /></div>
              <p className="mt-2 text-xs text-slate-400">
                Listă live din Ollama local (inclusiv modele :cloud) + modele cloud configurate la admin.
                Copilotul și SolidCraft folosesc acest model.
              </p>
            </div>
            <div className="border-t pt-4">
              <div className="text-sm font-medium">Vitrină publică</div>
              <div className="mt-1.5 flex items-center gap-2">
                <button
                  onClick={async () => {
                    const upd = await rocas.patchProject(id, { is_public: !project.is_public })
                    setProject(upd)
                    toast(upd.is_public ? 'Proiect publicat în vitrina publică' : 'Proiect retras din vitrină')
                  }}
                  className={`rounded-md border px-3 py-1.5 text-xs ${project.is_public
                    ? 'border-emerald-600 bg-emerald-50 text-emerald-800'
                    : 'border-slate-800 text-slate-400 hover:bg-slate-50'}`}>
                  {project.is_public ? 'Publicat — retrage' : 'Publică'}
                </button>
                <Link to="/vitrina" className="text-xs text-cyan-800 underline">Vezi vitrina</Link>
              </div>
            </div>
            <div>
              <div className="text-sm font-medium">Copilot LLM (D5)</div>
              <div className="mt-1.5 flex gap-2">
                {['off', 'local', 'cloud'].map((m) => (
                  <button key={m} onClick={() => setLLM(m)}
                    className={`rounded-md border px-3 py-1.5 text-xs ${project.llm_mode === m
                      ? 'border-cyan-700 bg-cyan-50 text-cyan-900' : 'border-slate-800 text-slate-400 hover:bg-slate-50'}`}>
                    {m}
                  </button>
                ))}
              </div>
              <p className="mt-2 text-xs text-slate-400">
                „local” = strict pe stația ta (OpenAI-compat configurat local), „cloud” = permite provider cloud.
                Copilotul portalului rulează rețete parametrice validate ca JSON.
              </p>
            </div>
            <div className="border-t pt-4">
              <div className="text-sm font-medium">Stiva LLM (nota v0.4)</div>
              <p className="mt-1 text-xs leading-relaxed text-slate-400">
                Ollama local · Ollama Cloud · orice endpoint OpenAI-compat (ex. Unsloth).
                Toggle-ul de mai sus decide nivelul permis pentru acest proiect; copilotul
                emite scripturi JSON SolidCraft validate ca schema, cu allowlist + istoric salvat.
              </p>
            </div>
            <div className="border-t pt-4">
              <div className="text-sm font-medium text-red-700">Zonă de pericol</div>
              <Button variant="outline" className="mt-2 border-red-200 text-red-700 hover:bg-red-50"
                onClick={removeProject}>Șterge definitiv proiectul</Button>
            </div>
          </div>
        )}
      </div>
    </PortalLayout>
  )
}
