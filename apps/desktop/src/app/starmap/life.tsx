import { useStore } from '@nanostores/react'
import { useMutation, useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { useNavigate } from 'react-router'

import { $apiRequestScope, capabilityScoped, pulseApi } from '@/api/client'
import { CRON_ROUTE, STARMAP_ROUTE } from '@/app/routes'
import { Button } from '@/components/ui/button'

type Summary = { failed: number; due: number; pending: number; scheduled: number }
type Life = {
  brain: string
  enabled: boolean
  gateway: boolean
  checked: number | null
  history: { at: number; summary: Summary }[]
  summary: Summary
  jobs: { name: string; status: string; enabled: boolean; last: string | null; next: string | null }[]
  intentions: { id: string; text: string; state: string; due: number | null }[]
  facts: { id: string; content: string; scope: string; source: string; kind: string; confidence: number }[]
  projects: string[]
  procedures: { goal: string; successes: number; failures: number; status: string }[]
}

function useLife() {
  const scope = useStore($apiRequestScope)
  const request = {
    ...capabilityScoped(scope),
    path: '/api/brain/life?profile=' + encodeURIComponent(scope.profile || 'default')
  }
  const query = useQuery({
    queryKey: ['pulse-life', scope.connectionId, scope.profile],
    queryFn: () => pulseApi<Life>(request),
    staleTime: 30000,
    retry: false
  })
  const change = useMutation({
    mutationFn: (body: Record<string, string>) => pulseApi({ ...request, method: 'POST', body }),
    onSuccess: () => query.refetch()
  })
  return { query, change }
}

const date = (n: number | null) => (n ? new Date(n * 1000).toLocaleString() : '—')
function headline(s: Summary) {
  return s.failed || s.due
    ? [s.failed && s.failed + ' failed jobs', s.due && s.due + ' due reminders'].filter(Boolean).join(' · ')
    : s.pending + ' open commitments · ' + s.scheduled + ' scheduled jobs'
}

export function LifeIntro() {
  const { query } = useLife()
  const navigate = useNavigate()
  if (!query.data || query.isError) return null
  return (
    <div className="flex shrink-0 justify-center py-1">
      <Button size="sm" variant="ghost" onClick={() => navigate(STARMAP_ROUTE)}>
        ◉ PULSE Life · {headline(query.data.summary)} →
      </Button>
    </div>
  )
}

export function LifeView() {
  const { query, change } = useLife()
  const navigate = useNavigate()
  const [editing, setEditing] = useState('')
  const [value, setValue] = useState('')
  const [confirm, setConfirm] = useState('')
  const data = query.data
  if (query.isError)
    return (
      <div className="p-6">
        Life could not reach this profile. Check the backend version and connection.{' '}
        <Button onClick={() => void query.refetch()}>Retry</Button>
      </div>
    )
  if (!data) return <p className="p-6">Reading this profile’s Brain and scheduled work…</p>
  const { summary } = data
  const box = 'rounded-2xl border border-current/10 p-4 space-y-3 min-w-0 break-words'
  const row = 'border-t border-current/10 pt-3 text-sm whitespace-pre-wrap'
  const hint = 'text-xs opacity-70'
  const busy = change.isPending
  return (
    <div className="min-h-0 flex-1 overflow-y-auto pb-8">
      <div className="mx-auto max-w-3xl space-y-4 px-1">
        <section className="space-y-3 rounded-3xl bg-emerald-500/10 p-6">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span className="text-xs font-medium tracking-widest">PULSE · {data.brain.toUpperCase()} BRAIN</span>
            <Button size="sm" variant="ghost" onClick={() => void query.refetch()}>
              Refresh
            </Button>
          </div>
          <h1 className="text-2xl font-semibold">{headline(summary)}</h1>
          <p className="text-sm">
            {data.gateway
              ? 'Gateway scheduler detected'
              : 'Background gateway unconfirmed. Checks may stop when you quit.'}
          </p>
          <p className={hint}>
            Local review every 15 minutes while the scheduler runs. No new model calls. Pausing reviews leaves existing
            jobs unchanged.
          </p>
          <div className="flex flex-wrap gap-2">
            <Button
              disabled={busy}
              size="sm"
              onClick={() => change.mutate({ action: data.enabled ? 'pause' : 'enable' })}
            >
              {data.enabled ? 'Pause reviews' : 'Enable local reviews'}
            </Button>
            <Button size="sm" variant="outline" onClick={() => navigate(CRON_ROUTE)}>
              Manage scheduled work
            </Button>
          </div>
          <p className={hint}>Last automatic check · {date(data.checked)}</p>
        </section>
        {change.isError && <p role="alert">Change could not be confirmed. Refresh before retrying.</p>}
        <section className={box}>
          <h2>Commitments</h2>
          {!data.intentions.length && (
            <p className={hint}>No open commitments returned. Ask PULSE for a reminder in chat.</p>
          )}
          {data.intentions.map(i => (
            <div key={i.id} className={row}>
              {i.text}
              <p className={hint}>
                {i.state} · {date(i.due)}
              </p>
              {confirm === i.id ? (
                <div>
                  Remove the pending reminder and mark this done?{' '}
                  <Button disabled={busy} size="sm" onClick={() => change.mutate({ action: 'complete', id: i.id })}>
                    Confirm
                  </Button>{' '}
                  <Button size="sm" variant="ghost" onClick={() => setConfirm('')}>
                    Back
                  </Button>
                </div>
              ) : (
                <Button size="sm" variant="outline" onClick={() => setConfirm(i.id)}>
                  Mark done
                </Button>
              )}
            </div>
          ))}
        </section>
        <section className={box}>
          <h2>Projects & scheduled work</h2>
          {data.projects.map((p, i) => (
            <span className="mr-2 inline-block rounded-lg bg-emerald-500/10 px-2 py-1 text-sm" key={i}>
              {p}
            </span>
          ))}
          {!data.jobs.length && <p className={hint}>No jobs in this profile.</p>}
          {data.jobs.map((j, i) => (
            <div className={row} key={i}>
              {j.name} · {j.status}
              {!j.enabled && ' · inactive'}
              <p className={hint}>
                Last {j.last || '—'} · Next {j.next || '—'}
              </p>
            </div>
          ))}
        </section>
        <section className={box}>
          <h2>What I’ve learned about you</h2>
          {!data.facts.length && <p className={hint}>No active user facts returned.</p>}
          {data.facts.map(f => (
            <div className={row} key={f.id}>
              {f.content}
              <p className={hint}>
                {f.kind} · {f.scope || 'Global'} · {f.source} · {Math.round(f.confidence * 100)}% confidence
              </p>
              {editing === f.id ? (
                <div className="space-y-2">
                  <textarea
                    aria-label="Correct memory"
                    className="w-full rounded-lg border bg-transparent p-2"
                    maxLength={1000}
                    value={value}
                    onChange={e => setValue(e.target.value)}
                  />
                  <Button
                    size="sm"
                    disabled={busy || !value.trim()}
                    onClick={() =>
                      change.mutate({ action: 'correct', id: f.id, value }, { onSuccess: () => setEditing('') })
                    }
                  >
                    Save correction
                  </Button>{' '}
                  <Button size="sm" variant="ghost" onClick={() => setEditing('')}>
                    Cancel
                  </Button>
                </div>
              ) : (
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={() => {
                    setEditing(f.id)
                    setValue(f.content)
                  }}
                >
                  Correct
                </Button>
              )}
            </div>
          ))}
        </section>
        <section className={box}>
          <h2>Experience</h2>
          {!data.procedures.length && <p className={hint}>No procedure outcomes yet.</p>}
          {data.procedures.map((p, i) => (
            <div className={row} key={i}>
              {p.goal}
              <p className={hint}>
                {p.status} · {p.successes} successes · {p.failures} failures
              </p>
            </div>
          ))}
        </section>
        <section className={box}>
          <h2>Life timeline</h2>
          <p className={hint}>Changes in workload counts from automatic reviews.</p>
          {data.history.map(h => (
            <div className={row} key={h.at}>
              {date(h.at)} · {headline(h.summary)}
            </div>
          ))}
        </section>
      </div>
    </div>
  )
}
