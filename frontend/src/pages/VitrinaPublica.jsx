import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { BrandMark } from '@/components/rocas/PortalLayout'
import { vitrinaApi } from '@/api/rocas'

/* Vitrină publică: galeria scanărilor publicate de echipe (fără login). */
export default function VitrinaPublica() {
  const [items, setItems] = useState(null)
  useEffect(() => { vitrinaApi.list().then((d) => setItems(Array.isArray(d) ? d : [])).catch(() => setItems([])) }, [])
  return (
    <div className="min-h-screen bg-white text-slate-900">
      <header className="border-b border-white/10 bg-[#0A1A3C] text-slate-100">
        <div className="mx-auto flex h-16 max-w-6xl items-center justify-between px-4 md:px-8">
          <Link to="/" className="flex items-center gap-2.5">
            <BrandMark className="h-6 w-6 text-cyan-300" />
            <span className="font-semibold tracking-tight">RoCasScan</span>
          </Link>
          <Link to="/LoginPage" className="rounded-md bg-cyan-500 px-3.5 py-2 text-sm font-medium text-[#06283D] hover:bg-cyan-400">
            Intră în portal
          </Link>
        </div>
      </header>
      <section className="bg-[#0A1A3C] py-14 text-slate-100">
        <div className="mx-auto max-w-6xl px-4 md:px-8">
          <div className="text-[11px] font-medium uppercase tracking-[0.2em] text-cyan-300/90">vitrina publică</div>
          <h1 className="mt-3 text-3xl font-semibold tracking-tight md:text-4xl">Modele scanate de comunitate</h1>
          <p className="mt-3 max-w-2xl text-sm text-slate-300">
            Proiectele publicate de echipe — mesh consolidat, capturi și consolidări, disponibile pentru vizualizare
            și descărcare.
          </p>
        </div>
      </section>
      <section className="mx-auto max-w-6xl px-4 py-12 md:px-8">
        {items === null && <p className="text-sm text-slate-500">Se încarcă…</p>}
        {items?.length === 0 && (
          <div className="rounded-lg border border-dashed p-10 text-center text-sm text-slate-500">
            Încă nimic publicat. Publică un proiect din portal (Setări → Vitrină publică).
          </div>
        )}
        <div className="grid gap-4 md:grid-cols-3">
          {items?.map((it) => (
            <div key={it.project_id} className="rounded-lg border border-slate-200 bg-white p-5">
              <div className="text-sm font-medium">{it.name}</div>
              <p className="mt-1 line-clamp-2 min-h-[2.5rem] text-sm text-slate-500">{it.description || '—'}</p>
              <div className="mt-3 text-xs text-slate-400">
                {it.owner}{it.artifact && ` · ${it.artifact.name} (${it.artifact.format.toUpperCase()})`}
              </div>
            </div>
          ))}
        </div>
        <p className="mt-10 text-center text-xs text-slate-400">
          <Link to="/" className="underline hover:text-slate-600">Înapoi la prima pagina</Link>
        </p>
      </section>
    </div>
  )
}
