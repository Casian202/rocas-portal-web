import { useEffect, useState } from 'react'
import { Settings2, Save } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { rocas } from '@/api/rocas'
import { toast } from 'sonner'
import ModelPicker from './ModelPicker'

/* Meniu Administrare: setări SolidCraft (engine, model implicit, destinații export). */
export default function AdminPanel() {
  const [solidcraft, setSolidcraft] = useState(null)
  const [canSave, setCanSave] = useState(true)
  useEffect(() => {
    rocas.adminGet('solidcraft').then((r) => setSolidcraft(r.value)).catch((e) => {
      if (e.status === 403) { setCanSave(false); toast.error('Doar administratorul portalului poate edita setările') }
      else toast.error(e.message || 'Setări indisponibile')
    })
  }, [])
  const save = async () => {
    await rocas.adminPut('solidcraft', solidcraft)
    toast('Setări SolidCraft salvate')
  }
  if (!solidcraft) return <p className="text-sm text-slate-400">Se încarcă setările…</p>
  return (
    <div className="max-w-2xl space-y-4 rounded-lg border bg-slate-900/80 p-5">
      <div className="flex items-center gap-2 text-sm font-medium"><Settings2 className="h-4 w-4 text-cyan-700" /> Setări SolidCraft</div>
      <div className="space-y-1.5">
        <Label htmlFor="engine">Motor SolidCraft (URL)</Label>
        <Input id="engine" value={solidcraft.engine_url || ''} onChange={(e) => setSolidcraft({ ...solidcraft, engine_url: e.target.value })} />
      </div>
      <div className="space-y-1.5">
        <Label>Model implică SolidCraft (gol = modelul proiectului)</Label>
        <ModelPicker compact value={solidcraft.model_default || ''} onChange={(m) => setSolidcraft({ ...solidcraft, model_default: m })} />
        <p className="text-xs text-slate-400">Copilotul din SolidCraft folosește modelul stabilit per proiect la creare; acest câmp e doar rezervă globală.</p>
      </div>
      <Button onClick={save} disabled={!canSave} className="bg-[#0A1A3C] hover:bg-[#12306B]">
        <Save className="h-4 w-4 mr-1.5" /> Salvează setările SolidCraft
      </Button>
    </div>
  )
}
