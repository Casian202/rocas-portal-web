import { useEffect, useState } from 'react'
import { Cpu, Cloud } from 'lucide-react'
import { rocas } from '@/api/rocas'

/* Selector model LLM per proiect: Ollama local (:11434 /api/tags, liste incluzând :cloud) + cloud. */
export default function ModelPicker({ value, onChange, compact = false }) {
  const [catalog, setCatalog] = useState({ local: [], cloud: [], source: '' })
  useEffect(() => { rocas.models().then(setCatalog).catch(() => {}) }, [])
  const groups = [
    { key: 'local', label: 'Ollama local', icon: Cpu, items: catalog.local },
    { key: 'cloud', label: 'Cloud', icon: Cloud, items: catalog.cloud },
  ]
  if (compact) return (
    <select value={value || ''} onChange={(e) => onChange?.(e.target.value)}
      className="w-full rounded-md border border-slate-300 bg-white px-2 py-1.5 text-xs">
      <option value="">— model (demo local) —</option>
      {groups.map((g) => g.items.length > 0 && (
        <optgroup key={g.key} label={g.label}>
          {g.items.map((m) => <option key={m.name} value={m.name}>{m.name}{m.kind === 'cloud' ? ' ☁' : ''}</option>)}
        </optgroup>
      ))}
    </select>
  )
  return (
    <div className="space-y-2">
      {groups.map((g) => (
        <div key={g.key}>
          <div className="mb-1 flex items-center gap-1.5 text-[11px] font-medium uppercase tracking-wide text-slate-500">
            <g.icon className="h-3 w-3" /> {g.label} {g.items.length > 0 && <span className="text-slate-400">({g.items.length})</span>}
          </div>
          <div className="flex flex-wrap gap-1.5">
            {g.items.length === 0 && <span className="text-xs text-slate-400">— niciun model —</span>}
            {g.items.map((m) => (
              <button key={m.name} type="button" onClick={() => onChange?.(m.name)}
                className={`rounded-md border px-2.5 py-1.5 text-xs transition-colors ${
                  value === m.name ? 'border-cyan-700 bg-cyan-50 text-cyan-900' : 'border-slate-200 text-slate-600 hover:bg-slate-50'}`}>
                {m.name}{m.kind === 'cloud' ? ' ☁' : ''}
                {m.size_bytes ? ` · ${(m.size_bytes / (1024 * 1024 * 1024)).toFixed(1)} GB` : ''}
              </button>
            ))}
          </div>
        </div>
      ))}
    </div>
  )
}
