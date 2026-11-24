import { useCallback, useEffect, useState } from 'react'
import { Link, useNavigate, useLocation } from 'react-router-dom'
import { ArrowUpRight, FolderPlus, Loader2, Trash2 } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Textarea } from '@/components/ui/textarea'
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from '@/components/ui/dialog'
import { Progress } from '@/components/ui/progress'
import PortalLayout from '@/components/rocas/PortalLayout'
import DeviceRegistry from '@/components/rocas/DeviceRegistry'
import AdminPanel from '@/components/rocas/AdminPanel'
import ModelPicker from '@/components/rocas/ModelPicker'
import { rocas, rocasToken } from '@/api/rocas'

const fmtGB = (b) => `${(b / (1024 * 1024 * 1024)).toFixed(2)} GB`
const LLM_CHIP = {
  off: 'bg-slate-100 text-slate-400', local: 'bg-emerald-50 text-emerald-700',
  cloud: 'bg-cyan-50 text-cyan-800',
}
const fmtDate = (d) => new Date(d).toLocaleDateString('ro-RO', { day: 'numeric', month: 'short', year: 'numeric' })

/* Dashboard: proiecte + quota (R2, R5) + registry dispozitive (R8). */
export default function RocasPortal() {
  const nav = useNavigate()
  const location = useLocation()
  const isDevices = location.pathname === '/rocas/dispozitive'
  const isAdmin = location.pathname === '/rocas/administrare'
  const [me, setMe] = useState(null)
  const [projects, setProjects] = useState(null)
  const [dialogOpen, setDialogOpen] = useState(false)
  const [form, setForm] = useState({ name: '', description: '', llm_mode: 'off', llm_model: '' })
  const [busy, setBusy] = useState(false)

  const load = useCallback(() => {
    rocas.me().then(setMe).catch(() => {})
    rocas.projects().then(setProjects).catch(() => setProjects([]))
  }, [])
  useEffect(() => { if (!rocasToken()) nav('/LoginPage'); else load() }, [isDevices]) // eslint-disable-line

  const create = async () => {
    if (!form.name.trim()) return
    setBusy(true)
    try {
      await rocas.createProject({ ...form, llm_model: form.llm_model || null })
      setDialogOpen(false); setForm({ name: '', description: '', llm_mode: 'off', llm_model: '' })
      load()
    } finally { setBusy(false) }
  }

  const del = async (id, name) => {
    if (!window.confirm(`Ștergi definitiv proiectul „${name}”? Capturile și artefactele lui dispar din listă.`)) return
    await rocas.deleteProject(id)
    load()
  }

  const pct = me ? Math.min(100, Math.round((me.quota.used_bytes / (me.quota.limit_bytes || 1)) * 100)) : 0

  return (
    <PortalLayout active={isAdmin ? '/rocas/administrare' : (isDevices ? '/rocas/dispozitive' : '/rocas')}>
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">
            {isAdmin ? 'Administrare' : isDevices ? 'Dispozitive' : 'Proiectele mele'}
          </h1>
          <p className="mt-1 text-sm text-slate-400">
            {isDevices
              ? 'Registry-ul dispozitivelor care rulează aplicația RoCasScan (heartbeat, lease demo 2 h).'
              : 'Panoul echipei — proiecte, capturi, joburi și artefacte, la un loc.'}
          </p>
        </div>
        {!isDevices && (
          <Button onClick={() => setDialogOpen(true)} className="bg-[#0A1A3C] hover:bg-[#12306B]">
            <FolderPlus className="h-4 w-4 mr-1.5" /> Proiect nou
          </Button>
        )}
      </div>

      {/* Quota (R5) */}
      {me && !isDevices && (
        <div className="mt-5 rounded-lg border bg-slate-900/80 p-4">
          <div className="flex items-center justify-between text-sm">
            <span className="font-medium">
              Spațiu folosit de {me.user.full_name}
            </span>
            <span className="text-slate-400">
              {fmtGB(me.quota.used_bytes)} / {fmtGB(me.quota.limit_bytes)} ({pct}%)
            </span>
          </div>
          <Progress value={pct} className="mt-2 h-1.5" />
        </div>
      )}

      {isDevices ? (
        <div className="mt-6 max-w-2xl"><DeviceRegistry /></div>
      ) : isAdmin ? (
        <div className="mt-6 max-w-3xl space-y-5">
          <AdminPanel />
          <DeviceRegistry />
        </div>
      ) : (
        <>
          {/* Grila de proiecte */}
          <div className="mt-6 grid gap-4 md:grid-cols-2 lg:grid-cols-3">
            {projects === null && (
              <div className="col-span-full flex items-center gap-2 py-10 text-sm text-slate-400">
                <Loader2 className="h-4 w-4 animate-spin" /> Se încarcă…
              </div>
            )}
            {projects?.length === 0 && (
              <div className="col-span-full rounded-lg border border-dashed p-10 text-center text-sm text-slate-400">
                Niciun proiect încă. Apasă „Proiect nou” și pornește primul.
              </div>
            )}
            {projects?.map((p) => (
              <div key={p.id} className="group relative rounded-lg border bg-slate-900/80 p-5 transition-shadow hover:shadow-[0_1px_3px_rgba(10,26,60,0.12)]">
                <div className="flex items-start justify-between gap-2">
                  <Link to={`/rocas/proiect/${p.id}`} className="font-medium hover:text-cyan-800">
                    {p.name}
                  </Link>
                  <button onClick={() => del(p.id, p.name)} title="Șterge proiectul"
                    className="text-slate-300 hover:text-red-600 transition-colors" aria-label={`Șterge ${p.name}`}>
                    <Trash2 className="h-4 w-4" />
                  </button>
                </div>
                <p className="mt-1 line-clamp-2 min-h-[2.5rem] text-sm text-slate-400">
                  {p.description || 'Fără descriere.'}
                </p>
                <div className="mt-3 flex items-center gap-2 text-xs">
                  <span className={`rounded px-1.5 py-0.5 ${LLM_CHIP[p.llm_mode]}`}>
                    copilot {p.llm_mode}
                  </span>
                  <span className="text-slate-400">{p.uploads_count} capturi · {p.jobs_count} joburi</span>
                </div>
                <div className="mt-3 flex items-center justify-between border-t border-slate-800 pt-3 text-xs text-slate-400">
                  {fmtDate(p.created_date)}
                  <Link to={`/rocas/proiect/${p.id}`}
                    className="inline-flex items-center gap-1 text-cyan-800 opacity-0 transition-opacity group-hover:opacity-100">
                    deschide <ArrowUpRight className="h-3.5 w-3.5" />
                  </Link>
                </div>
              </div>
            ))}
          </div>
        </>
      )}

      {/* Dialog proiect nou */}
      <Dialog open={dialogOpen} onOpenChange={setDialogOpen}>
        <DialogContent className="sm:max-w-md">
          <DialogHeader>
            <DialogTitle>Proiect nou</DialogTitle>
          </DialogHeader>
          <div className="space-y-4 py-1">
            <div className="space-y-1.5">
              <Label htmlFor="pname">Nume</Label>
              <Input id="pname" value={form.name} placeholder="Vitrina muzeului"
                onChange={(e) => setForm({ ...form, name: e.target.value })} />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="pdesc">Descriere (opțional)</Label>
              <Textarea id="pdesc" rows={2} value={form.description}
                onChange={(e) => setForm({ ...form, description: e.target.value })} />
            </div>
            <div className="space-y-1.5">
              <Label>Model LLM (Ollama local sau cloud)</Label>
              <ModelPicker value={form.llm_model} onChange={(m) => setForm({ ...form, llm_model: m })} />
            </div>
            <div className="space-y-1.5">
              <Label onClick={(e) => e.preventDefault()}>Copilot LLM la creare</Label>
              <div className="flex gap-2">
                {['off', 'local', 'cloud'].map((m) => (
                  <button key={m} type="button" onClick={() => setForm({ ...form, llm_mode: m })}
                    className={`rounded-md border px-3 py-1.5 text-xs ${
                      form.llm_mode === m ? 'border-cyan-700 bg-cyan-50 text-cyan-900' : 'border-slate-800 text-slate-400'}`}>
                    {m}
                  </button>
                ))}
              </div>
            </div>
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setDialogOpen(false)}>Renunță</Button>
            <Button onClick={create} disabled={busy || !form.name.trim()} className="bg-[#0A1A3C] hover:bg-[#12306B]">
              {busy && <Loader2 className="h-4 w-4 mr-1.5 animate-spin" />} Creează
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </PortalLayout>
  )
}
