import { useState, useEffect } from 'react'
import { LayoutDashboard, Settings2, Boxes, Landmark, ChevronLeft, ChevronRight } from 'lucide-react'
import { Link, useNavigate } from 'react-router-dom'
import { Button } from '@/components/ui/button'
import { rocasLogout, rocasUser } from '@/api/rocas'
import { cn } from '@/lib/utils'

/* Brand mark RoCasScan — cub izometric în wireframe (SVG inline, fără glow). */
export function BrandMark({ className = 'h-7 w-7' }) {
  return (
    <svg viewBox="0 0 32 32" fill="none" className={className} aria-hidden="true">
      <path d="M16 3 29 10.5v11L16 29 3 21.5v-11L16 3Z" stroke="currentColor" strokeWidth="1.6" />
      <path d="M16 3v13m0 0 13-4.5M16 16 3 11.5M16 16v13" stroke="currentColor" strokeWidth="1.2" opacity="0.7" />
      <circle cx="16" cy="16" r="1.6" fill="currentColor" />
    </svg>
  )
}

const NAV = [
  { to: '/rocas', label: 'Proiecte', icon: LayoutDashboard },
  { to: '/rocas/solidcraft', label: 'SolidCraft', icon: Boxes },
  { to: '/rocas/administrare', label: 'Administrare', icon: Settings2 },
  { to: '/rocas/vitrina', label: 'Vitrină publică', icon: Landmark },
]

export default function PortalLayout({ children, active = '/rocas' }) {
  const nav = useNavigate()
  const user = rocasUser()
  const [open, setOpen] = useState(false)
  const [collapsed, setCollapsed] = useState(() => localStorage.getItem('rc_collapsed') !== '0')
  const logout = () => { rocasLogout(); nav('/LoginPage') }
  return (
    <div className="min-h-screen bg-[#0A1220] text-slate-200">
      {/* Bară laterală (desktop) */}
      <aside className={
        'hidden md:flex fixed inset-y-0 left-0 ' + (collapsed ? 'w-14' : 'w-60') +
        ' flex-col bg-[#0A1A3C] text-slate-100 transition-[width] duration-200'
      }>
        <div className={'flex items-center h-16 border-b border-white/10 ' + (collapsed ? 'justify-center' : 'gap-2.5 px-5')}>
          <BrandMark className="h-7 w-7 shrink-0 text-cyan-300" />
          {!collapsed && (
            <div className="leading-tight">
              <div className="font-semibold tracking-tight">RoCasScan</div>
              <div className="text-[11px] text-slate-400">portal web</div>
            </div>
          )}
        </div>
        <nav className="flex-1 px-2 py-4 space-y-1">
          {NAV.map((n) => (
            <Link key={n.to} to={n.to} title={collapsed ? n.label : undefined}
              className={'relative flex items-center rounded-md text-sm ' + (collapsed ? 'justify-center px-0 py-2.5' : 'gap-2.5 px-3 py-2')}>
              {active === n.to && (
                <span className="absolute left-0 top-1.5 bottom-1.5 w-0.5 rounded-full bg-cyan-400" aria-hidden="true" />
              )}
              <n.icon className={'h-4 w-4 shrink-0 ' + (active === n.to ? 'text-cyan-300' : 'text-slate-400')} />
              {!collapsed && <span className={active === n.to ? 'text-white' : 'text-slate-300'}>{n.label}</span>}
            </Link>
          ))}
        </nav>
        {!collapsed && (
          <div className="px-4 py-3 border-t border-white/10 text-xs text-slate-400">
            <div className="truncate mb-2 text-slate-200">{user?.email || 'cont local'}</div>
            <button onClick={logout} className="hover:text-white transition-colors">Deconectare</button>
          </div>
        )}
        <button onClick={() => { const v = !collapsed; setCollapsed(v); localStorage.setItem('rc_collapsed', v ? '1' : '0') }}
          title={collapsed ? 'Bară laterală extinsă' : 'Restrânge'}
          className="absolute -right-0 bottom-24 hidden md:flex h-6 w-6 items-center justify-center rounded-l-md bg-[#0A1A3C] border border-white/10 text-slate-300 hover:text-white">
          {collapsed ? <ChevronRight className="h-3.5 w-3.5" /> : <ChevronLeft className="h-3.5 w-3.5" />}
        </button>
      </aside>

      {/* Bară sus (mobil) */}
      <header className="md:hidden sticky top-0 z-20 flex items-center justify-between h-14 px-4 bg-[#0A1A3C] text-slate-100">
        <button className="flex items-center gap-2" onClick={() => setOpen(!open)}>
          <BrandMark className="h-6 w-6 text-cyan-300" />
          <span className="font-semibold">RoCasScan</span>
        </button>
        <button onClick={logout} className="text-xs text-slate-300 hover:text-white">Deconectare</button>
      </header>
      {open && (
        <nav className="md:hidden px-4 py-2 bg-[#0A1A3C] text-slate-200 border-b border-white/10">
          {NAV.map((n) => (
            <Link key={n.to} to={n.to} onClick={() => setOpen(false)}
              className={cn('block py-2 text-sm', active === n.to && 'text-white')}>{n.label}</Link>
          ))}
        </nav>
      )}

      <main className={'transition-[padding] duration-200 ' + (collapsed ? 'md:pl-14' : 'md:pl-60')}>
        <div className="mx-auto max-w-6xl px-4 md:px-8 py-6">{children}</div>
      </main>
    </div>
  )
}
