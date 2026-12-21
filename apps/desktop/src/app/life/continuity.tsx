import { ArrowUpRight, Check, ChevronRight, FolderOpen, MessageCircle, Send, Sparkles } from 'lucide-react'
import { useState } from 'react'

import { Button } from '@/components/ui/button'

import type { Objective } from './objectives'
import { pulseRuntime } from './runtime'

export type Heartbeat = { tick?: number; fresh: boolean; status: string }

export function activityLabel(status?: string) {
  switch (status) {
    case 'Waiting for scheduler':
      return 'Waiting for first check'

    case 'Choose a model':
      return 'Background model needed'

    case 'Following your focus':
      return 'Following your goal'

    default:
      return status || 'Connecting…'
  }
}

export type Focus = { id: string; text: string; model: string; priority?: string; reply?: string; checked?: number }
export type Care = {
  id?: string
  issue?: string
  tree?: boolean
  overview?: string
  kinds: string[]
  reason: string
  checked: number
  eligible?: number
  pending?: number
}
export type Message = {
  id: string
  status: string
  text: string
  output?: string
  reply?: string
  answered?: boolean
  reason?: string
  rating?: string
  created: number
}
type SendAction = (action: string, id?: string, value?: string) => Promise<unknown>

const labels: Record<string, string> = {
  examples: 'Build Python helpers from test examples',
  function: 'Build Python helpers from example specs',
  notes: 'Extract open tasks from Markdown',
  csv: 'Remove duplicate CSV rows',
  json: 'Repair JSON trailing commas',
  python: 'Repair missing Python colons'
}

const time = (value?: number) =>
  value ? new Date(value * 1000).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }) : '—'

const hint = 'text-xs leading-5 text-muted-foreground'

const input =
  'w-full resize-none rounded-xl border border-current/15 bg-transparent p-3 text-sm outline-none focus:border-current/40'

export function PulseSignal({ live }: { live: boolean }) {
  return (
    <svg
      aria-hidden="true"
      className={'h-16 w-40 shrink-0 text-(--ui-accent) ' + (live ? '' : 'opacity-40 grayscale')}
      viewBox="0 0 160 64"
    >
      {Array.from({ length: 9 }, (_, i) => (
        <path
          d={`M 1 32 C 35 32 33 ${12 + 4 * i} 55 ${32 + i} S 75 ${1 + i * 5} 86 ${22 + i * 3} S 95 ${68 - i * 4} 112 35 S 140 32 159 32`}
          fill="none"
          key={i}
          opacity={i === 4 ? 1 : 0.32}
          stroke="currentColor"
          strokeWidth={i === 4 ? 2 : 1.2}
        />
      ))}
      {live && <circle className="motion-safe:animate-pulse" cx="86" cy="34" fill="currentColor" r="4" />}
    </svg>
  )
}

export function Today({
  focus,
  heartbeat,
  enabled,
  send,
  busy,
  messages,
  items,
  open,
  folder,
  care,
  model,
  alerts,
  local
}: {
  focus?: Focus
  heartbeat?: Heartbeat
  enabled: boolean
  send: SendAction
  busy: boolean
  messages: Message[]
  items: Objective[]
  open: (tab: string) => void
  folder?: string
  care?: Care
  model: string
  alerts?: boolean
  local: boolean
}) {
  const [edit, setEdit] = useState(false)
  const [text, setText] = useState('')
  const [reply, setReply] = useState('')
  const [remember, setRemember] = useState(false)
  const [revealError, setRevealError] = useState(false)
  const latest = messages[0]
  const live = !!(enabled && heartbeat?.fresh && !care?.issue)

  const results = items
    .filter(i => i.verified && i.output && ['verified', 'watching'].includes(i.status))
    .sort((a, b) => Number(b.verified) - Number(a.verified))

  const blocked = items.filter(i => i.status === 'blocked')
  const waiting = items.filter(i => ['queued', 'staged', 'learning', 'waiting'].includes(i.status))
  const hour = new Date().getHours()
  const greeting = hour < 12 ? 'Good morning' : hour < 18 ? 'Good afternoon' : 'Good evening'

  async function submit(action: string, id = '', value = '') {
    try {
      await send(action, id, value)

      if (['follow', 'stop_following', 'focus_reply', 'remember_reply'].includes(action)) {
        setReply('')
        setRemember(false)
        setEdit(false)
        setText('')
      }
    } catch {
      /* The shared Life mutation displays the server failure. Preserve the text. */
    }
  }

  return (
    <div className="mb-6 space-y-6">
      <header className="flex items-center justify-between gap-4 pt-6">
        <div className="min-w-0">
          <div className={'flex items-center gap-2 ' + hint}>
            <span className={'size-2 rounded-full ' + (live ? 'bg-(--ui-accent)' : 'bg-current opacity-35')} />
            {!enabled ? 'Paused' : activityLabel(heartbeat?.status)}{' '}
            {heartbeat?.tick && ' · Last check ' + time(heartbeat.tick)}
          </div>
          <h1 className="mt-2 text-3xl font-semibold tracking-tight">{greeting}.</h1>
          <p className="mt-1 text-sm text-muted-foreground">
            {!enabled
              ? 'Resume background work to keep working between conversations.'
              : care?.issue
                ? care.issue
                : !live
                  ? 'You can chat while I wait for the next background check.'
                  : blocked.length
                    ? 'Something needs your attention.'
                    : waiting.length
                      ? 'I have work in progress.'
                      : results.length
                        ? 'Your verified files are ready.'
                        : focus
                          ? 'I’m following your priorities.'
                          : 'What should I keep working on?'}
          </p>
        </div>
        <div className="hidden sm:block">
          <PulseSignal live={live} />
        </div>
      </header>
      {local && (
        <section className="space-y-3">
          <div className="flex items-center justify-between gap-2">
            <h2 className="flex items-center gap-2 text-sm font-semibold">
              <Sparkles size={16} />
              Ongoing focus
            </h2>
            {!edit && (
              <Button
                disabled={busy || !enabled}
                onClick={() => {
                  setText(focus?.text || '')
                  setEdit(true)
                }}
                size="sm"
                variant="ghost"
              >
                {focus ? 'Edit focus' : 'Set focus'}
                <ChevronRight size={14} />
              </Button>
            )}
          </div>
          {edit ? (
            <div className="space-y-2">
              <textarea
                aria-label="Ongoing focus"
                autoFocus
                className={input}
                maxLength={500}
                onChange={e => setText(e.target.value)}
                placeholder="Help me launch the Mac beta. Keep track of blockers and ask me about decisions in Hinglish."
                rows={3}
                value={text}
              />
              <p className={hint}>
                Use my active global preferences, goals, constraints, upcoming reminders, job failures and verified
                results with your gateway model, including filenames and a sample open task from automated notes. Check
                in when context changes. Only approved file actions can run.
              </p>
              <div className="flex flex-wrap items-center gap-2">
                <span className={hint}>{model}</span>
                <Button onClick={() => setEdit(false)} size="sm" variant="ghost">
                  Cancel
                </Button>
                <Button
                  disabled={busy || !enabled || !text.trim()}
                  onClick={() => void submit('follow', model, text)}
                  size="sm"
                >
                  Follow this focus
                </Button>
              </div>
              {focus && (
                <Button disabled={busy} onClick={() => void submit('stop_following')} size="sm" variant="outline">
                  Remove focus and check-ins
                </Button>
              )}
            </div>
          ) : focus ? (
            <>
              <p className="whitespace-pre-wrap break-words text-base leading-6">{focus.text}</p>
              <p className={hint}>
                {model} · Gateway
                {focus.priority && care?.kinds.includes(focus.priority)
                  ? ' · First priority: ' + labels[focus.priority]
                  : ''}
              </p>
            </>
          ) : (
            <p className={hint}>
              Give me a goal once. I’ll check for changes, bring up decisions and use your feedback next time.
            </p>
          )}
          {focus && !edit && !care?.issue && (
            <div className="space-y-3 rounded-2xl bg-(--ui-bg-quaternary) p-4">
              <div className="flex items-center gap-2 text-sm font-medium">
                <MessageCircle size={16} />
                PULSE<span className={hint}>{time(latest?.created)}</span>
              </div>
              {results[0] && (
                <button
                  className="flex w-full items-center gap-2 rounded-lg bg-(--ui-bg-primary) px-3 py-2 text-left text-xs"
                  onClick={() => open('Projects')}
                >
                  <Check className="shrink-0 text-emerald-600" size={15} />
                  <span className="min-w-0 flex-1 truncate">
                    {results[0].source} · {results[0].evidence}
                  </span>
                  <ChevronRight size={14} />
                </button>
              )}
              {messages.length > 1 && (
                <details className={hint}>
                  <summary className="cursor-pointer">Earlier check-ins</summary>
                  {messages
                    .slice(1)
                    .reverse()
                    .map(m => (
                      <div className="mt-3 whitespace-pre-wrap break-words" key={m.id}>
                        {m.reply && <p>You · {m.reply}</p>}
                        <p>PULSE · {m.output || m.reason}</p>
                      </div>
                    ))}
                </details>
              )}
              {latest?.reply && <p className={'break-words ' + hint}>You · {latest.reply}</p>}
              <p className="select-text whitespace-pre-wrap break-words text-sm leading-6">
                {latest?.output ||
                  latest?.reason ||
                  (latest?.status === 'working' ? 'Preparing a reply…' : 'Waiting for review.')}
              </p>
              {latest?.status === 'blocked' && (
                <Button
                  disabled={busy || !enabled}
                  onClick={() => void submit('retry', latest.id)}
                  size="sm"
                  variant="outline"
                >
                  Retry check-in
                </Button>
              )}
              {latest?.output && !latest.answered && (
                <>
                  {latest.status === 'review' && (
                    <div className="flex items-center gap-2">
                      <Button
                        disabled={busy || !enabled}
                        onClick={() => void submit('useful', latest.id)}
                        size="sm"
                        variant="ghost"
                      >
                        <Check size={14} />
                        Helpful
                      </Button>
                      <Button
                        disabled={busy || !enabled}
                        onClick={() => void submit('missed', latest.id)}
                        size="sm"
                        variant="ghost"
                      >
                        Change approach
                      </Button>
                    </div>
                  )}
                  <textarea
                    aria-label="Reply to PULSE"
                    className={input}
                    maxLength={500}
                    onChange={e => setReply(e.target.value)}
                    placeholder="Reply or correct me…"
                    rows={2}
                    value={reply}
                  />
                  <div className="flex items-center justify-between gap-2">
                    <label className={'flex items-center gap-2 ' + hint}>
                      <input checked={remember} onChange={e => setRemember(e.target.checked)} type="checkbox" />
                      Remember as a preference in Brain
                    </label>
                    <Button
                      disabled={!enabled || busy || !reply.trim()}
                      onClick={() => void submit(remember ? 'remember_reply' : 'focus_reply', latest.id, reply)}
                      size="sm"
                    >
                      <Send size={14} />
                      Reply
                    </Button>
                  </div>
                </>
              )}
              {focus.reply && <p className={hint}>Your reply is queued.</p>}
            </div>
          )}
        </section>
      )}
      <section className="space-y-2">
        <div className="flex items-center justify-between">
          <h2 className="text-sm font-semibold">Project activity</h2>
          <Button onClick={() => open('Projects')} size="sm" variant="ghost">
            {folder ? 'Manage work' : 'Choose a project'}
            <ArrowUpRight size={14} />
          </Button>
        </div>
        {care && (
          <p className={hint}>
            {care.issue ? 'Choose another project folder to resume.' : care.reason} · {time(care.checked)}
          </p>
        )}
        {!care && !items.length && <p className={hint}>Choose what I can handle automatically when files change.</p>}
        {[...blocked, ...waiting, ...results].slice(0, 4).map(i => (
          <div className="flex items-center gap-3 border-t border-(--ui-stroke-tertiary) py-3" key={i.id}>
            <span className="min-w-0 flex-1">
              <span className="block truncate text-sm font-medium">{i.source}</span>
              <span className={'block break-words ' + hint}>
                {i.verified && ['verified', 'watching'].includes(i.status) ? i.evidence : i.reason}
              </span>
            </span>
            {local &&
            folder &&
            i.output &&
            i.verified &&
            ['verified', 'watching'].includes(i.status) &&
            /^PULSE-[a-f0-9]+-[a-f0-9]+\.(txt|json|csv|py)$/.test(i.output) ? (
              <Button
                onClick={async () => {
                  try {
                    setRevealError(!(await pulseRuntime().reveal(i.id)))
                  } catch {
                    setRevealError(true)
                  }
                }}
                size="sm"
                variant="outline"
              >
                <FolderOpen size={14} />
                Show in Finder
              </Button>
            ) : (
              <span className={hint}>{i.status}</span>
            )}
          </div>
        ))}
        {revealError && <p className={hint}>Could not reveal this result. Check the project folder.</p>}
      </section>
      {local && (
        <label className={'flex items-center gap-2 ' + hint}>
          <input
            checked={!!alerts}
            disabled={busy}
            onChange={() => void submit(alerts ? 'alerts_off' : 'alerts_on')}
            type="checkbox"
          />
          Notify me about new check-ins and results while Desktop is running
        </label>
      )}
    </div>
  )
}

export function FolderCare({
  care,
  folder,
  enabled,
  busy,
  send
}: {
  care?: Care
  folder: string
  enabled: boolean
  busy: boolean
  send: SendAction
}) {
  const [choices, setChoices] = useState<string[]>([])

  return (
    <section className="space-y-3 border-t border-(--ui-stroke-tertiary) py-5">
      <h2 className="font-semibold">Automatic work</h2>
      {care ? (
        <>
          <p className="text-sm">{care.reason}</p>
          <p className={hint}>
            {care.tree && (
              <>
                {care.overview || 'Includes subfolders'}
                <br />
              </>
            )}
            {care.kinds.map(k => labels[k]).join(' · ')}
            <br />
            Last check {time(care.checked)} · {care.eligible || 0} eligible files
          </p>
          <Button
            disabled={busy}
            onClick={() => void send('stop_care').catch(() => undefined)}
            size="sm"
            variant="outline"
          >
            Stop automatic work
          </Button>
        </>
      ) : (
        <>
          <p className={hint}>
            Read existing and future matching files directly in this folder. Skip subfolders, hidden files and links.
            Save new PULSE- copies when work is needed. Originals stay intact. Up to 12 automatic jobs per day and 20
            objectives shown. Older automatic results leave this list when it fills. Files stay on disk.
          </p>
          <div className="grid gap-3 sm:grid-cols-2">
            {Object.entries(labels)
              .filter(([k]) => !['examples', 'function'].includes(k))
              .map(([k, label]) => (
                <label className="flex items-center gap-2 text-sm" key={k}>
                  <input
                    checked={choices.includes(k)}
                    onChange={() => setChoices(choices.includes(k) ? choices.filter(v => v !== k) : [...choices, k])}
                    type="checkbox"
                  />
                  {label}
                </label>
              ))}
          </div>
          <Button
            disabled={busy || !enabled || !choices.length}
            onClick={() =>
              void send('care', folder, JSON.stringify(choices))
                .then(() => setChoices([]))
                .catch(() => undefined)
            }
            size="sm"
          >
            Start automatic work
          </Button>
        </>
      )}
    </section>
  )
}
