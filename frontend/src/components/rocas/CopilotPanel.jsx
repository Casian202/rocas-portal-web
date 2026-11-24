import { useEffect, useState } from 'react'
import { Send, Sparkles, Cpu, Cloud, CircleOff } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { rocas } from '@/api/rocas'
import { toast } from 'sonner'

const MODES = [
  { key: 'off', label: 'oprit', icon: CircleOff },
  { key: 'local', label: 'local', icon: Cpu },
  { key: 'cloud', label: 'cloud', icon: Cloud },
]

/* R7/D5: copilot per proiect — toggle llm_mode + rețete parametrice. */
export default function CopilotPanel({ project, onProjectChange }) {
  const [history, setHistory] = useState([])
  const [prompt, setPrompt] = useState('')
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    let alive = true
    rocas.copilotHistory(project.id).then((rows) => { if (alive) setHistory(rows) }).catch(() => {})
    return () => { alive = false }
  }, [project.id])

  const setMode = async (mode) => {
    const upd = await rocas.patchProject(project.id, { llm_mode: mode })
    onProjectChange?.(upd)
    toast(`Copilot: ${mode}`)
  }

  const send = async (e) => {
    e.preventDefault()
    if (!prompt.trim() || busy) return
    setBusy(true)
    try {
      const ans = await rocas.copilotChat(project.id, { prompt: prompt.trim() })
      setHistory((h) => [...h,
        { id: `u${Date.now()}`, role: 'user', content: ans.llm_mode ? undefined : '' },
      ])
      // reîncercăm istoricul din server ca să evităm duplicări
      const rows = await rocas.copilotHistory(project.id)
      setHistory(rows)
      setPrompt('')
    } catch (err) {
      if (err.status === 403) toast.error('Copilot dezactivat — alege local sau cloud')
      else toast.error(err.message || 'Copilot indisponibil')
    } finally { setBusy(false) }
  }

  const mode = MODES.find((m) => m.key === project.llm_mode) || MODES[0]

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between gap-3 rounded-lg border bg-white p-3">
        <div className="text-sm">
          <div className="font-medium">Copilot LLM pentru „{project.name}”</div>
          <div className="text-xs text-slate-500">
            Mod actual: <span className="font-medium">{mode.label}</span> — decide nivelul permis (D5).
          </div>
        </div>
        <div className="flex gap-1.5">
          {MODES.map((m) => (
            <button key={m.key} onClick={() => setMode(m.key)}
              className={`inline-flex items-center gap-1.5 rounded-md border px-2.5 py-1.5 text-xs transition-colors ${
                project.llm_mode === m.key
                  ? 'border-cyan-700 bg-cyan-50 text-cyan-900'
                  : 'border-slate-200 bg-white text-slate-600 hover:bg-slate-50'}`}>
              <m.icon className="h-3.5 w-3.5" /> {m.label}
            </button>
          ))}
        </div>
      </div>

      <div className="rounded-lg border bg-white">
        <div className="max-h-80 overflow-y-auto p-4 space-y-3">
          {history.length === 0 && (
            <div className="text-sm text-slate-500">
              Nicio conversație. Exemplu: „vreau mesh impermeabil, curat, pentru step-ul de zidire”.
            </div>
          )}
          {history.map((m) => (
            <div key={m.id} className={m.role === 'user' ? 'text-right' : ''}>
              <div className={`inline-block max-w-[85%] rounded-lg px-3 py-2 text-sm ${
                m.role === 'user' ? 'bg-[#0A1A3C] text-white' : 'bg-slate-100 text-slate-800'}`}>
                {m.content}
              </div>
              {m.role === 'assistant' && m.meta?.recipe && (
                <div className="mt-1.5 max-w-[85%] rounded-lg border bg-[#FAFBFE] p-3 text-xs text-slate-600">
                  <div className="flex items-center gap-1.5 font-medium text-slate-800">
                    <Sparkles className="h-3.5 w-3.5 text-cyan-700" /> {m.meta.recipe.name}
                    <span className="rounded bg-slate-200 px-1 text-[10px] uppercase text-slate-600">
                      script solidcraft · sursă: {m.meta.source}
                    </span>
                  </div>
                  <div className="mt-1.5 space-y-1">
                    {m.meta.recipe.steps.map((s, i) => (
                      <div key={i} className="font-mono">
                        {i + 1}. {s.tool} {s.params && Object.keys(s.params).length ? JSON.stringify(s.params) : ''}
                      </div>
                    ))}
                  </div>
                  {m.meta.recipe.notes && <div className="mt-1.5 italic">{m.meta.recipe.notes}</div>}
                </div>
              )}
            </div>
          ))}
        </div>
        <form onSubmit={send} className="flex gap-2 border-t p-3">
          <Input value={prompt} onChange={(e) => setPrompt(e.target.value)}
            placeholder="Ce vrei să construiască copilotul? (script parametric SolidCraft)"
            disabled={project.llm_mode === 'off' || busy} />
          <Button type="submit" disabled={project.llm_mode === 'off' || busy} className="bg-[#0A1A3C] hover:bg-[#12306B]">
            <Send className="h-4 w-4" />
          </Button>
        </form>
      </div>
    </div>
  )
}
