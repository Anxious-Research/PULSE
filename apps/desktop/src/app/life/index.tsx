import { useStore } from '@nanostores/react'
import { useMutation, useQuery } from '@tanstack/react-query'
import { Activity, ArrowUpRight, Check, CirclePause, Feather, Play, RefreshCw } from 'lucide-react'
import { type ReactNode, useState } from 'react'
import { useLocation, useNavigate } from 'react-router'

import { $currentModel, $currentProvider } from '@/store/session'
import { pickProjectFolder } from '@/store/projects'
import { ambientOwnerConnectionId, $apiRequestScope } from '@/api/client'
import { CRON_ROUTE, STARMAP_ROUTE, LIFE_ROUTE } from '@/app/routes'
import { MinimizeToTraySetting } from '@/app/settings/minimize-to-tray-setting'
import { Panel } from '@/app/overlays/panel'
import { Button } from '@/components/ui/button'

import { activityLabel, type Focus, type Care, Today, FolderCare } from './continuity'
import { pulseRuntime, type Presence } from './runtime'
import { useLifeArrival } from './alerts'
import { Home, ProjectAccess } from './home'
import { type Objective, Objectives } from './objectives'

type Summary = { failed: number; due: number; pending: number; scheduled: number }
type Draft = {
  kind?: string
  reply?: string
  answered?: boolean
  id: string
  text: string
  status: string
  model: string
  created: number
  output?: string
  method?: string
  reason?: string
  rating?: string
}
export type Life = Presence & {
  notice?: { id: string; text: string; folder?: boolean; result?: string }
  first_visit?: boolean
  home?: { message: string; result?: string; apps?: string[] }
  work: {
    desktop?: {
      app: string
      result?: string
      phase: string
      pending?: { id: string; description: string; expires: number; approved: boolean }
    }
    route?: { provider: string; model: string }
    care?: Care
    focus?: Focus
    alerts?: boolean
    project?: { metadata?: boolean; path: string; checked: number; report: string; ok: boolean }
    objectives?: Objective[]
    csv_frozen?: boolean
    continuous?: boolean
    model: string
    items: Draft[]
    watch: number
    log: { text: string; at: number }[]
    calls: number[]
  }
  encoding: { pending: number; uncertain: number; durable: boolean }
  brain: string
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

function useLife(live = false) {
  const { runtime, local, arrival } = useLifeArrival()
  const query = useQuery({
    enabled: !local || !arrival.isPending,
    queryKey: runtime.detailKey,
    queryFn: () => runtime.snapshot<Life>(),
    staleTime: 15000,
    refetchInterval: live
      ? q =>
          q.state.data?.working ||
          q.state.data?.queued ||
          q.state.data?.work?.desktop ||
          q.state.data?.work?.focus?.reply
            ? 8000
            : 30000
      : false,
    retry: 2
  })
  const change = useMutation({ mutationFn: runtime.command })
  return { query, change }
}

const date = (n: number | null) => (n ? new Date(n * 1000).toLocaleString() : '—')
function headline(s: Summary) {
  return s.failed || s.due
    ? [s.failed && s.failed + ' failed jobs', s.due && s.due + ' due reminders'].filter(Boolean).join(' · ')
    : s.pending + ' open commitments · ' + s.scheduled + ' scheduled jobs'
}

export function LifeIntro({ children }: { children: ReactNode }) {
  const scope = useStore($apiRequestScope)
  if (ambientOwnerConnectionId() !== 'local') return <GatewayIntro key={JSON.stringify(scope)} fallback={children} />
  return <LocalIntro key={JSON.stringify(scope)} fallback={children} />
}

function GatewayIntro({ fallback }: { fallback: ReactNode }) {
  const { query, change } = useLife()
  return (
    <>
      {query.data?.work && <GatewayAccess data={query.data} change={change} />}
      {fallback}
    </>
  )
}

function GatewayAccess({ data, change }: { data: Life; change: ReturnType<typeof useLife>['change'] }) {
  const provider = useStore($currentProvider)
  const model = useStore($currentModel)
  const route = data.work.route
  const providerName = (value: string) => value.replace(/^custom:/, '')
  const same =
    route && (!model || model === route.model) && (!provider || providerName(provider) === providerName(route.provider))
  return (
    <div className="mx-auto flex max-w-xl flex-wrap items-center justify-center gap-2 px-4 py-2 text-xs text-muted-foreground">
      {route && (
        <span className="min-w-0 break-all">
          {providerName(route.provider)} / {route.model}
        </span>
      )}
      {route && (
        <Button
          variant="ghost"
          size="sm"
          onClick={() => change.mutate({ action: 'life_route', value: '__disconnect__' })}
        >
          Disconnect
        </Button>
      )}
      {!same && (
        <>
          <span>
            Background work can send project context and approved app text to this model. Usage fees may apply.
          </span>
          <Button
            size="sm"
            disabled={change.isPending}
            onClick={() => change.mutate({ action: 'life_route', id: provider || '', value: model || '' })}
          >
            Use {provider ? providerName(provider) + ' / ' : ''}
            {model || 'gateway default'}
          </Button>
        </>
      )}
      {change.isError && <span role="alert">Check your gateway connection and model selection.</span>}
    </div>
  )
}

function LocalIntro({ fallback }: { fallback: ReactNode }) {
  const { query, change } = useLife(true)
  if (!query.data || query.isError) return <>{fallback}</>
  return (
    <div className="w-full">
      <Home
        gateway={<GatewayAccess data={query.data} change={change} />}
        data={query.data}
        act={change.mutateAsync}
        busy={change.isPending}
      />
      {query.data.work.desktop?.pending && <LocalNotice approvalOnly />}
    </div>
  )
}

export function ReturnNotice() {
  const scope = useStore($apiRequestScope)
  if (ambientOwnerConnectionId() !== 'local') return null
  return <LocalNotice key={JSON.stringify(scope)} />
}

function LocalNotice({ approvalOnly = false }: { approvalOnly?: boolean }) {
  const navigate = useNavigate()
  const [dismissed, setDismissed] = useState('')
  const { query, change } = useLife(true)
  const data = query.data
  const update = data?.notice
  const desktop = data?.work?.desktop
  const pending = desktop?.pending
  if (
    data?.enabled &&
    data.heartbeat?.status !== 'Stopped' &&
    pending &&
    !pending.approved &&
    pending.expires > Date.now() / 1000
  ) {
    const review = (value: string) => change.mutate({ action: 'desktop_review', id: pending.id, value })
    return (
      <div className="mx-auto flex max-w-3xl items-center gap-3 px-4 py-2 text-sm">
        <div className="min-w-0 flex-1 break-words">
          <strong>{desktop?.app}</strong>
          <div dir="auto" className="max-h-32 overflow-auto whitespace-pre-wrap">
            {pending.description}
          </div>
          {change.isError && <span>Request expired or unavailable. Refresh to check.</span>}
        </div>
        <Button size="sm" variant="outline" disabled={change.isPending} onClick={() => review('skip')}>
          Skip
        </Button>
        <Button size="sm" disabled={change.isPending} onClick={() => review('allow')}>
          Allow once
        </Button>
      </div>
    )
  }
  if (approvalOnly || !data?.enabled || data.heartbeat?.status === 'Stopped' || !update || update.id === dismissed)
    return null
  if (update.result) return <ChatResult id={update.result} dismiss={() => setDismissed(update.id)} />
  if (update.folder) return <ChatAccess dismiss={() => setDismissed(update.id)} />
  return (
    <div className="flex items-center justify-center gap-2 px-4 py-1 text-xs text-muted-foreground">
      <button className="flex min-w-0 items-center gap-2 hover:text-foreground" onClick={() => navigate(LIFE_ROUTE)}>
        <Activity size={14} />
        <span className="truncate">{update.text}</span>
        <ArrowUpRight size={13} />
      </button>
      <button aria-label="Dismiss activity" onClick={() => setDismissed(update.id)}>
        ×
      </button>
    </div>
  )
}

function ChatResult({ id, dismiss }: { id: string; dismiss: () => void }) {
  const { query } = useLife(true)
  const item = query.data?.work.objectives?.find(i => i.id === id)
  const path = query.data?.work.project?.path
  const navigate = useNavigate()
  if (!item?.verified || !item.output || !path || !/^PULSE-[a-f0-9]+-[a-f0-9]+\.(txt|json|csv|py)$/.test(item.output))
    return null
  return (
    <div className="flex min-w-0 items-center justify-center gap-2 px-3 py-1 text-xs">
      <Check size={14} />
      <span className="truncate">
        {item.source} · {item.evidence}
      </span>
      <Button
        size="sm"
        variant="ghost"
        onClick={async () => {
          if (!(await pulseRuntime().reveal(item.id))) navigate(LIFE_ROUTE)
        }}
      >
        Show verified result
      </Button>
      <button aria-label="Dismiss result" onClick={dismiss}>
        ×
      </button>
    </div>
  )
}

function ChatAccess({ dismiss }: { dismiss: () => void }) {
  const { query, change } = useLife()
  if (!query.data?.enabled || query.data.work.care) return null
  return (
    <div className="flex items-center justify-center gap-2 px-4 py-2 text-xs">
      <div>
        <p className="mb-1 text-center text-muted-foreground">Which project should I work on?</p>
        <ProjectAccess act={change.mutateAsync} busy={change.isPending} path={query.data.work.project?.path} />
      </div>
      <button aria-label="Dismiss project request" onClick={dismiss}>
        ×
      </button>
    </div>
  )
}

export function LifePanel({ onClose }: { onClose: () => void }) {
  const scope = useStore($apiRequestScope)
  return (
    <Panel closeLabel="Close activity" onClose={onClose}>
      <LifeView key={JSON.stringify(scope)} />
    </Panel>
  )
}

function LifeView() {
  const { query, change } = useLife(true)
  const navigate = useNavigate()
  const [editing, setEditing] = useState('')
  const [value, setValue] = useState('')
  const [confirm, setConfirm] = useState('')
  const location = useLocation()
  const [tab, setTab] = useState(() => (location.state?.section === 'Projects' ? 'Projects' : 'Today'))
  const [brief, setBrief] = useState('')
  const [folder, setFolder] = useState('')
  const [pickerError, setPickerError] = useState(false)
  const [compose, setCompose] = useState(false)
  const model = query.data?.work?.route?.model || 'Gateway'
  const data = query.data
  if (query.isError || (data && !data.work))
    return (
      <div className="p-6">
        Your PULSE app and gateway need matching versions. Check the connection and update both parts.{' '}
        <Button onClick={() => void query.refetch()}>Retry</Button>
      </div>
    )
  if (!data) return <p className="p-6">Reading your local activity…</p>
  const { work, enabled, encoding } = data
  const box = 'py-4 space-y-3 min-w-0 break-words [&>h2]:font-semibold [&>h2]:text-base'
  const row = 'border-t border-current/10 py-3 text-sm whitespace-pre-wrap'
  const hint = 'text-xs leading-5 text-muted-foreground'
  const busy = change.isPending
  const watch = work.continuous || work.watch > Date.now() / 1000
  const drafts = work.items.filter(i => i.kind !== 'focus')
  const local = ambientOwnerConnectionId() === 'local'
  const submit = (action: string, id = '', value = '') => change.mutateAsync({ action, id, value })
  const state = enabled ? activityLabel(data.heartbeat?.status) : 'Paused'
  const send = (action: string, id = '', value = '') => change.mutate({ action, id, value })
  const tabs = ['Today', 'Projects', 'Brain', 'Timeline', 'Controls']
  return (
    <div className="mx-auto flex min-h-0 w-full max-w-3xl flex-1 flex-col text-foreground">
      <header className="flex items-center gap-3 pb-4">
        <Activity size={18} />
        <span className="text-lg font-semibold tracking-tight">PULSE activity</span>
        {tab !== 'Today' && <span className={hint}>{state}</span>}
        <div className="flex-1" />
        <Button size="sm" variant="ghost" aria-label="Refresh" onClick={() => void query.refetch()}>
          <RefreshCw size={14} />
        </Button>
        <Button size="sm" variant="outline" disabled={busy} onClick={() => send(enabled ? 'pause' : 'enable')}>
          {enabled ? <CirclePause size={14} /> : <Play size={14} />}
          {enabled ? 'Pause work' : 'Resume work'}
        </Button>
      </header>

      {work.desktop?.pending && local && <LocalNotice approvalOnly />}
      <nav aria-label="Activity sections" className="flex gap-1 overflow-x-auto rounded-xl bg-foreground/5 p-1">
        {tabs.map(t => (
          <button
            key={t}
            className={
              'flex-1 shrink-0 rounded-lg px-3 py-1.5 text-sm ' +
              (tab === t ? 'bg-background font-medium shadow-sm' : 'text-muted-foreground hover:text-foreground')
            }
            aria-pressed={tab === t}
            onClick={() => {
              setTab(t)
              setConfirm('')
            }}
          >
            {t}
          </button>
        ))}
      </nav>
      {change.isError && (
        <p role="alert" className="py-3 text-sm">
          Could not confirm that change. Refresh and check your permissions or Brain settings.
        </p>
      )}
      <div className="min-h-0 flex-1 overflow-y-auto pb-4 pr-2" key={tab}>
        {tab === 'Today' && (
          <>
            <Today
              focus={work.focus}
              heartbeat={data.heartbeat}
              enabled={enabled}
              send={submit}
              busy={busy}
              messages={work.items.filter(i => i.kind === 'focus')}
              items={work.objectives || []}
              open={setTab}
              folder={work.project?.path}
              care={work.care}
              model={model}
              alerts={work.alerts}
              local={local}
            />
            <details open={drafts.length > 0 || compose || undefined} className="border-t border-foreground/10 pt-3">
              <summary className="cursor-pointer text-sm font-medium">
                Drafts{drafts.length > 0 ? ' · ' + drafts.length : ''}
              </summary>
              <div className="mb-3 flex items-center justify-between border-(--ui-stroke-tertiary) pt-4">
                <span className={hint}>Prepare text for review.</span>
                <Button size="sm" variant="ghost" disabled={!enabled} onClick={() => setCompose(!compose)}>
                  {compose ? 'Close editor' : 'New brief'}
                </Button>
              </div>
              {compose && (
                <>
                  <div className="rounded-xl border border-current/15 bg-current/[.025] p-4">
                    <label htmlFor="brief" className="flex items-center gap-2 text-sm font-medium">
                      <Feather size={15} />
                      Leave a brief
                    </label>
                    <textarea
                      className="mt-3 w-full resize-none bg-transparent text-sm leading-6 outline-none"
                      id="brief"
                      rows={3}
                      maxLength={1600}
                      placeholder="Draft a launch plan for my Mac app. Include offline use and recovery…"
                      value={brief}
                      onChange={e => setBrief(e.target.value)}
                    />
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className={hint}>{model}</span>
                      <Button
                        size="sm"
                        disabled={busy || !brief.trim()}
                        onClick={() => {
                          if (!enabled) {
                            send('enable')
                            return
                          }
                          change.mutate(
                            { action: 'assign', id: model, value: brief },
                            {
                              onSuccess: () => {
                                setBrief('')
                                setCompose(false)
                              }
                            }
                          )
                        }}
                      >
                        {enabled ? 'Queue draft' : 'Resume work first'}
                      </Button>
                    </div>
                  </div>
                  <p className={'mt-2 ' + hint}>
                    Selected gateway · Drafts only. No file edits or messages.{' '}
                    {data.gateway ? 'Gateway scheduler detected.' : 'Keep PULSE open. No background gateway confirmed.'}
                  </p>
                </>
              )}
              {drafts.map(i => (
                <article key={i.id} className={'mt-4 space-y-3 ' + row}>
                  <p className={hint}>
                    {date(i.created)} · {i.model} · {i.rating || i.status}
                  </p>
                  <h3 className="break-words font-medium">{i.text}</h3>
                  {i.output && (
                    <div className="space-y-3 rounded-xl border border-current/10 p-4">
                      <p className={hint}>Local draft · Not independently verified</p>
                      <div className="select-text break-words leading-6">
                        {i.output.replace(/\*\*([^*]+)\*\*/g, '$1')}
                      </div>
                      <p className={hint}>Your rating helps select the approach for future drafts.</p>
                    </div>
                  )}
                  {i.reason && <p className={hint}>{i.reason}</p>}
                  <div className="flex flex-wrap gap-2">
                    {i.status === 'review' && (
                      <>
                        <Button size="sm" variant="outline" disabled={busy} onClick={() => send('useful', i.id)}>
                          <Check size={13} />
                          Useful
                        </Button>
                        <Button size="sm" variant="outline" disabled={busy} onClick={() => send('missed', i.id)}>
                          Needs work
                        </Button>
                      </>
                    )}
                    {i.status === 'blocked' && (
                      <Button size="sm" disabled={busy} onClick={() => send('retry', i.id)}>
                        Retry
                      </Button>
                    )}
                    <Button
                      variant="ghost"
                      size="sm"
                      disabled={busy}
                      onClick={() => {
                        if (confirm === i.id) send('cancel_work', i.id)
                        else setConfirm(i.id)
                      }}
                    >
                      {confirm === i.id ? 'Confirm removal' : 'Remove'}
                    </Button>
                  </div>
                </article>
              ))}
            </details>
          </>
        )}
        {tab === 'Projects' && (
          <>
            <section className={box}>
              <h2>Project folder</h2>
              {work.project ? (
                <>
                  <p className="text-sm">{work.project.path}</p>
                  {enabled && local && work.care?.issue && work.care.id && (
                    <>
                      <p className={hint}>{work.care.issue}</p>
                      <ProjectAccess key={work.care.id} replacing={work.care.id} busy={busy} act={change.mutateAsync} />
                    </>
                  )}
                  <p className="text-sm">{work.project.report}</p>
                  {work.project.metadata !== false && (
                    <p className={hint}>
                      Last checked {date(work.project.checked)} ·{' '}
                      {enabled ? 'Checks every five minutes while active' : 'Paused'}
                    </p>
                  )}
                  <Button
                    size="sm"
                    variant="outline"
                    disabled={busy}
                    onClick={() => {
                      if (confirm === 'forget-folder') {
                        send('forget_project')
                        setConfirm('')
                      } else setConfirm('forget-folder')
                    }}
                  >
                    {confirm === 'forget-folder' ? 'Confirm removal' : 'Stop all and forget folder'}
                  </Button>
                </>
              ) : (
                <>
                  <p className={hint}>
                    Select a local folder. Choose individual files or enable ongoing work for selected file types.
                    Optional checks inspect README.md and TESTPLAN.md metadata every five minutes.
                  </p>
                  {ambientOwnerConnectionId() === 'local' ? (
                    <>
                      {folder && <p className="text-sm">{folder}</p>}
                      {pickerError && <p role="alert">Could not open the folder picker.</p>}
                      <div className="flex gap-2">
                        <Button
                          size="sm"
                          variant="outline"
                          disabled={busy || !enabled}
                          onClick={async () => {
                            setPickerError(false)
                            try {
                              const picked = await pickProjectFolder()
                              if (picked) setFolder(picked)
                            } catch {
                              setPickerError(true)
                            }
                          }}
                        >
                          Choose folder
                        </Button>
                        {folder && (
                          <Button
                            size="sm"
                            disabled={busy || !enabled}
                            onClick={() =>
                              change.mutate(
                                { action: 'select_project', value: folder },
                                { onSuccess: () => setFolder('') }
                              )
                            }
                          >
                            Use folder
                          </Button>
                        )}
                        {folder && (
                          <Button
                            variant="outline"
                            size="sm"
                            disabled={busy || !enabled}
                            onClick={() =>
                              change.mutate({ action: 'monitor', value: folder }, { onSuccess: () => setFolder('') })
                            }
                          >
                            Use with checks
                          </Button>
                        )}
                      </div>
                    </>
                  ) : (
                    <p className={hint}>Switch to your local connection to choose a folder.</p>
                  )}
                </>
              )}
            </section>
            <section className={box}>
              {local && work.project && (
                <FolderCare
                  key={work.project.path}
                  care={work.care}
                  folder={work.project.path}
                  enabled={enabled}
                  busy={busy}
                  send={submit}
                />
              )}
              {work.project && ambientOwnerConnectionId() === 'local' && (
                <Objectives
                  key={work.project.path}
                  path={work.project.path}
                  items={work.objectives ?? []}
                  enabled={enabled}
                  busy={busy}
                  frozen={!!work.csv_frozen}
                  submit={body => change.mutateAsync(body)}
                />
              )}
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
              <Button variant="outline" size="sm" onClick={() => navigate(CRON_ROUTE)}>
                Manage scheduled work <ArrowUpRight size={13} />
              </Button>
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
          </>
        )}
        {tab === 'Brain' && (
          <>
            <section className={box}>
              <Button variant="outline" size="sm" onClick={() => navigate(STARMAP_ROUTE)}>
                Open memory graph <ArrowUpRight size={13} />
              </Button>
            </section>
            <section className={box}>
              <h2>What I’ve learned about you</h2>
              {!data.facts.length && <p className={hint}>No active user facts returned.</p>}
              {data.facts.map(f => (
                <div className={row} key={f.id}>
                  <span>{f.content}</span>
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
          </>
        )}
        {tab === 'Timeline' && (
          <section className={box}>
            <h2>Recent activity</h2>
            {!work.log.length && !data.history.length && (
              <p className={hint}>Activity will appear here after your first review.</p>
            )}
            {[...work.log, ...data.history.map(h => ({ at: h.at, text: headline(h.summary) }))]
              .sort((a, b) => b.at - a.at)
              .map((e, i) => (
                <div className={'flex flex-wrap gap-4 ' + row} key={i}>
                  <time className={hint}>{date(e.at)}</time>
                  {e.text}
                </div>
              ))}
          </section>
        )}
        {tab === 'Controls' && (
          <section className={box}>
            <h2>Background model</h2>
            <GatewayAccess data={data} change={change} />
            <h2>Background work</h2>
            <MinimizeToTraySetting compact />
            <p className={hint}>
              {data.gateway ? 'Gateway scheduler detected' : 'Background gateway unconfirmed'} · Last review{' '}
              {date(data.checked)}. Reviews run every 15 minutes while the scheduler is active. Pausing background work
              leaves unrelated scheduled jobs running.
            </p>
            <h3 className="text-sm font-medium">Watch for blockers</h3>
            <p className={hint}>
              Check for changed due reminders and failed jobs. Send only those reminder texts and job names to{' '}
              {watch ? work.model : model} to draft next steps. Provider usage fees may apply.{' '}
              {work.continuous ? 'Active until stopped.' : watch ? 'Active until ' + date(work.watch) : ''}
            </p>
            <Button
              size="sm"
              disabled={busy || (!enabled && !watch)}
              variant="outline"
              onClick={() => send(watch ? 'unwatch' : 'watch', model)}
            >
              {watch ? 'Stop watching' : 'Watch for 24 hours'}
            </Button>
            {!watch && (
              <Button
                className="ml-2"
                size="sm"
                variant="outline"
                disabled={busy || !enabled}
                onClick={() => send('watch_continuous', model)}
              >
                Watch until stopped
              </Button>
            )}
            <details className="space-y-3 border-t border-foreground/10 pt-3">
              <summary className="cursor-pointer text-sm font-medium">Recovery and local data</summary>
              <h3 className="text-sm font-medium">Memory recovery · {data.brain}</h3>
              <p className={hint}>
                Save unfinished turns locally as plain text. The scheduler removes receipts older than 24 hours on its
                next pass. Unstarted writes can resume after restart. Interrupted writes require review. Pending{' '}
                {encoding.pending} · Active or uncertain {encoding.uncertain}
              </p>
              <Button
                size="sm"
                disabled={busy}
                variant="outline"
                onClick={() => send(encoding.durable ? 'volatile' : 'durable')}
              >
                {encoding.durable ? 'Disable recovery' : 'Enable recovery'}
              </Button>
              <h3 className="text-sm font-medium">Local data</h3>
              <p className={hint}>
                Clear drafts, focus, check-ins and activity history. Stop background app and calendar access. Project
                permissions remain active. Ratings in Brain, review counts and your other scheduled jobs are preserved.
              </p>
              <Button
                size="sm"
                variant="outline"
                disabled={busy}
                onClick={() => {
                  if (confirm === 'clear') send('clear')
                  setConfirm(confirm === 'clear' ? '' : 'clear')
                }}
              >
                {confirm === 'clear' ? 'Confirm clear' : 'Clear drafts and events'}
              </Button>
            </details>
          </section>
        )}
      </div>
    </div>
  )
}
