import { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { Loader2 } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { BrandMark } from '@/components/rocas/PortalLayout'
import { rocas, rocasLogin, rocasLogout, rocasToken } from '@/api/rocas'

/* R1: autentificare locală a echipei private — înregistrare sau conectare. */
export default function RocasLoginPage() {
  const nav = useNavigate()
  const [tab, setTab] = useState('login') // login | register
  // Persistență sesiune: token existent și valid → intrăm direct (fără re-login).
  useEffect(() => {
    let alive = true
    if (rocasToken()) {
      rocas.me().then(() => { if (alive) nav('/rocas', { replace: true }) })
        .catch(() => { if (alive) rocasLogout() })
    }
    return () => { alive = false }
  }, []) // eslint-disable-line react-hooks/exhaustive-deps

  const [form, setForm] = useState({ email: '', full_name: '', password: '' })
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  const submit = async (e) => {
    e.preventDefault()
    setBusy(true); setError('')
    try {
      const data = tab === 'login'
        ? await rocas.login({ email: form.email, password: form.password })
        : await rocas.register(form)
      rocasLogin(data.access_token, data.user)
      nav('/rocas')
    } catch (err) {
      setError(err.message || 'Credențiale invalide')
    } finally { setBusy(false) }
  }

  return (
    <div className="grid min-h-screen md:grid-cols-[1.1fr_1fr]">
      {/* Panou identitate */}
      <div className="hidden md:flex flex-col justify-between bg-[#0A1A3C] p-10 text-slate-100">
        <Link to="/" className="flex items-center gap-2.5">
          <BrandMark className="h-7 w-7 text-cyan-300" />
          <span className="font-semibold tracking-tight">RoCasScan</span>
        </Link>
        <div>
          <h1 className="text-3xl font-semibold leading-tight tracking-tight">
            Portalul echipei tale<br />de scanare 3D.
          </h1>
          <ul className="mt-6 space-y-3 text-sm text-slate-300">
            <li className="flex gap-3"><span className="font-mono text-cyan-300">01</span> Proiecte și quota per utilizator</li>
            <li className="flex gap-3"><span className="font-mono text-cyan-300">02</span> Capturi cu încărcare chunked (8 MB, reluare)</li>
            <li className="flex gap-3"><span className="font-mono text-cyan-300">03</span> Joburi cu progres live și artefacte descărcabile</li>
            <li className="flex gap-3"><span className="font-mono text-cyan-300">04</span> Copilot parametric — local sau cloud, per proiect</li>
          </ul>
        </div>
        <div className="text-xs text-slate-500">
          Conturile sunt locale echipei. Procesarea rămâne pe GPU-ul tău.
        </div>
      </div>

      {/* Formular */}
      <div className="flex items-center justify-center bg-[#F6F8FC] p-6">
        <div className="w-full max-w-sm">
          <div className="mb-6 flex md:hidden items-center gap-2.5">
            <BrandMark className="h-6 w-6 text-[#0A1A3C]" />
            <span className="font-semibold">RoCasScan</span>
          </div>
          <div className="flex rounded-lg border border-slate-200 bg-white p-1">
            {['login', 'register'].map((k) => (
              <button key={k} onClick={() => { setTab(k); setError('') }}
                className={`flex-1 rounded-md px-3 py-2 text-sm transition-colors ${
                  tab === k ? 'bg-[#0A1A3C] text-white' : 'text-slate-600 hover:text-slate-900'}`}>
                {k === 'login' ? 'Conectare' : 'Înregistrare'}
              </button>
            ))}
          </div>

          <form onSubmit={submit} className="mt-5 space-y-4">
            {tab === 'register' && (
              <div className="space-y-1.5">
                <Label htmlFor="full_name">Nume complet</Label>
                <Input id="full_name" required minLength={2} value={form.full_name}
                  onChange={(e) => setForm({ ...form, full_name: e.target.value })}
                  placeholder="Casian Toadere" autoComplete="name" />
              </div>
            )}
            <div className="space-y-1.5">
              <Label htmlFor="email">E-mail</Label>
              <Input id="email" type="email" required value={form.email}
                onChange={(e) => setForm({ ...form, email: e.target.value })}
                placeholder="nume@echipa.ro" autoComplete="email" />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="password">Parolă</Label>
              <Input id="password" type="password" required minLength={8} value={form.password}
                onChange={(e) => setForm({ ...form, password: e.target.value })}
                placeholder="minim 8 caractere" autoComplete={tab === 'login' ? 'current-password' : 'new-password'} />
            </div>
            {error && <p className="text-sm text-red-600">{error}</p>}
            <Button type="submit" disabled={busy}
              className="w-full bg-[#0A1A3C] hover:bg-[#12306B]">
              {busy && <Loader2 className="h-4 w-4 mr-2 animate-spin" />}
              {tab === 'login' ? 'Conectează-te' : 'Creează contul'}
            </Button>
          </form>

          <p className="mt-6 text-center text-xs text-slate-500">
            <Link to="/" className="underline hover:text-slate-700">Înapoi la pagina publică</Link>
          </p>
        </div>
      </div>
    </div>
  )
}
