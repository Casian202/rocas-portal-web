import { useEffect, useState } from 'react'
import { Ban, CheckCircle2, Loader2 } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Progress } from '@/components/ui/progress'
import { streamJobProgress, rocas } from '@/api/rocas'

const STATUS_LABEL = {
  queued: 'în coadă', running: 'rulează (demo)', succeeded: 'terminat (demo)',
  cancelled: 'anulat', failed: 'eșuat',
}

/* R4/ADR-3: progres live prin SSE fetch + cancel onest. */
export default function JobProgress({ job, onRefresh, compact = false }) {
  const [state, setState] = useState(job)
  const [live, setLive] = useState(false)

  useEffect(() => {
    setState(job)
    if (job.status === 'succeeded' || job.status === 'cancelled' || job.status === 'failed') return
    const ctrl = new AbortController()
    setLive(true)
    streamJobProgress(job.id, (ev) => {
      setState((s) => ({ ...(s || {}), ...ev }))
      if (['succeeded', 'cancelled', 'failed'].includes(ev.status)) {
        setLive(false)
        onRefresh?.()
      }
    }, ctrl.signal)
    return () => ctrl.abort()
  }, [job.id]) // eslint-disable-line react-hooks/exhaustive-deps

  const cancel = async () => {
    const upd = await rocas.cancelJob(state.id)
    setState((s) => ({ ...(s || {}), ...upd, cancel_requested: true }))
    onRefresh?.()
  }

  const st = state?.status || job.status
  const done = ['succeeded', 'cancelled', 'failed'].includes(st)
  return (
    <div className={compact ? '' : 'rounded-lg border bg-slate-900/80 p-4'}>
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <div className="flex items-center gap-2">
            {done ? <CheckCircle2 className="h-4 w-4 text-emerald-600" /> :
              <Loader2 className="h-4 w-4 animate-spin text-cyan-700" />}
            <span className="text-xs font-medium uppercase tracking-wide text-slate-400">
              {STATUS_LABEL[st] || st}
            </span>
            <span className="text-[11px] rounded bg-slate-100 px-1.5 py-0.5 text-slate-400">
              coada {job.queue}
            </span>
          </div>
          <div className="mt-1.5 text-sm text-slate-200 truncate">{state?.stage || job.stage}</div>
        </div>
        {!done && !st?.includes('cancelled') && (
          <Button size="sm" variant="outline" onClick={cancel} disabled={state?.cancel_requested}>
            <Ban className="h-3.5 w-3.5 mr-1" /> Anulează
          </Button>
        )}
      </div>
      <Progress value={state?.progress ?? job.progress} className="h-1.5 mt-3" />
      <div className="mt-1 text-xs text-slate-400">
        {state?.progress ?? job.progress}% {state?.cancel_requested ? '· anulare înregistrată' : ''}
        {live && !done ? ' · actualizare live' : ''}
      </div>
    </div>
  )
}
