import { useEffect, useState } from 'react'
import { vitrinaApi } from '@/api/rocas'

/* Galeria vitrinei publice — folosită în pagina standalone /vitrina
   ȘI în interiorul portalului (/rocas/vitrina, în content area). */
export default function VitrinaGallery({ compact = false }) {
  const [items, setItems] = useState(null)
  useEffect(() => { vitrinaApi.list().then((d) => setItems(Array.isArray(d) ? d : [])).catch(() => setItems([])) }, [])
  return (
    <div className="space-y-5">
      {!compact && (
        <div>
          <div className="text-[11px] font-medium uppercase tracking-[0.2em] text-slate-400">vitrina publică</div>
          <h1 className="mt-2 text-2xl font-semibold tracking-tight">Modele scanate de comunitate</h1>
          <p className="mt-1 text-sm text-slate-400">
            Proiectele publicate de echipe — artefacte descărcabile public.
          </p>
        </div>
      )}
      {items === null && <p className="text-sm text-slate-400">Se încarcă…</p>}
      {items?.length === 0 && (
        <div className="rounded-lg border border-dashed p-10 text-center text-sm text-slate-400">
          Încă nimic publicat. Publică un proiect din tab-ul Setări.
        </div>
      )}
      <div className="grid gap-4 md:grid-cols-3">
        {items?.map((it) => (
          <div key={it.project_id} className="rounded-lg border border-slate-800 bg-slate-900/80 p-5">
            <div className="text-sm font-medium">{it.name}</div>
            <p className="mt-1 line-clamp-2 min-h-[2.5rem] text-sm text-slate-400">{it.description || '—'}</p>
            <div className="mt-3 text-xs text-slate-400">
              {it.owner}{it.artifact && ` · ${it.artifact.name} · ${it.artifact.format.toUpperCase()}`}
            </div>
            {it.artifact && (
              <a href={it.artifact.download_url} target="_blank" rel="noreferrer"
                className="mt-3 inline-block text-xs text-cyan-800 underline hover:no-underline">
                Descarcă artefactul
              </a>
            )}
          </div>
        ))}
      </div>
    </div>
  )
}
