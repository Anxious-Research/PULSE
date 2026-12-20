import { useStore } from '@nanostores/react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import {
  Activity,
  AlertTriangle,
  ArrowLeft,
  ArrowUpRight,
  Check,
  CirclePause,
  Feather,
  FileText,
  Play,
  RefreshCw,
  ShieldAlert
} from 'lucide-react'
import { type ReactNode, useState } from 'react'
import { useNavigate, useSearchParams } from 'react-router'

import { $currentModel, $currentProvider } from '@/store/session'
import { pickProjectFolder } from '@/store/projects'
import { ambientOwnerConnectionId, $apiRequestScope, capabilityScoped, pulseApi } from '@/api/client'
import { CRON_ROUTE, STARMAP_ROUTE, LIFE_ROUTE } from '@/app/routes'
import { MinimizeToTraySetting } from '@/app/settings/minimize-to-tray-setting'
import { Panel } from '@/app/overlays/panel'
import { Button } from '@/components/ui/button'
import { useI18n } from '@/i18n'

import { type Heartbeat, type Focus, type Care, Today, FolderCare } from './continuity'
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
export type Life = {
  notice?: { id: string; text: string; folder?: boolean; result?: string }
  first_visit?: boolean
  estop?: boolean
  home?: { message: string; result?: string; apps?: string[] }
  heartbeat?: Heartbeat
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

function useLife(live = false) {
  const scope = useStore($apiRequestScope)
  const request = {
    ...capabilityScoped(scope),
    path: '/api/brain/life?profile=' + encodeURIComponent(scope.profile || 'default')
  }
  const query = useQuery({
    queryKey: ['pulse-life', scope.connectionId, scope.profile],
    queryFn: async () => {
      const result = await pulseApi<Life>(request)
      if (result.first_visit && !result.enabled && ambientOwnerConnectionId() === 'local') {
        await pulseApi({ ...request, method: 'POST', body: { action: 'arrive' } })
        return pulseApi<Life>(request)
      }
      return result
    },
    staleTime: 15000,
    refetchInterval: live
      ? q =>
          q.state.data?.work?.items.some(i => ['working', 'queued'].includes(i.status)) ||
          q.state.data?.work?.desktop ||
          q.state.data?.work?.focus?.reply
            ? 8000
            : 30000
      : false,
    retry: 2
  })
  const cache = useQueryClient()
  const change = useMutation({
    mutationFn: (body: Record<string, string>) =>
      pulseApi<{ token?: string; criteria?: string }>({ ...request, method: 'POST', body }),
    onSuccess: async () => {
      await Promise.all([
        query.refetch(),
        cache.invalidateQueries({ queryKey: ['life-presence', scope.connectionId, scope.profile] })
      ])
    }
  })
  return { query, change }
}

const date = (n: number | null) => (n ? new Date(n * 1000).toLocaleString() : '—')
function headline(s: Summary, t: ReturnType<typeof useI18n>['t']) {
  return s.failed || s.due
    ? t.life.historyFailedDue(s.failed, s.due)
    : t.life.historyOpenScheduled(s.pending, s.scheduled)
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
  const { t } = useI18n()
  const provider = useStore($currentProvider)
  const model = useStore($currentModel)
  const route = data.work.route
  const same = route && (!model || model === route.model) && (!provider || provider === route.provider)
  return (
    <div className="mx-auto flex max-w-xl flex-wrap items-center justify-center gap-2 px-4 py-2 text-xs text-muted-foreground">
      {route && <span>{t.life.routeLabel(`${route.provider} / ${route.model}`)}</span>}
      {route && (
        <Button
          variant="ghost"
          size="sm"
          onClick={() => change.mutate({ action: 'life_route', value: '__disconnect__' })}
        >
          {t.life.disconnect}
        </Button>
      )}
      {!same && (
        <>
          <span>{t.life.gatewayConsent}</span>
          <Button
            size="sm"
            disabled={change.isPending}
            onClick={() => change.mutate({ action: 'life_route', id: provider || '', value: model || '' })}
          >
            {t.life.useModel(provider || '', model || '')}
          </Button>
        </>
      )}
      {change.isError && <span role="alert">{t.life.gatewayError}</span>}
    </div>
  )
}

function LocalIntro({ fallback }: { fallback: ReactNode }) {
  const { query, change } = useLife(true)
  if (!query.data || query.isError) return <>{fallback}</>
  return (
    <div className="w-full">
      <GatewayAccess data={query.data} change={change} />
      <Home data={query.data} act={change.mutateAsync} busy={change.isPending} />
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
  const { t } = useI18n()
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
          {change.isError && <span>{t.life.approvalUnavailable}</span>}
        </div>
        <Button size="sm" variant="outline" disabled={change.isPending} onClick={() => review('skip')}>
          {t.life.skip}
        </Button>
        <Button size="sm" disabled={change.isPending} onClick={() => review('allow')}>
          {t.life.allowOnce}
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
      <button aria-label={t.life.dismissActivity} onClick={() => setDismissed(update.id)}>
        ×
      </button>
    </div>
  )
}

function ChatResult({ id, dismiss }: { id: string; dismiss: () => void }) {
  const { t } = useI18n()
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
          if (!(await window.pulseDesktop?.revealPath?.(path + '/' + item.output))) navigate(LIFE_ROUTE)
        }}
      >
        {t.life.showVerifiedResult}
      </Button>
      <button aria-label={t.life.dismissResult} onClick={dismiss}>
        ×
      </button>
    </div>
  )
}

function ChatAccess({ dismiss }: { dismiss: () => void }) {
  const { t } = useI18n()
  const { query, change } = useLife()
  if (!query.data?.enabled || query.data.work.care) return null
  return (
    <div className="flex items-center justify-center gap-2 px-4 py-2 text-xs">
      <div>
        <p className="mb-1 text-center text-muted-foreground">{t.life.whichProject}</p>
        <ProjectAccess act={change.mutateAsync} busy={change.isPending} path={query.data.work.project?.path} />
      </div>
      <button aria-label={t.life.dismissProjectRequest} onClick={dismiss}>
        ×
      </button>
    </div>
  )
}

export function LifePanel({ onClose }: { onClose: () => void }) {
  const { t } = useI18n()
  const scope = useStore($apiRequestScope)
  return (
    <Panel closeLabel={t.life.closeLife} onClose={onClose}>
      <LifeView key={JSON.stringify(scope)} />
    </Panel>
  )
}

const LIFE_TABS = ['overview', 'projects', 'automations', 'approvals', 'history'] as const
type LifeTab = (typeof LIFE_TABS)[number]

function useLifeTab() {
  const [params, setParams] = useSearchParams()
  const raw = params.get('tab')
  const tab: LifeTab = (LIFE_TABS as readonly string[]).includes(raw ?? '') ? (raw as LifeTab) : 'overview'
  const setTab = (next: LifeTab) => {
    setParams(
      previous => {
        const updated = new URLSearchParams(previous)
        if (next === 'overview') updated.delete('tab')
        else updated.set('tab', next)
        return updated
      },
      { replace: true }
    )
  }
  return [tab, setTab] as const
}

function LifeView() {
  const { t } = useI18n()
  const { query, change } = useLife(true)
  const navigate = useNavigate()
  const [tab, setTab] = useLifeTab()
  const [editing, setEditing] = useState('')
  const [value, setValue] = useState('')
  const [confirm, setConfirm] = useState('')
  const [confirmStop, setConfirmStop] = useState(false)
  const [showAllDrafts, setShowAllDrafts] = useState(false)
  const [brief, setBrief] = useState('')
  const [folder, setFolder] = useState('')
  const [pickerError, setPickerError] = useState(false)
  const [compose, setCompose] = useState(false)
  const model = query.data?.work?.route?.model || 'Gateway'
  const data = query.data
  if (query.isError || (data && !data.work))
    return (
      <div className="p-6">
        {t.life.backendMismatch}{' '}
        <Button onClick={() => void query.refetch()}>{t.life.retry}</Button>
      </div>
    )
  if (!data) return <p className="p-6">{t.life.loading}</p>
  const { work, enabled, encoding } = data
  const box = 'py-4 space-y-3 min-w-0 break-words [&>h2]:font-semibold [&>h2]:text-base'
  const row = 'border-t border-(--pv-hairline) py-3 text-sm whitespace-pre-wrap'
  const hint = 'text-xs leading-5 text-(--pv-ink-3)'
  const busy = change.isPending
  const watch = work.continuous || work.watch > Date.now() / 1000
  const drafts = work.items.filter(i => i.kind !== 'focus')
  const local = ambientOwnerConnectionId() === 'local'
  const submit = (action: string, id = '', value = '') => change.mutateAsync({ action, id, value })
  const send = (action: string, id = '', value = '') => change.mutate({ action, id, value })
  const estop = !!data.estop || data.heartbeat?.status === 'Stopped'
  const live = !!enabled && !estop && !!data.heartbeat?.fresh
  const state = estop
    ? t.life.statusStopped
    : !enabled
      ? t.life.statusPaused
      : data.heartbeat?.status || t.life.statusWaiting
  const callsToday = (work.calls || []).filter(at => at > Date.now() / 1000 - 86400).length
  const route = work.route
  const nowSec = Date.now() / 1000
  const pending = work.desktop?.pending
  const approvalPending = pending && !pending.approved && pending.expires > nowSec ? pending : null
  const blockedObjectives = (work.objectives || []).filter(o => o.status === 'blocked')
  const reviewDrafts = drafts.filter(d => d.status === 'review')
  const attentionCount = (approvalPending ? 1 : 0) + blockedObjectives.length + reviewDrafts.length
  const events = [
    ...work.log.map(e => ({ at: e.at, text: e.text })),
    ...data.history.map(h => ({ at: h.at, text: headline(h.summary, t) }))
  ].sort((a, b) => b.at - a.at)
  const approvalLog = work.log.filter(e => /approv|denied|allowed|permission|grant/i.test(e.text))
  const tabLabel: Record<LifeTab, string> = {
    overview: t.life.tabs.overview,
    projects: t.life.tabs.projects,
    automations: t.life.tabs.automations,
    approvals: t.life.tabs.approvals,
    history: t.life.tabs.history
  }

  const approvalCard = approvalPending ? (
    <article
      className="rounded-xl border border-(--pv-signal) bg-(--pv-signal-soft) p-4 text-sm"
      aria-label={`${t.life.approval} · ${work.desktop?.app}`}
    >
      <div className="flex flex-wrap items-center gap-2">
        <strong>
          {t.life.approval} · {work.desktop?.app}
        </strong>
        <span className={hint}>
          {t.life.approvalExpires(new Date(approvalPending.expires * 1000).toLocaleTimeString())}
        </span>
      </div>
      <p dir="auto" className="mt-2 max-h-32 overflow-auto whitespace-pre-wrap">
        {approvalPending.description}
      </p>
      <p className={hint}>{t.life.singleUse}</p>
      <div className="mt-3 flex gap-2">
        <Button
          size="sm"
          disabled={busy}
          onClick={() => send('desktop_review', approvalPending.id, 'allow')}
        >
          {t.life.allowOnce}
        </Button>
        <Button
          size="sm"
          variant="outline"
          disabled={busy}
          onClick={() => send('desktop_review', approvalPending.id, 'skip')}
        >
          {t.life.deny}
        </Button>
      </div>
    </article>
  ) : null

  const renderDrafts = (items: Draft[]) => (
    <>
      {items.map(i => (
        <article key={i.id} className={'mt-4 space-y-3 ' + row}>
          <p className={hint}>
            {date(i.created)} · {i.model} · {i.rating || i.status}
          </p>
          <h3 className="break-words font-medium">{i.text}</h3>
          {i.output && (
            <div className="space-y-3 rounded-xl border border-(--pv-hairline) bg-(--pv-surface) p-4">
              <p className={hint}>{t.life.draftUnverified}</p>
              <div className="select-text break-words leading-6">
                {i.output.replace(/\*\*([^*]+)\*\*/g, '$1')}
              </div>
              <p className={hint}>{t.life.draftRatingHint}</p>
            </div>
          )}
          {i.reason && <p className={hint}>{i.reason}</p>}
          <div className="flex flex-wrap gap-2">
            {i.status === 'review' && (
              <>
                <Button size="sm" variant="outline" disabled={busy} onClick={() => send('useful', i.id)}>
                  <Check size={13} />
                  {t.life.useful}
                </Button>
                <Button size="sm" variant="outline" disabled={busy} onClick={() => send('missed', i.id)}>
                  {t.life.needsWork}
                </Button>
              </>
            )}
            {i.status === 'blocked' && (
              <Button size="sm" disabled={busy} onClick={() => send('retry', i.id)}>
                {t.life.retry}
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
              {confirm === i.id ? t.life.confirmRemoval : t.life.remove}
            </Button>
          </div>
        </article>
      ))}
    </>
  )

  const composeEditor = compose ? (
    <>
      <div className="rounded-xl border border-(--pv-hairline) bg-(--pv-surface) p-4">
        <label htmlFor="brief" className="flex items-center gap-2 text-sm font-medium">
          <Feather size={15} />
          {t.life.leaveBrief}
        </label>
        <textarea
          className="mt-3 w-full resize-none bg-transparent text-sm leading-6 outline-none"
          id="brief"
          rows={3}
          maxLength={1600}
          placeholder={t.life.briefPlaceholder}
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
            {enabled ? t.life.queueDraft : t.life.resumeFirst}
          </Button>
        </div>
      </div>
      <p className={'mt-2 ' + hint}>
        {t.life.draftsOnly}{' '}
        {data.gateway ? t.life.gatewayDetected : t.life.gatewayUnconfirmed}
      </p>
    </>
  ) : null

  return (
    <div className="mx-auto flex min-h-0 w-full max-w-3xl flex-1 flex-col text-foreground">
      <header className="flex flex-wrap items-center gap-2 pb-4">
        <Activity size={18} />
        <span className="text-lg font-semibold tracking-tight">{t.life.title}</span>
        {tab !== 'overview' && <span className={hint}>{state}</span>}
        <div className="flex-1" />
        <Button size="sm" variant="ghost" aria-label={t.life.refresh} onClick={() => void query.refetch()}>
          <RefreshCw size={14} />
        </Button>
        {estop ? (
          <Button size="sm" variant="outline" disabled={busy} onClick={() => send('clear_emergency_stop')}>
            {t.life.liftEmergencyStop}
          </Button>
        ) : (
          <>
            {confirmStop ? (
              <>
                <Button
                  size="sm"
                  variant="destructive"
                  disabled={busy}
                  onClick={() => {
                    send('emergency_stop')
                    setConfirmStop(false)
                  }}
                >
                  {t.life.confirmEmergencyStop}
                </Button>
                <Button size="sm" variant="ghost" onClick={() => setConfirmStop(false)}>
                  {t.life.cancel}
                </Button>
              </>
            ) : (
              <Button size="sm" variant="ghost" onClick={() => setConfirmStop(true)}>
                <ShieldAlert size={14} />
                {t.life.emergencyStop}
              </Button>
            )}
            <Button size="sm" variant="outline" disabled={busy} onClick={() => send(enabled ? 'pause' : 'enable')}>
              {enabled ? <CirclePause size={14} /> : <Play size={14} />}
              {enabled ? t.life.pause : t.life.resume}
            </Button>
          </>
        )}
      </header>
      <GatewayAccess data={data} change={change} />
      <nav className="flex gap-5 overflow-x-auto border-b border-(--pv-hairline)" aria-label={t.life.title}>
        {LIFE_TABS.map(id => (
          <button
            key={id}
            className={
              'shrink-0 border-b-2 pb-2 text-sm ' +
              (tab === id
                ? 'border-(--pv-signal) font-medium text-(--pv-ink)'
                : 'border-transparent text-(--pv-ink-3) hover:text-(--pv-ink)')
            }
            aria-pressed={tab === id}
            onClick={() => setTab(id)}
          >
            {tabLabel[id]}
          </button>
        ))}
      </nav>
      {change.isError && (
        <p role="alert" className="py-3 text-sm text-(--pv-danger)">
          {t.life.changeError}
        </p>
      )}
      <div className="min-h-0 flex-1 overflow-y-auto pb-4 pr-2">
        {!enabled && !estop && data.first_visit ? (
          <section
            className="mx-auto mt-8 max-w-xl rounded-2xl border border-(--pv-hairline) bg-(--pv-surface) p-6 text-center"
            style={{ boxShadow: 'var(--pv-elev-1)' }}
          >
            <Activity size={24} className="mx-auto text-(--pv-pulse)" />
            <h2 className="mt-3 text-xl font-semibold tracking-tight">{t.life.setupTitle}</h2>
            <p className="mt-2 text-sm leading-6 text-(--pv-ink-2)">{t.life.setupBody}</p>
            <div className="mt-5 flex justify-center">
              <Button disabled={busy} onClick={() => send('enable')}>
                <Play size={14} />
                {t.life.setUp}
              </Button>
            </div>
          </section>
        ) : (
          <>
            {estop && (
              <div
                role="alert"
                className="mt-4 rounded-xl border border-(--pv-danger) bg-(--pv-surface) p-4 text-sm"
              >
                <strong className="flex items-center gap-2 text-(--pv-danger)">
                  <ShieldAlert size={16} />
                  {t.life.stoppedTitle}
                </strong>
                <p className="mt-1 text-(--pv-ink-2)">{t.life.stoppedBody}</p>
              </div>
            )}
            {!enabled && !estop && (
              <div className="mt-4 flex flex-wrap items-center gap-3 rounded-xl border border-(--pv-hairline) bg-(--pv-surface-subtle) p-4 text-sm">
                <div className="min-w-0 flex-1">
                  <strong>{t.life.pausedTitle}</strong>
                  <p className="text-(--pv-ink-2)">{t.life.pausedBody}</p>
                </div>
                <Button size="sm" disabled={busy} onClick={() => send('enable')}>
                  <Play size={14} />
                  {t.life.resume}
                </Button>
              </div>
            )}

            {tab === 'overview' && (
              <>
                <section
                  className="mt-4 rounded-xl border border-(--pv-hairline) bg-(--pv-surface) p-4 text-sm"
                  aria-label={t.life.statusRibbon}
                >
                  <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
                    <span className="inline-flex items-center gap-1.5 font-medium">
                      <span
                        className={
                          'inline-block size-2 rounded-full ' +
                          (estop ? 'bg-(--pv-danger)' : live ? 'bg-(--pv-pulse)' : 'bg-(--pv-ink-3)')
                        }
                      />
                      {state}
                    </span>
                    {data.checked ? (
                      <span className="text-(--pv-ink-3)">{t.life.lastCheck(date(data.checked))}</span>
                    ) : null}
                  </div>
                  <div className="mt-1 flex flex-wrap gap-x-3 gap-y-1 text-(--pv-ink-2)">
                    <span>
                      {route
                        ? t.life.modelRoute(`${route.provider} / ${route.model}`)
                        : t.life.modelSameAsChat}
                    </span>
                    <span>{t.life.callsToday(callsToday)}</span>
                    <span className={data.gateway ? 'text-(--pv-success)' : 'text-(--pv-warning)'}>
                      {data.gateway ? t.life.gatewayHealthy : t.life.gatewayMissing}
                    </span>
                  </div>
                </section>

                <section className={box} aria-label={t.life.attention}>
                  <h2>
                    {t.life.attention}
                    {attentionCount > 0 ? ` (${attentionCount})` : ''}
                  </h2>
                  {attentionCount === 0 && <p className={hint}>{t.life.attentionEmpty}</p>}
                  {approvalCard}
                  {blockedObjectives.map(o => (
                    <div
                      key={o.id}
                      className="flex flex-wrap items-center gap-2 rounded-xl border border-(--pv-hairline) bg-(--pv-surface) p-3 text-sm"
                    >
                      <AlertTriangle size={15} className="text-(--pv-danger)" />
                      <span className="min-w-0 flex-1">
                        <strong>{t.life.blocked}</strong> · {o.goal}
                      </span>
                      <Button size="sm" variant="outline" onClick={() => setTab('projects')}>
                        {t.life.open}
                      </Button>
                    </div>
                  ))}
                  {reviewDrafts.map(d => (
                    <div
                      key={d.id}
                      className="flex flex-wrap items-center gap-2 rounded-xl border border-(--pv-hairline) bg-(--pv-surface) p-3 text-sm"
                    >
                      <FileText size={15} className="text-(--pv-signal)" />
                      <span className="min-w-0 flex-1 truncate">
                        <strong>{t.life.draftReady}</strong> · {d.text}
                      </span>
                      <Button
                        size="sm"
                        variant="outline"
                        onClick={() => {
                          setShowAllDrafts(true)
                          setTab('overview')
                        }}
                      >
                        {t.life.review}
                      </Button>
                    </div>
                  ))}
                </section>

                <section className={box} aria-label={t.life.doingNow}>
                  <h2>{t.life.doingNow}</h2>
                  {!work.focus && !work.project && !work.care && !watch && !work.desktop && (
                    <p className={hint}>{t.life.doingEmpty}</p>
                  )}
                  {work.focus && (
                    <div className="flex flex-wrap items-center gap-2 text-sm">
                      <span className="min-w-0 flex-1">
                        <strong>{t.life.focus}</strong> · {work.focus.text}
                        {work.focus.next ? (
                          <span className={hint}> · {t.life.nextCheck(date(work.focus.next))}</span>
                        ) : null}
                      </span>
                      <Button size="sm" variant="ghost" onClick={() => setTab('overview')}>
                        {t.life.open}
                      </Button>
                    </div>
                  )}
                  {work.project && (
                    <div className="flex flex-wrap items-center gap-2 text-sm">
                      <span className="min-w-0 flex-1">
                        <strong>{t.life.project}</strong> · {work.project.path}
                        {enabled ? <span className={hint}> · {t.life.watching}</span> : null}
                      </span>
                      <Button size="sm" variant="ghost" onClick={() => setTab('projects')}>
                        {t.life.open}
                      </Button>
                    </div>
                  )}
                  {watch && (
                    <div className="flex flex-wrap items-center gap-2 text-sm">
                      <span className="min-w-0 flex-1">
                        <strong>{t.life.watch}</strong> ·{' '}
                        {work.continuous ? t.life.untilStopped : date(work.watch)}
                      </span>
                      <Button size="sm" variant="ghost" onClick={() => setTab('automations')}>
                        {t.life.open}
                      </Button>
                    </div>
                  )}
                  {work.desktop && (
                    <div className="flex flex-wrap items-center gap-2 text-sm">
                      <span className="min-w-0 flex-1">
                        <strong>{t.life.appGoal}</strong> · {work.desktop.app} · {work.desktop.phase}
                      </span>
                      <Button size="sm" variant="ghost" onClick={() => setTab('automations')}>
                        {t.life.open}
                      </Button>
                    </div>
                  )}
                </section>

                <section className={box} aria-label={t.life.recentActivity}>
                  <div className="flex items-center justify-between gap-2">
                    <h2>{t.life.recentActivity}</h2>
                    <div className="flex gap-1">
                      <Button size="sm" variant="ghost" onClick={() => navigate(STARMAP_ROUTE)}>
                        {t.life.openBrain} <ArrowUpRight size={13} />
                      </Button>
                      <Button size="sm" variant="ghost" onClick={() => setTab('history')}>
                        {t.life.viewAllHistory}
                      </Button>
                    </div>
                  </div>
                  {!events.length && <p className={hint}>{t.life.historyEmpty}</p>}
                  {events.slice(0, 5).map((e, i) => (
                    <div className={'flex flex-wrap gap-4 ' + row} key={i}>
                      <time className={hint}>{date(e.at)}</time>
                      {e.text}
                    </div>
                  ))}
                </section>

                <section className={box} aria-label={t.life.tabs.overview}>
                  <Today
                    focus={work.focus}
                    heartbeat={data.heartbeat}
                    enabled={enabled}
                    send={submit}
                    busy={busy}
                    messages={work.items.filter(i => i.kind === 'focus')}
                    items={work.objectives || []}
                    open={name => setTab(name === 'Projects' ? 'projects' : 'overview')}
                    folder={work.project?.path}
                    care={work.care}
                    model={model}
                    alerts={work.alerts}
                    local={local}
                  />
                </section>

                <section className="mb-3 border-t border-(--pv-hairline) pt-4">
                  <div className="flex items-center justify-between gap-2">
                    <h2 className="text-sm font-semibold">
                      {showAllDrafts ? t.life.allDrafts : t.life.drafts}
                    </h2>
                    <div className="flex gap-1">
                      {showAllDrafts && (
                        <Button size="sm" variant="ghost" onClick={() => setShowAllDrafts(false)}>
                          <ArrowLeft size={13} />
                          {t.life.backToOverview}
                        </Button>
                      )}
                      <Button size="sm" variant="ghost" disabled={!enabled} onClick={() => setCompose(!compose)}>
                        {compose ? t.life.closeEditor : t.life.newBrief}
                      </Button>
                    </div>
                  </div>
                  <p className={hint}>{t.life.queueUsed(drafts.length, 30)}</p>
                  {composeEditor}
                  {!drafts.length && <p className={'mt-3 ' + hint}>{t.life.noDrafts}</p>}
                  {renderDrafts(showAllDrafts ? drafts : drafts.slice(0, 3))}
                  {!showAllDrafts && drafts.length > 3 && (
                    <Button className="mt-3" size="sm" variant="outline" onClick={() => setShowAllDrafts(true)}>
                      {t.life.allDrafts} ({drafts.length})
                    </Button>
                  )}
                </section>
              </>
            )}

            {tab === 'projects' && (
              <>
                <section className={box}>
                  <h2>{t.life.projectFolder}</h2>
                  {work.project ? (
                    <>
                      <p className="text-sm">{work.project.path}</p>
                      <p className="text-sm">{work.project.report}</p>
                      {work.project.metadata !== false && (
                        <p className={hint}>
                          {enabled
                            ? t.life.lastCheckedActive(date(work.project.checked))
                            : t.life.lastCheckedPaused(date(work.project.checked))}
                        </p>
                      )}
                      <Button size="sm" variant="outline" disabled={busy} onClick={() => send('forget_project')}>
                        {t.life.stopForget}
                      </Button>
                    </>
                  ) : (
                    <>
                      <p className={hint}>{t.life.chooseFolderDesc}</p>
                      {local ? (
                        <>
                          {folder && <p className="text-sm">{folder}</p>}
                          {pickerError && <p role="alert">{t.life.folderPickerError}</p>}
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
                              {t.life.chooseFolder}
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
                                {t.life.useFolder}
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
                                {t.life.useWithChecks}
                              </Button>
                            )}
                          </div>
                        </>
                      ) : (
                        <p className={hint}>{t.life.localOnly}</p>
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
                  {work.project && local && (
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
                  <h2>{t.life.commitments}</h2>
                  {!data.intentions.length && <p className={hint}>{t.life.commitmentsEmpty}</p>}
                  {data.intentions.map(i => (
                    <div key={i.id} className={row}>
                      {i.text}
                      <p className={hint}>
                        {i.state} · {date(i.due)}
                      </p>
                      {confirm === i.id ? (
                        <div>
                          {t.life.removeReminderConfirm}{' '}
                          <Button
                            disabled={busy}
                            size="sm"
                            onClick={() => change.mutate({ action: 'complete', id: i.id })}
                          >
                            {t.life.confirm}
                          </Button>{' '}
                          <Button size="sm" variant="ghost" onClick={() => setConfirm('')}>
                            {t.life.back}
                          </Button>
                        </div>
                      ) : (
                        <Button size="sm" variant="outline" onClick={() => setConfirm(i.id)}>
                          {t.life.markDone}
                        </Button>
                      )}
                    </div>
                  ))}
                </section>
                <section className={box}>
                  <h2>{t.life.projectsScheduled}</h2>
                  <Button variant="outline" size="sm" onClick={() => navigate(CRON_ROUTE)}>
                    {t.life.manageScheduled} <ArrowUpRight size={13} />
                  </Button>
                  {data.projects.map((p, i) => (
                    <span
                      className="mr-2 inline-block rounded-lg bg-(--pv-pulse-soft) px-2 py-1 text-sm text-(--pv-ink)"
                      key={i}
                    >
                      {p}
                    </span>
                  ))}
                  {!data.jobs.length && <p className={hint}>{t.life.noJobs}</p>}
                  {data.jobs.map((j, i) => (
                    <div className={row} key={i}>
                      {j.name} · {j.status}
                      {!j.enabled && ' · ' + t.life.jobInactive}
                      <p className={hint}>{t.life.jobLastNext(j.last || '—', j.next || '—')}</p>
                    </div>
                  ))}
                </section>
              </>
            )}

            {tab === 'automations' && (
              <>
                <section className={box}>
                  <h2>{t.life.automationsBackground}</h2>
                  <MinimizeToTraySetting />
                  <p className={hint}>
                    {t.life.reviewsNote(
                      data.gateway ? t.life.gatewayDetected : t.life.gatewayUnconfirmed,
                      date(data.checked)
                    )}
                  </p>
                  <h3 className="text-sm font-medium">{t.life.watchBlockers}</h3>
                  <p className={hint}>
                    {t.life.watchDesc(watch ? work.model : model)}{' '}
                    {work.continuous
                      ? t.life.watchActiveStopped
                      : watch
                        ? t.life.watchActiveUntil(date(work.watch))
                        : ''}
                  </p>
                  <Button
                    size="sm"
                    disabled={busy || (!enabled && !watch)}
                    variant="outline"
                    onClick={() => send(watch ? 'unwatch' : 'watch', model)}
                  >
                    {watch ? t.life.stopWatching : t.life.watch24h}
                  </Button>
                  {!watch && (
                    <Button
                      className="ml-2"
                      size="sm"
                      variant="outline"
                      disabled={busy || !enabled}
                      onClick={() => send('watch_continuous', model)}
                    >
                      {t.life.watchUntilStopped}
                    </Button>
                  )}
                  <h3 className="text-sm font-medium">{t.life.memoryRecovery(data.brain)}</h3>
                  <p className={hint}>{t.life.memoryRecoveryDesc(encoding.pending, encoding.uncertain)}</p>
                  <Button
                    size="sm"
                    disabled={busy}
                    variant="outline"
                    onClick={() => send(encoding.durable ? 'volatile' : 'durable')}
                  >
                    {encoding.durable ? t.life.disableRecovery : t.life.enableRecovery}
                  </Button>
                  <h3 className="text-sm font-medium">{t.life.localData}</h3>
                  <p className={hint}>{t.life.localDataDesc}</p>
                  <Button
                    size="sm"
                    variant="outline"
                    disabled={busy}
                    onClick={() => {
                      if (confirm === 'clear') send('clear')
                      setConfirm(confirm === 'clear' ? '' : 'clear')
                    }}
                  >
                    {confirm === 'clear' ? t.life.confirmClear : t.life.clearDrafts}
                  </Button>
                </section>
                <section className={box}>
                  <h2>{t.life.automationsScheduled}</h2>
                  <Button variant="outline" size="sm" onClick={() => navigate(CRON_ROUTE)}>
                    {t.life.manageScheduled} <ArrowUpRight size={13} />
                  </Button>
                  {!data.jobs.length && <p className={hint}>{t.life.automationsEmpty}</p>}
                  {data.jobs.map((j, i) => (
                    <div className={row} key={i}>
                      {j.name} · {j.status}
                      {!j.enabled && ' · ' + t.life.jobInactive}
                      <p className={hint}>{t.life.jobLastNext(j.last || '—', j.next || '—')}</p>
                    </div>
                  ))}
                </section>
              </>
            )}

            {tab === 'approvals' && (
              <section className={box} aria-label={t.life.tabs.approvals}>
                <h2>{t.life.tabs.approvals}</h2>
                {approvalCard ?? <p className={hint}>{t.life.approvalsEmpty}</p>}
                <h3 className="pt-2 text-sm font-medium">{t.life.approvalsRecent}</h3>
                {!approvalLog.length && <p className={hint}>{t.life.approvalsNone}</p>}
                {approvalLog.map((e, i) => (
                  <div className={'flex flex-wrap gap-4 ' + row} key={i}>
                    <time className={hint}>{date(e.at)}</time>
                    {e.text}
                  </div>
                ))}
              </section>
            )}

            {tab === 'history' && (
              <section className={box} aria-label={t.life.tabs.history}>
                <h2>{t.life.historyTitle}</h2>
                {!events.length && <p className={hint}>{t.life.historyEmpty}</p>}
                {events.map((e, i) => {
                  const day = new Date(e.at * 1000).toDateString()
                  const prev = i > 0 ? new Date(events[i - 1].at * 1000).toDateString() : ''
                  return (
                    <div key={i}>
                      {day !== prev && (
                        <h3 className="pt-3 text-xs font-semibold uppercase tracking-wide text-(--pv-ink-3)">
                          {new Date(e.at * 1000).toLocaleDateString(undefined, {
                            weekday: 'short',
                            month: 'short',
                            day: 'numeric'
                          })}
                        </h3>
                      )}
                      <div className={'flex flex-wrap gap-4 ' + row}>
                        <time className={hint}>{date(e.at)}</time>
                        {e.text}
                      </div>
                    </div>
                  )
                })}
              </section>
            )}
          </>
        )}
      </div>
    </div>
  )
}
