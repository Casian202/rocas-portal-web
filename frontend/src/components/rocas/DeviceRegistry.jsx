import { useEffect, useState } from 'react'
import { Monitor, Smartphone, Tablet, HeartPulse, Trash2 } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { rocas } from '@/api/rocas'
import { toast } from 'sonner'

const ICONS = { desktop: Monitor, ios: Smartphone, android: Tablet }

/* R8/ADR-3: registry dispozitive cu heartbeat (lease demo 2h). */
export default function DeviceRegistry() {
  const [devices, setDevices] = useState([])
  const [name, setName] = useState('')

  const load = () => rocas.devices().then(setDevices).catch((e) => toast.error(e.message))
  useEffect(() => { load() }, [])

  const create = async (e) => {
    e.preventDefault()
    if (!name.trim()) return
    await rocas.createDevice({ name: name.trim(), platform: 'desktop' })
    setName('')
    load()
  }

  return (
    <div className="space-y-4">
      <form onSubmit={create} className="flex gap-2">
        <Input value={name} onChange={(e) => setName(e.target.value)}
          placeholder="Nume dispozitiv (ex. Laptop studio)" />
        <Button type="submit" variant="outline">Înregistrează</Button>
      </form>
      <div className="space-y-2">
        {devices.length === 0 && (
          <div className="text-sm text-slate-400">Niciun dispozitiv înregistrat.</div>
        )}
        {devices.map((d) => {
          const Icon = ICONS[d.platform] || Monitor
          return (
            <div key={d.id} className="flex items-center justify-between gap-3 rounded-lg border bg-slate-900/80 p-3">
              <div className="flex items-center gap-3 min-w-0">
                <Icon className="h-4 w-4 text-slate-400 shrink-0" />
                <div className="min-w-0">
                  <div className="text-sm font-medium truncate">{d.name}</div>
                  <div className="text-xs text-slate-400">{d.platform === 'desktop' ? 'desktop · RoCasScan Desktop' : d.platform}
                    {d.last_seen ? ` · ${new Date(d.last_seen).toLocaleString('ro-RO')}` : ''}
                  </div>
                </div>
              </div>
              <div className="flex items-center gap-2">
                <span className={`text-xs px-2 py-0.5 rounded-full ${
                  d.status === 'online' ? 'bg-emerald-50 text-emerald-700' : 'bg-slate-100 text-slate-400'}`}>
                  {d.status}
                </span>
                <Button size="icon" variant="ghost" title="Heartbeat"
                  onClick={async () => { await rocas.heartbeat(d.id); load() }}>
                  <HeartPulse className="h-4 w-4" />
                </Button>
                <Button size="icon" variant="ghost" title="Șterge"
                  onClick={async () => { await rocas.deleteDevice(d.id); load() }}>
                  <Trash2 className="h-4 w-4" />
                </Button>
              </div>
            </div>
          )
        })}
      </div>
    </div>
  )
}
