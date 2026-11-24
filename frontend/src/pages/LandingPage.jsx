/* RoCasScan landing — unslop: real images, geometric design, dark navy + cyan. */
import React, { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { ArrowRight, Camera, Cpu, Layers, Boxes, ShieldCheck, Sparkles, ChevronDown } from 'lucide-react'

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

/* Brand mark RoCasScan — cub izometric în wireframe (SVG inline, fără glow). */
function BrandMark({ className = 'h-7 w-7' }) {
  return (
    <svg viewBox="0 0 32 32" fill="none" className={className} aria-hidden="true">
      <path d="M16 3 29 10.5v11L16 29 3 21.5v-11L16 3Z" stroke="currentColor" strokeWidth="1.6" />
      <path d="M16 3v13m0 0 13-4.5M16 16 3 11.5M16 16v13" stroke="currentColor" strokeWidth="1.2" opacity="0.7" />
      <circle cx="16" cy="16" r="1.6" fill="currentColor" />
    </svg>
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
      <text x="255" y="205" fill="#8FB7D0" fontSize="10" fontFamily="monospace">iOS · LiDAR + ~200 poze</text>
    </svg>
  )
}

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
            <Link to="/vitrina" className="hover:text-white transition-colors">Vitrină publică</Link>
          </nav>
          <Link to="/LoginPage"
            className="inline-flex items-center gap-1.5 rounded-md bg-cyan-500 px-3.5 py-2 text-sm font-medium text-[#06283D] hover:bg-cyan-400 transition-colors">
            Intră în portal <ArrowRight className="h-4 w-4" />
          </Link>
        </div>
      </header>

      {/* Hero cu imagine generată */}
      <section className="bg-[#0A1A3C] text-slate-100">
        <div className="mx-auto grid max-w-6xl gap-10 px-4 md:px-8 py-16 md:grid-cols-[1.15fr_0.85fr] md:items-center">
          <Reveal>
            <div className="text-[11px] font-medium uppercase tracking-[0.2em] text-cyan-300/90">
              portal web · scanare 3D fotogrametrică
            </div>
            <h1 className="mt-4 text-4xl font-semibold leading-[1.08] tracking-tight md:text-5xl">
              De la obiect real la model digital —<br />
              <span className="text-cyan-300">cu datele tale, la tine.</span>
            </h1>
            <p className="mt-5 max-w-xl text-[15px] leading-relaxed text-slate-300">
              Ecosistem local-first: captură iOS nativă în 3 stagii (obiect, LiDAR ~150
              scans multi-poziție, ~200 poze), procesare pe GPU-ul tău (COLMAP + OpenMVS)
              și CAD parametric cu copilot LLM. Portalul web ține login, proiecte, galerie
              draft, procesare, viewer 3D și export — datele stau pe serverul tău.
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
            <img src="/img/hero-workstation.jpg" alt="Postație de scanare 3D cu GPU și turntable"
              className="rounded-xl border border-white/10 shadow-2xl w-full object-cover"
              style={{ aspectRatio: '12/5' }} />
            <div className="mt-2 grid grid-cols-3 gap-3 text-center text-[11px] text-slate-400">
              <div><span className="text-cyan-300 font-medium">iOS · desktop</span></div>
              <div><span className="text-cyan-300 font-medium">GPU local</span></div>
              <div><span className="text-cyan-300 font-medium">STL · OBJ · PLY</span></div>
            </div>
          </Reveal>
        </div>
      </section>

      {/* Workflow vizual (imagine generată) */}
      <section className="border-y border-slate-200 bg-[#0C2148] py-4">
        <div className="mx-auto max-w-6xl px-4 md:px-8">
          <Reveal>
            <img src="/img/hero-workflow.jpg" alt="Flux scanare 3D: captură → point cloud → mesh → CAD model"
              className="w-full rounded-lg border border-white/10" />
          </Reveal>
        </div>
      </section>

      {/* Flux (4 pași cu imaginilie generate) */}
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
                <div className="h-full rounded-lg border border-slate-200 bg-white overflow-hidden">
                  {f.img && <img src={f.img} alt={f.t} className="w-full h-28 object-cover" />}
                  <div className={f.img ? 'p-5' : 'p-5 pt-6'}>
                    <div className="flex items-center gap-3">
                      <span className="font-mono text-xs text-cyan-700">{f.n}</span>
                      <div className="h-px flex-1 bg-slate-200" />
                    </div>
                    <div className="mt-3 font-medium">{f.t}</div>
                    <p className="mt-1.5 text-sm leading-relaxed text-slate-600">{f.d}</p>
                  </div>
                </div>
              </Reveal>
            ))}
          </div>
        </div>
      </section>

      {/* Capabilități cu imagini */}
      <section id="capabilitati" className="bg-[#F6F8FC] border-y border-slate-200">
        <div className="mx-auto max-w-6xl px-4 md:px-8 py-16">
          <Reveal>
            <h2 className="text-2xl font-semibold tracking-tight">Capabilitățile portalului</h2>
          </Reveal>
          <div className="mt-10 grid gap-6 md:grid-cols-3">
            {CAPS_IMG.map((c, i) => (
              <Reveal key={c.t} delay={i * 60}>
                <div className="h-full rounded-lg border border-slate-200 bg-white overflow-hidden hover:shadow-md transition-shadow">
                  <img src={c.img} alt={c.t} className="w-full h-36 object-cover" />
                  <div className="p-5">
                    <c.icon className="h-5 w-5 text-cyan-700 mb-2" />
                    <div className="font-medium">{c.t}</div>
                    <p className="mt-1.5 text-sm leading-relaxed text-slate-600">{c.d}</p>
                  </div>
                </div>
              </Reveal>
            ))}
          </div>
        </div>
      </section>

      {/* Întrebări frecvente */}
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

const FLOW = [
  { n: '01', t: 'Captură iOS nativă', d: '3 stagii pe iPhone cu LiDAR: identificare obiect (SAM2), ~150 scans multi-poziție cu ghidare pe ecran, ~200 poze upload chunked.', img: '/img/feature-capture.jpg' },
  { n: '02', t: 'Procesare GPU locală', d: 'Draftul așteaptă pe server; PC-ul Windows procesează COLMAP + OpenMVS, cu progres live aici, în portal.', img: '/img/feature-mesh.jpg' },
  { n: '03', t: 'Editor & CAD', d: 'Viewer curățare scan + SolidCraft parametric: sketch, extrude, sweep, loft — din rețetă validate, export STEP AP242.', img: '/img/feature-cad.jpg' },
  { n: '04', t: 'Copilot & export', d: 'Copilot LLM local sau cloud (per proiect): scripturi JSON SolidCraft; STL/OBJ → print, STEP → Fusion 360 & Blender.' },
]

const CAPS_IMG = [
  { icon: Camera, t: 'Captură iOS ghidată', d: 'Coaching overlay + acoperire live pe LiDAR; gratis pe propriul iPhone (Xcode, fără 99 USD/an).', img: '/img/feature-capture.jpg' },
  { icon: Cpu, t: 'Pipeline GPU local', d: 'Cozi hi / default / bulk; benchmark propriu: 2–4,5 h pe 3060, 45–110 min pe 4090 la ~200 poze.', img: '/img/feature-mesh.jpg' },
  { icon: Layers, t: 'CAD parametric SolidCraft', d: 'Motor CAD open-source (Rust, MIT/Apache): timeline parametric, STEP AP242, asamblări, sheet metal.', img: '/img/feature-cad.jpg' },
  { icon: Sparkles, t: 'Copilot LLM per proiect', d: 'Ollama local, Ollama Cloud sau orice endpoint OpenAI-compat — toggle strict per proiect, guardrails + allowlist.', img: '/img/hero-workstation.jpg' },
  { icon: ShieldCheck, t: 'Echipă privată & quota', d: 'Conturi 3–10 useri la lansare, quota pe utilizator, zero cloud implicit — decizi tu cu ce pleacă în cloud.', img: '/img/hero-workflow.jpg' },
  { icon: Boxes, t: 'Artefacte & export', d: 'Fiecare run → artefacte descărcabile SHA-256; STL print, OBJ cu UV, STEP pentru CAD round-trip.', img: '/img/feature-cad.jpg' },
]

const FAQ = [
  { q: 'Ce este RoCasScan, pe scurt?', a: 'Un ecosistem local-first de scanare 3D: aplicație iOS nativă pentru captură, aplicație Windows pentru procesarea pe GPU-ul tău, CAD parametric SolidCraft și, aici, portalul web pentru proiecte, draft, procesare, viewer și descărcare.' },
  { q: 'Datele mele pleacă în cloud?', a: 'Nu, implicit nu. Procesarea (COLMAP, OpenMVS) rulează pe GPU-ul tău, iar preview-ul RealityKit Object Capture e gratuit și on-device. Copilotul LLM se activează per proiect: Ollama local, Ollama Cloud sau endpoint OpenAI-compat — tu alegi, portalul respectă toggle-ul.' },
  { q: 'De ce nu se captează din browser?', a: 'Intenționat: captura LiDAR cere iOS nativ (ARKit). WebXR lipsește pe Safari iar getUserMedia nu expune adâncime — portalul web acoperă tot ce e după captură: proiecte, draft, procesare, viewer 3D și descărcare.' },
]
