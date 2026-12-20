import { useState } from 'react'

import { Button } from '@/components/ui/button'
import { useI18n } from '@/i18n'

export type Objective = {
  id: string
  goal: string
  source: string
  criteria: string
  status: string
  reason: string
  priority: string
  deadline: number
  after: string
  repeat: boolean
  output?: string
  output_hash?: string
  input_hash?: string
  evidence?: string
  verified?: number
  method?: string
  lesson?: string
  attempts?: number
  runs: number
  memory?: string
}

type Props = {
  path: string
  items: Objective[]
  enabled: boolean
  frozen: boolean
  busy: boolean
  submit: (body: Record<string, string>) => Promise<{ token?: string; criteria?: string }>
}

const field = 'w-full rounded-lg border border-current/15 bg-transparent p-2 text-sm'
const hint = 'text-xs leading-5 text-muted-foreground'

export function Objectives({ path, items, enabled, busy, frozen, submit }: Props) {
  const { t } = useI18n()
  const [editing, setEditing] = useState(false)
  const [preview, setPreview] = useState<{ token: string; criteria: string; value: string }>()
  const [error, setError] = useState('')
  const [goal, setGoal] = useState('')
  const [source, setSource] = useState('')
  const [repeat, setRepeat] = useState(false)
  const [priority, setPriority] = useState('normal')
  const [deadline, setDeadline] = useState('')
  const [after, setAfter] = useState('')
  const request = JSON.stringify({
    goal,
    source,
    repeat,
    priority,
    deadline: deadline ? Math.floor(new Date(deadline).getTime() / 1000) : 0,
    after
  })
  const approved = preview && preview.value === request
  async function send(action: string, id = '', value = '') {
    setError('')
    try {
      const result = await submit({ action, id, value })
      if (action === 'preview_objective' && result.criteria && result.token) {
        setPreview({ token: result.token, criteria: result.criteria, value })
      }
      if (action === 'delegate') {
        setEditing(false)
        setGoal('')
        setSource('')
        setRepeat(false)
        setPriority('normal')
        setAfter('')
        setDeadline('')
        setPreview(undefined)
      }
    } catch {
      setPreview(undefined)
      setError(action === 'preview_objective' ? t.life.objectivePreviewError : t.life.objectiveScopeError)
    }
  }
  return (
    <section className="space-y-3 border-t border-current/10 py-4">
      <div className="flex items-center justify-between">
        <h2 className="font-semibold">{t.life.delegatedWork}</h2>
        <Button
          variant="outline"
          size="sm"
          disabled={busy || !enabled}
          onClick={() => {
            setEditing(!editing)
            setPreview(undefined)
            setError('')
          }}
        >
          {editing ? t.life.cancel : t.life.newObjective}
        </Button>
      </div>
      {error && (
        <p role="alert" className="text-sm">
          {error}
        </p>
      )}
      {editing ? (
        <div className="space-y-3 rounded-xl border border-current/15 p-4">
          <input
            className={field}
            aria-label={t.life.objectiveLabel}
            maxLength={500}
            placeholder={t.life.objectivePlaceholder}
            value={goal}
            onChange={e => setGoal(e.target.value)}
          />
          <input
            className={field}
            aria-label={t.life.inputFile}
            placeholder="data/export.csv"
            value={source}
            onChange={e => setSource(e.target.value)}
          />
          <p className={hint}>{t.life.objectiveDesc}</p>
          <details className={hint}>
            <summary className="cursor-pointer">{t.life.functionExampleFormat}</summary>
            <p>{t.life.functionExampleDesc}</p>
            <code>
              {JSON.stringify({
                name: 'slug',
                examples: [
                  ['Hello World', 'hello-world'],
                  ['  One ', 'one'],
                  ['A   B', 'a-b']
                ]
              })}
            </code>
          </details>
          <div className="grid gap-3 sm:grid-cols-2">
            <label className={hint}>
              {t.life.priorityLabel}
              <select className={field} value={priority} onChange={e => setPriority(e.target.value)}>
                <option value="normal">{t.life.priorityNormal}</option>
                <option value="high">{t.life.priorityHigh}</option>
              </select>
            </label>
            <label className={hint}>
              {t.life.targetTime}
              <input
                type="datetime-local"
                className={field}
                value={deadline}
                onChange={e => setDeadline(e.target.value)}
              />
            </label>
          </div>
          {!!items.length && (
            <label className={hint}>
              {t.life.startAfter}
              <select className={field} value={after} onChange={e => setAfter(e.target.value)}>
                <option value="">{t.life.noDependency}</option>
                {items.map(i => (
                  <option key={i.id} value={i.id}>
                    {i.goal}
                  </option>
                ))}
              </select>
            </label>
          )}
          <label className="flex gap-2 text-sm">
            <input type="checkbox" checked={repeat} onChange={e => setRepeat(e.target.checked)} />
            {t.life.repeatOnChanges}
          </label>
          {approved && (
            <div className="space-y-2 text-sm">
              <strong>{preview.criteria}</strong>
              <p className="break-all">
                {t.life.objectivePlan(path, source, repeat ? t.life.onChanges : t.life.once)}
              </p>
              <p className={hint}>{t.life.objectiveTickNote}</p>
            </div>
          )}
          <Button
            size="sm"
            disabled={!enabled || busy || !source || !goal.trim()}
            onClick={() =>
              void (approved ? send('delegate', preview.token, request) : send('preview_objective', '', request))
            }
          >
            {approved ? t.life.approveAndQueue : t.life.reviewPlan}
          </Button>
        </div>
      ) : (
        !items.length && <p className={hint}>{t.life.objectivesEmpty}</p>
      )}
      {items.map(item => (
        <article key={item.id} className="space-y-2 break-words border-t border-current/10 py-3 text-sm">
          <div className="flex items-center justify-between gap-2">
            <strong>{item.goal}</strong>
            <span className={hint}>{item.status}</span>
          </div>
          <p>{item.reason}</p>
          <p className={hint}>
            {item.source} · {item.priority} · {item.repeat ? t.life.onChanges : t.life.once}
            {item.deadline ? ' · ' + t.life.targetAt(new Date(item.deadline * 1000).toLocaleString()) : ''}
          </p>
          {item.verified && (
            <p className="break-all">
              {item.output} · {item.evidence}
            </p>
          )}
          {item.lesson && <p className={hint}>{item.lesson}</p>}
          <details className={hint}>
            <summary className="cursor-pointer">{t.life.planAndEvidence}</summary>
            <p>{item.criteria}</p>
            {item.after && <p>{t.life.dependsOn(items.find(i => i.id === item.after)?.goal || '')}</p>}
            {item.method && (
              <p>{t.life.methodStats(item.method, item.attempts || 0, item.runs)}</p>
            )}
            {item.verified && (
              <p>
                {new Date(item.verified * 1000).toLocaleString()} · {item.memory}
              </p>
            )}
            {item.input_hash && <p className="break-all">{t.life.inputSha(item.input_hash)}</p>}
            {item.output_hash && <p className="break-all">{t.life.expectedSha(item.output_hash)}</p>}
          </details>
          {['waiting', 'blocked'].includes(item.status) && (
            <Button
              size="sm"
              variant="outline"
              disabled={busy || !enabled}
              onClick={() => void send('retry_objective', item.id)}
            >
              {t.life.retry}
            </Button>
          )}
          {['verified', 'stopped'].includes(item.status) ? (
            <Button size="sm" variant="ghost" disabled={busy} onClick={() => void send('dismiss_objective', item.id)}>
              {t.life.removeFromList}
            </Button>
          ) : (
            <Button size="sm" variant="ghost" disabled={busy} onClick={() => void send('stop_objective', item.id)}>
              {t.life.stopObjective}
            </Button>
          )}
        </article>
      ))}
      {(frozen || items.some(i => i.source.toLowerCase().endsWith('.csv'))) && (
        <Button
          variant="outline"
          size="sm"
          disabled={busy}
          onClick={() => void send(frozen ? 'learn_csv' : 'reset_csv')}
        >
          {frozen ? t.life.useVerifiedCsv : t.life.restoreCsvMethod}
        </Button>
      )}
    </section>
  )
}
