import { useState } from 'react'

import { Button } from '@/components/ui/button'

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
      setError(
        action === 'preview_objective'
          ? 'Use one supported action and a relative file name. No permission granted.'
          : 'Refresh to check the current scope and prerequisites.'
      )
    }
  }
  return (
    <section className="space-y-3 border-t border-current/10 py-4">
      <div className="flex items-center justify-between">
        <h2 className="font-semibold">Delegated work</h2>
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
          {editing ? 'Cancel' : 'New objective'}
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
            aria-label="Objective"
            maxLength={500}
            placeholder="Remove duplicate rows from my export"
            value={goal}
            onChange={e => setGoal(e.target.value)}
          />
          <input
            className={field}
            aria-label="Input file"
            placeholder="data/export.csv"
            value={source}
            onChange={e => setSource(e.target.value)}
          />
          <p className={hint}>
            Remove duplicate CSV rows, fix JSON trailing commas, repair Python block colons or build a Python text
            function from examples.
          </p>
          <details className={hint}>
            <summary className="cursor-pointer">Function example format</summary>
            <p>
              Provide a JSON file with a lowercase name and at least three different input and output pairs. Supported
              operations include case changes, whitespace, reversal and separators.
            </p>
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
              Priority
              <select className={field} value={priority} onChange={e => setPriority(e.target.value)}>
                <option value="normal">Normal</option>
                <option value="high">High</option>
              </select>
            </label>
            <label className={hint}>
              Target time (optional)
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
              Start after
              <select className={field} value={after} onChange={e => setAfter(e.target.value)}>
                <option value="">No dependency</option>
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
            Repeat on changes every five minutes, up to 20 runs
          </label>
          {approved && (
            <div className="space-y-2 text-sm">
              <strong>{preview.criteria}</strong>
              <p className="break-all">
                Read {path}/{source}. Save a new PULSE- file in the project root {repeat ? 'on each change' : 'once'}.
                Keep the original. No upload or execution of project code.
              </p>
              <p className={hint}>
                The next active scheduler tick starts the work. Stop or forget the folder to revoke access. Existing
                results stay on disk.
              </p>
            </div>
          )}
          <Button
            size="sm"
            disabled={!enabled || busy || !source || !goal.trim()}
            onClick={() =>
              void (approved ? send('delegate', preview.token, request) : send('preview_objective', '', request))
            }
          >
            {approved ? 'Approve and queue' : 'Review plan'}
          </Button>
        </div>
      ) : (
        !items.length && (
          <p className={hint}>
            Grant access to one file at a time. Each result is saved in the project and checked on disk.
          </p>
        )
      )}
      {items.map(item => (
        <article key={item.id} className="space-y-2 break-words border-t border-current/10 py-3 text-sm">
          <div className="flex items-center justify-between gap-2">
            <strong>{item.goal}</strong>
            <span className={hint}>{item.status}</span>
          </div>
          <p>{item.reason}</p>
          <p className={hint}>
            {item.source} · {item.priority} · {item.repeat ? 'On changes' : 'Once'}
            {item.deadline ? ' · Target ' + new Date(item.deadline * 1000).toLocaleString() : ''}
          </p>
          {item.verified && (
            <p className="break-all">
              {item.output} · {item.evidence}
            </p>
          )}
          {item.lesson && <p className={hint}>{item.lesson}</p>}
          <details className={hint}>
            <summary className="cursor-pointer">Plan and evidence</summary>
            <p>{item.criteria}</p>
            {item.after && <p>Depends on {items.find(i => i.id === item.after)?.goal}</p>}
            {item.method && (
              <p>
                {item.method} · {item.attempts} attempts · {item.runs} verified runs
              </p>
            )}
            {item.verified && (
              <p>
                {new Date(item.verified * 1000).toLocaleString()} · {item.memory}
              </p>
            )}
            {item.input_hash && <p className="break-all">Input SHA-256 {item.input_hash}</p>}
            {item.output_hash && <p className="break-all">Expected SHA-256 {item.output_hash}</p>}
          </details>
          {['waiting', 'blocked'].includes(item.status) && (
            <Button
              size="sm"
              variant="outline"
              disabled={busy || !enabled}
              onClick={() => void send('retry_objective', item.id)}
            >
              Retry
            </Button>
          )}
          {['verified', 'stopped'].includes(item.status) ? (
            <Button size="sm" variant="ghost" disabled={busy} onClick={() => void send('dismiss_objective', item.id)}>
              Remove from list
            </Button>
          ) : (
            <Button size="sm" variant="ghost" disabled={busy} onClick={() => void send('stop_objective', item.id)}>
              Stop objective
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
          {frozen ? 'Use verified CSV procedures' : 'Restore baseline CSV method'}
        </Button>
      )}
    </section>
  )
}
