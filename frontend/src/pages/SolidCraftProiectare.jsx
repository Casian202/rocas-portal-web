import { useEffect, useState } from 'react'
import { ExternalLink, RefreshCw, Wrench } from 'lucide-react'
import PortalLayout from '@/components/rocas/PortalLayout'
import { rocas } from '@/api/rocas'
import { useNavigate } from 'react-router-dom'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'

const DEFAULT_ENGINE_URL = 'http://solidcraft-engine:7400'

/* „SolidCraft — Proiectare”: ecran dreapta-toate = iframe către motorul SolidCraft,
   integrat cu portalul (proiect, artefact sursă, script). Pagina NU construiește
   SolidCraft — îl găzduiește; motorul e configurabil din Administrare. */
export default function SolidCraftProiectare() {
  const [engineUrl, setEngineUrl] = useState(DEFAULT_ENGINE_URL)
  const [urlInput, setUrlInput] = useState(DEFAULT_ENGINE_URL)
  const [isAdmin, setIsAdmin] = useState(false)
  const [iframeKey, setIframeKey] = useState(0)
  const [projects, setProjects] = useState([])

  useEffect(() => {
    rocas.adminGet('solidcraft')
      .then((r) => { setEngineUrl(r.value?.engine_url || DEFAULT_ENGINE_URL); setUrlInput(r.value?.engine_url || DEFAULT_ENGINE_URL); setIsAdmin(true) })
      .catch(() => setIsAdmin(false))
    rocas.projects().then((d) => setProjects(Array.isArray(d) ? d : [])).catch(() => {})
  }, [])

  const saveUrl = async () => {
    await rocas.adminPut('solidcraft', { ...(await rocas.adminGet('solidcraft').then((r) => r.value)), engine_url: urlInput })
    setEngineUrl(urlInput)
    setIframeKey((k) => k + 1)
  }

  const navigate = useNavigate()
  return (
    <PortalLayout active="/rocas/solidcraft">
      <div className="flex items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">SolidCraft — Proiectare</h1>
          <p className="mt-1 text-sm text-slate-500">
            Modelarea parametrice rulează aici, în motorul SolidCraft; portalul leagă proiectul,
            scanarea sursă și scripturile. Pagina găzduiește motorul, nu îl re-implementează.
          </p>
        </div>
        <div className="hidden md:flex items-center gap-2">
          <a href={engineUrl} target="_blank" rel="noreferrer" title="Deschide SolidCraft separat"
            className="inline-flex h-8 w-8 items-center justify-center rounded-md border border-slate-200 bg-white hover:bg-slate-50">
            <ExternalLink className="h-4 w-4 text-slate-500" />
          </a>
          <button onClick={() => setIframeKey((k) => k + 1)} title="Reîncarcă"
            className="inline-flex h-8 w-8 items-center justify-center rounded-md border border-slate-200 bg-white hover:bg-slate-50">
            <RefreshCw className="h-4 w-4 text-slate-500" />
          </button>
        </div>
      </div>

      {/* URL motor: editabil doar de admin (Administrare are același câmp) */}
      {isAdmin && (
        <div className="mt-4 flex items-end gap-2">
          <div className="flex-1">
            <label className="text-xs font-medium text-slate-600">URL motor SolidCraft</label>
            <Input value={urlInput} onChange={(e) => setUrlInput(e.target.value)} className="text-xs" />
          </div>
          <Button size="sm" variant="outline" onClick={saveUrl}>Aplică</Button>
        </div>
      )}

      <div className="mt-4 grid gap-4 lg:grid-cols-[280px_1fr]">
        {/* stânga: integrare cu portalul */}
        <div className="space-y-4">
          <div className="rounded-lg border bg-white p-4">
            <div className="text-sm font-medium">Importă scanarea</div>
            <div className="mt-2 space-y-1.5 text-xs">
              {projects.length === 0 && <p className="text-slate-500">Niciun proiect încă.</p>}
              {projects.map((pr) => (
                <button key={pr.id} onClick={() => navigate(`/rocas/proiect/${pr.id}`)}
                  className="w-full text-left rounded-md border px-2.5 py-2 hover:bg-slate-50 transition-colors">
                  <div className="truncate font-medium text-slate-700">{pr.name}</div>
                  <div className="text-slate-400">{pr.uploads_count} capturi · {pr.jobs_count} joburi</div>
                </button>
              ))}
            </div>
          </div>
          <div className="rounded-lg border bg-white p-4 text-xs text-slate-500 space-y-2">
            <div className="flex items-center gap-2 text-sm font-medium text-slate-700">
              <Wrench className="h-4 w-4 text-cyan-700" /> Cum se leagă portalul de motor
            </div>
            <p>Copilotul folosește modelul stabilit per proiect; scripturile JSON ajung în
              scriptul SolidCraft din stânga motorului, cu validare `jsonschema`.</p>
            <a href="/rocas" className="inline-block text-cyan-800 underline">Înapoi la proiecte</a>
          </div>
        </div>

        {/* dreapta: iframe motor SolidCraft (ecran plin) */}
        <div className="relative overflow-hidden rounded-lg border bg-[#F6F8FC]" style={{ height: 'calc(100vh - 260px)', minHeight: 420 }}>
          {/* Mixed-content safe: URL intern (ne-accesibil public) → placeholder din portal */}
          <iframe key={iframeKey}
            src={/^[a-z]+:\/\/[^/]*solidcraft-engine/.test(engineUrl) ? '/solidcraft-placeholder.html' : engineUrl}
            title="SolidCraft Engine" className="absolute inset-0 h-full w-full bg-white" />
          <div className="absolute left-3 top-3 rounded bg-black/60 px-2 py-1 text-[11px] text-slate-200">
            motor: {engineUrl}
          </div>
        </div>
      </div>
    </PortalLayout>
  )
}
