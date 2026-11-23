import { useState } from 'react'
import { useNavigate, Link } from 'react-router-dom'
import { api } from '@/api/apiClient'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { toast } from 'sonner'

// Pattern generic: login prin email+paro; JWT de la {{PROFILE_LOGIN_ENDPOINT}} (v. apiClient bloc "auth")
// Pentru Entra ID/MSAL: patternul exista in apiClient (microsoft_login fallback) + templates/_reference
export default function LoginPage() {
  const nav = useNavigate()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [loading, setLoading] = useState(false)
  const onSubmit = async (e) => {
    e.preventDefault()
    setLoading(true)
    try {
      const { data } = await api.auth.login({ email, password }) // {{PROFILE_LOGIN_ENDPOINT}}
      if (data?.access_token) localStorage.setItem('demo_token', data.access_token) // {{TOKEN_KEY}}
      if (data?.user) { localStorage.setItem('demo_user', JSON.stringify(data.user)) } // {{USER_CACHE_KEY}}
      nav('/')
    } catch (err) {
      toast.error(err?.response?.data?.detail || 'Credențiale invalide')
    } finally { setLoading(false) }
  }
  return (
    <div className="min-h-screen flex items-center justify-center bg-background p-4">
      <Card className="w-full max-w-sm">
        <CardHeader><CardTitle className="text-center">Conectare {{ORG_NAME}}</CardTitle></CardHeader>
        <CardContent>
          <form className="grid gap-3" onSubmit={onSubmit}>
            <div className="grid gap-1.5"><Label>Email</Label><Input type="email" required value={email} onChange={e=>setEmail(e.target.value)} /></div>
            <div className="grid gap-1.5"><Label>Parolă</Label><Input type="password" required value={password} onChange={e=>setPassword(e.target.value)} /></div>
            <Button type="submit" disabled={loading}>{loading ? 'Se conectează…' : 'Conectare'}</Button>
            <p className="text-xs text-muted-foreground text-center">MSAL/Entra ID: activare prin VITE_AZURE_CLIENT_ID (v. src/lib/msalConfig.js)</p>
          </form>
        </CardContent>
      </Card>
    </div>
  )
}
