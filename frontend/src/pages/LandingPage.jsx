import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { ArrowRight, Camera, Cpu, Layers, Boxes, ShieldCheck, Sparkles } from 'lucide-react'
import { BrandMark } from '@/components/rocas/PortalLayout'

/* Reveal la scroll — IntersectionObserver, fără librării. */
function Reveal({ children, delay = 0, className = '' }) {
  const ref = useRef(null)
  const [seen, setSeen] = useState(false)
  useEffect(() => {
    const el = ref.current
    if (!el) return undefined
    const io = new IntersectionObserver(([e]) => {
      if (e.isIntersecting) { setSeen(true); io.disconnect() }
    }, { threshold: 0.15 })
    io.observe(el)
    return () => io.disconnect()
  }, [])
  return (
    <div ref={ref} className={className}
      style={{ opacity: seen ? 1 : 0, transform: seen ? 'none' : 'translateY(14px)',
               transition: `opacity 500ms ease ${delay}ms, transform 500ms ease ${delay}ms` }}>
      {children}
    </div>
  )
}

/* Wireframe izometric static (SVG) — identitate tehnică, nu decorativă. */
function WireMesh() {
  return (
    <svg viewBox="0 0 420 320" fill="none" className="w-full max-w-md" aria-hidden="true">
      <g stroke="#7FB8D8" strokeWidth="1" opacity="0.9">
        <path d="M210 40 L340 100 L340 220 L210 285 L80 220 L80 100 Z" />
        <path d="M210 40 L210 160 L340 220 M210 160 L80 220 M210 160 L340 100 M210 160 L80 100" />
        <path d="M125 70 L295 70 L295 190 L125 190 Z" opacity="0.35" />
        <path d="M125 70 L210 40 M295 70 L340 100 M295 190 L340 220 M125 190 L80 220" opacity="0.35" />
      </g>
      {[[210, 40], [340, 100], [340, 220], [210, 285], [80, 220], [80, 100], [210, 160]].map(([x, y], i) => (
        <circle key={i} cx={x} cy={y} r="3" fill="#22D3EE" />
      ))}
      <text x="255" y="205" fill="#8FB7D0" fontSize="10" fontFamily="monospace">mesh · 4 etape</text>
    </svg>
  )
}

const FLOW = [
  { n: '01', t: 'Captură ghidată', d: 'Aplicația RoCasScan plimbă camera în jurul obiectului și verifică acoperirea în timp real.' },
  { n: '02', t: 'Aliniere multi-view', d: 'Segmentare SAM2 + aliniere COLMAP, rulate pe GPU-ul tău local — nimic pleacă din LAN.' },
  { n: '03', t: 'Reconstrucție densă', d: 'OpenMVS produce mesh-ul dens; îl consolidezi și îl netezești în editorul parametric.' },
  { n: '04', t: 'Export CAD-ready', d: 'STL pentru print, OBJ cu UV, PLY pentru puncte, STEP pentru modelarea parametrică.' },
]

const CAPS = [
  { icon: Camera, t: 'Captură ghidată', d: 'Feedback live de acoperire și calitate, direct pe telefon sau desktop.' },
  { icon: Cpu, t: 'Pipeline GPU local', d: 'Cozi hi / default / bulk. Procesarea rămâne pe stația ta, cu progres în portal.' },
  { icon: Layers, t: 'Editor parametric', d: 'Undo / redo, TransformControls, decimare și netezire controlate numeric.' },
  { icon: Sparkles, t: 'Copilot LLM', d: 'Rețete parametrice curate — toggle local/cloud per proiect, istoric salvat.' },
  { icon: ShieldCheck, t: 'Echipă privată', d: 'Conturi pe echipă cu quota per utilizator. Zero cloud implicit, decizi tu.' },
  { icon: Boxes, t: 'Artefacte versionate', d: 'Fiecare run produce artefacte descărcabile, cu SHA-256 și dimensiuni clare.' },
]

const STATS = [
  { v: '8 MB', l: 'chunk-uri cu reluare' },
  { v: '4', l: 'etape în pipeline' },
  { v: '3', l: 'moduri copilot per proiect' },
  { v: '24 h', l: 'lease dispozitiv în RoCasScan' },
]

const FAQ = [
  { q: 'Ce este RoCasScan, pe scurt?', a: 'Un sistem complet de scanare 3D fotogrametrică: aplicație de captură, pipeline GPU local, editor parametric și, aici, portalul web de administrare a proiectelor și artefactelor.' },
  { q: 'Datele mele pleacă în cloud?', a: 'Nu, implicit nu. Procesarea (SAM2, COLMAP, OpenMVS) rulează pe GPU-ul local. Copilotul se activează per proiect: local sau cloud, deci tu alegi, iar portalul respectă acel toggle.' },
  { q: 'Ce face exact acest portal web?', a: 'Gestionează conturile echipelor, proiectele, încărcarea capturilor (chunk-uri cu reluare), joburile de procesare cu progres live, artefactele cu descărcare și copilotul per proiect.' },
]

export default function LandingPage() {
  return (
    <div className="bg-white text-slate-900">
      {/* Nav */}
      <header className="sticky top-0 z-30 border-b border-white/10 bg-[#0A1A3C]/95 backdrop-blur text-slate-100">
        <div className="mx-auto flex h-16 max-w-6xl items-center justify-between px-4 md:px-8">
          <div className="flex items-center gap-2.5">
            <BrandMark className="h-6 w-6 text-cyan-300" />
            <span className="font-semibold tracking-tight">RoCasScan</span>
          </div>
          <nav className="hidden md:flex items-center gap-7 text-sm text-slate-300">
            <a href="#flux" className="hover:text-white transition-colors">Flux</a>
            <a href="#capabilitati" className="hover:text-white transition-colors">Capabilități</a>
            <a href="#intrebari" className="hover:text-white transition-colors">Întrebări</a>
          </nav>
          <Link to="/LoginPage"
            className="inline-flex items-center gap-1.5 rounded-md bg-cyan-500 px-3.5 py-2 text-sm font-medium text-[#06283D] hover:bg-cyan-400 transition-colors">
            Intră în portal <ArrowRight className="h-4 w-4" />
          </Link>
        </div>
      </header>

      {/* Hero */}
      <section className="bg-[#0A1A3C] text-slate-100">
        <div className="mx-auto grid max-w-6xl gap-10 px-4 md:px-8 py-20 md:grid-cols-[1.15fr_0.85fr] md:items-center">
          <Reveal>
            <div className="text-[11px] font-medium uppercase tracking-[0.2em] text-cyan-300/90">
              portal web · scanare 3D fotogrametrică
            </div>
            <h1 className="mt-4 text-4xl font-semibold leading-[1.08] tracking-tight md:text-5xl">
              De la obiect real la model digital —<br />
              <span className="text-cyan-300">cu datele tale, la tine.</span>
            </h1>
            <p className="mt-5 max-w-xl text-[15px] leading-relaxed text-slate-300">
              RoCasScan unește captura fotogrametrică ghidată, procesarea pe GPU local
              (SAM2 → COLMAP → OpenMVS) și un editor parametric. Portalul web ține proiectele,
              capturile, joburile și artefactele la un loc — cu conturi, quota și copilot LLM
              per proiect.
            </p>
            <div className="mt-8 flex flex-wrap items-center gap-3">
              <Link to="/LoginPage"
                className="inline-flex items-center gap-2 rounded-md bg-cyan-500 px-5 py-2.5 text-sm font-medium text-[#06283D] hover:bg-cyan-400 transition-colors">
                Începe un proiect <ArrowRight className="h-4 w-4" />
              </Link>
              <a href="#flux"
                className="inline-flex items-center gap-2 rounded-md border border-white/20 px-5 py-2.5 text-sm text-slate-200 hover:bg-white/5 transition-colors">
                Vezi fluxul
              </a>
            </div>
          </Reveal>
          <Reveal delay={120}>
            <div className="rounded-xl border border-white/10 bg-[#0C2148] p-6">
              <WireMesh />
              <div className="mt-2 grid grid-cols-3 gap-3 border-t border-white/10 pt-4 text-center">
                {[['Captură', 'iOS · desktop'], ['Procesare', 'GPU local'], ['Export', 'STL · OBJ · PLY']].map(([t, s]) => (
                  <div key={t}>
                    <div className="text-sm font-medium">{t}</div>
                    <div className="text-[11px] text-slate-400">{s}</div>
                  </div>
                ))}
              </div>
            </div>
          </Reveal>
        </div>
      </section>

      {/* Flux (bandă albă, ordine cronologică cu linie de proces) */}
      <section id="flux" className="border-t border-slate-200 bg-white">
        <div className="mx-auto max-w-6xl px-4 md:px-8 py-16">
          <Reveal>
            <h2 className="text-2xl font-semibold tracking-tight">Fluxul complet, în patru pași</h2>
            <p className="mt-2 max-w-2xl text-sm text-slate-600">
              Fiecare pas produce date verificabile — hash-uri, progres live în portal, artefacte descărcabile.
            </p>
          </Reveal>
          <div className="mt-10 grid gap-4 md:grid-cols-4">
            {FLOW.map((f, i) => (
              <Reveal key={f.n} delay={i * 80}>
                <div className="h-full rounded-lg border border-slate-200 bg-white p-5">
                  <div className="flex items-center gap-3">
                    <span className="font-mono text-xs text-cyan-700">{f.n}</span>
                    <div className="h-px flex-1 bg-slate-200" />
                  </div>
                  <div className="mt-3 font-medium">{f.t}</div>
                  <p className="mt-1.5 text-sm leading-relaxed text-slate-600">{f.d}</p>
                </div>
              </Reveal>
            ))}
          </div>
        </div>
      </section>

      {/* Capabilități */}
      <section id="capabilitati" className="bg-[#F6F8FC] border-y border-slate-200">
        <div className="mx-auto max-w-6xl px-4 md:px-8 py-16">
          <Reveal>
            <h2 className="text-2xl font-semibold tracking-tight">Capabilitățile portalului</h2>
          </Reveal>
          <div className="mt-10 grid gap-4 md:grid-cols-3">
            {CAPS.map((c, i) => (
              <Reveal key={c.t} delay={i * 60}>
                <div className="h-full rounded-lg border border-slate-200 bg-white p-5">
                  <c.icon className="h-5 w-5 text-cyan-700" />
                  <div className="mt-3 font-medium">{c.t}</div>
                  <p className="mt-1.5 text-sm leading-relaxed text-slate-600">{c.d}</p>
                </div>
              </Reveal>
            ))}
          </div>
          {/* Bandă cifre */}
          <Reveal delay={100}>
            <div className="mt-10 grid grid-cols-2 gap-px overflow-hidden rounded-lg border border-slate-200 bg-slate-200 md:grid-cols-4">
              {STATS.map((s) => (
                <div key={s.l} className="bg-white px-5 py-6 text-center">
                  <div className="text-2xl font-semibold tracking-tight">{s.v}</div>
                  <div className="mt-1 text-xs text-slate-500">{s.l}</div>
                </div>
              ))}
            </div>
          </Reveal>
        </div>
      </section>

      {/* Întrebări */}
      <section id="intrebari" className="bg-white">
        <div className="mx-auto max-w-3xl px-4 py-16 md:px-8">
          <Reveal>
            <h2 className="text-2xl font-semibold tracking-tight">Întrebări frecvente</h2>
          </Reveal>
          <div className="mt-8 space-y-3">
            {FAQ.map((f, i) => (
              <Reveal key={f.q} delay={i * 60}>
                <details className="group rounded-lg border border-slate-200 bg-white px-5 py-4">
                  <summary className="cursor-pointer list-none text-sm font-medium group-open:text-cyan-800">
                    {f.q}
                  </summary>
                  <p className="mt-2.5 text-sm leading-relaxed text-slate-600">{f.a}</p>
                </details>
              </Reveal>
            ))}
          </div>
        </div>
      </section>

      {/* CTA final */}
      <section className="bg-[#0A1A3C] text-slate-100">
        <div className="mx-auto max-w-6xl px-4 py-14 md:px-8">
          <Reveal>
            <div className="flex flex-col items-start justify-between gap-6 md:flex-row md:items-center">
              <div>
                <h2 className="text-2xl font-semibold tracking-tight">Ești pregătit pentru primul proiect?</h2>
                <p className="mt-2 text-sm text-slate-400">
                  Creează contul, pornește un proiect și încarcă prima captură — în mai puțin de un minut.
                </p>
              </div>
              <Link to="/LoginPage"
                className="inline-flex shrink-0 items-center gap-2 rounded-md bg-cyan-500 px-6 py-3 text-sm font-medium text-[#06283D] hover:bg-cyan-400 transition-colors">
                Intră în portal <ArrowRight className="h-4 w-4" />
              </Link>
            </div>
          </Reveal>
        </div>
      </section>

      <footer className="border-t border-white/10 bg-[#0A1A3C] py-8 text-slate-400">
        <div className="mx-auto flex max-w-6xl flex-col gap-3 px-4 text-xs md:flex-row md:items-center md:justify-between md:px-8">
          <div className="flex items-center gap-2 text-slate-300">
            <BrandMark className="h-4 w-4 text-cyan-300" /> RoCasScan — portal web
          </div>
          <div>
            Porțiunea web a ecosistemului RoCasScan (captura și pipeline-ul GPU rulează în aplicația dedicată).
            Demo simulat pentru joburi, marcat explicit în interfață.
          </div>
        </div>
      </footer>
    </div>
  )
}
