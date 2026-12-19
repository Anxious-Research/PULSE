import { useStore } from '@nanostores/react'
import { useState } from 'react'
import { ArrowUpRight, Check, FolderOpen, Pause, Play } from 'lucide-react'
import { useNavigate } from 'react-router'
import { Button } from '@/components/ui/button'
import { LIFE_ROUTE } from '@/app/routes'
import { $activeProjectId, $projectTree, projectRootCwd, pickProjectFolder } from '@/store/projects'
import type { Life } from './index'

import { Orb } from './orb'

type Action = (body: Record<string, string>) => Promise<unknown>

export function ProjectAccess({ act, busy, path }: { act: Action; busy: boolean; path?: string }) {
  const active = useStore($activeProjectId)
  const projects = useStore($projectTree)
  const [folder, setFolder] = useState('')
  const [failed, setFailed] = useState(false)
  async function choose() {
    setFailed(false)
    try {
      setFolder(path || projectRootCwd(projects.find(p => p.id === active)) || (await pickProjectFolder()) || '')
    } catch {
      setFailed(true)
    }
  }
  return (
    <div className="mx-auto max-w-md text-center">
      {folder ? (
        <>
          <p className="break-all text-sm font-medium">{folder}</p>
          <p className="my-2 text-xs leading-relaxed text-muted-foreground">
            I’ll check Markdown, Python, CSV and JSON in this folder and subfolders as files change. I can extract
            tasks, clean data, fix syntax and build text helpers from tests. I’ll use your selected gateway model and
            save separate results.
          </p>
          <Button size="sm" variant="ghost" disabled={busy} onClick={() => setFolder('')}>
            Cancel
          </Button>
          <Button
            size="sm"
            disabled={busy}
            onClick={async () => {
              setFailed(false)
              try {
                await act({ action: 'workspace', id: folder })
                setFolder('')
              } catch {
                setFailed(true)
              }
            }}
          >
            Work on this project
          </Button>
        </>
      ) : (
        <Button size="sm" variant="outline" disabled={busy} onClick={() => void choose()}>
          <FolderOpen size={14} />
          Choose a project
        </Button>
      )}
      {failed && <p role="alert">I couldn’t confirm access. Check the selected folder.</p>}
    </div>
  )
}

export function Home({ data, act, busy }: { data: Life; act: Action; busy: boolean }) {
  const navigate = useNavigate()
  const [error, setError] = useState('')
  const [app, setApp] = useState('')
  const { work, home, heartbeat } = data
  const project = work.project?.path
  const paused = !data.enabled || heartbeat?.status === 'Stopped'
  const hour = new Date().getHours()
  const result = work.objectives?.find(i => i.id === home?.result)
  const working =
    work.items.some(i => i.status === 'working') ||
    ['Thinking', 'Observing', 'Acting'].includes(work.desktop?.phase ?? '')
  return (
    <section
      data-slot="aui_intro"
      aria-label="PULSE home"
      className="mx-auto flex w-full max-w-xl flex-col items-center gap-3 px-4 py-4 text-center"
    >
      <Orb busy={working || heartbeat?.status === 'Verifying'} paused={paused} />
      <div className="flex items-center gap-1 text-xs text-muted-foreground">
        <button
          className="flex items-center gap-2 hover:text-foreground"
          aria-label="View activity"
          onClick={() => navigate(LIFE_ROUTE)}
        >
          <span className="font-medium tracking-[0.18em] text-foreground">PULSE</span> ·{' '}
          {paused ? 'Paused' : working ? 'Working' : heartbeat?.fresh ? heartbeat.status : 'On this Mac'}
        </button>
        <button
          aria-label={paused ? 'Resume' : 'Pause background work'}
          disabled={busy || heartbeat?.status === 'Stopped'}
          className="p-1 hover:text-foreground"
          onClick={() =>
            void act({ action: paused ? 'enable' : 'pause' }).catch(() => setError('Could not confirm the change.'))
          }
        >
          {paused ? <Play size={12} /> : <Pause size={12} />}
        </button>
      </div>
      <h1 className="text-3xl font-semibold tracking-tight">
        {hour < 12 ? 'Good morning.' : hour < 18 ? 'Good afternoon.' : 'Good evening.'}
      </h1>
      <p
        className="max-h-32 max-w-md overflow-y-auto whitespace-pre-line break-words text-base leading-relaxed text-muted-foreground"
        aria-live="polite"
      >
        {paused
          ? 'Background work is paused. You can still chat with me.'
          : home?.message || 'What can I help with today?'}
      </p>
      {!paused && work.route && !!home?.apps?.length && (
        <div className="flex flex-wrap items-center justify-center gap-2 text-xs text-muted-foreground">
          {work.desktop ? (
            <>
              <span>
                {work.desktop.app} · {work.desktop.phase}
              </span>
              {work.desktop.result && /\/finding-[a-f0-9]{64}\.txt$/.test(work.desktop.result) && (
                <Button
                  size="sm"
                  variant="ghost"
                  onClick={() => void window.pulseDesktop?.revealPath?.(work.desktop!.result!)}
                >
                  Show finding
                </Button>
              )}
              <Button size="sm" variant="outline" disabled={busy} onClick={() => void act({ action: 'desktop_stop' })}>
                Stop computer use
              </Button>
            </>
          ) : (
            <>
              <select
                className="rounded-md border bg-background p-2"
                aria-label="App for background work"
                value={app}
                onChange={event => setApp(event.target.value)}
              >
                <option value="">Choose a Mac app</option>
                {home.apps.map(name => (
                  <option key={name} value={name}>
                    {name}
                  </option>
                ))}
              </select>
              {app && (
                <>
                  <Button size="sm" disabled={busy} onClick={() => void act({ action: 'desktop_grant', value: app })}>
                    Allow background work
                  </Button>
                  <span className="basis-full">
                    Read visible controls, navigate and save findings locally until stopped. Other inputs require your
                    review.
                  </span>
                </>
              )}
            </>
          )}
        </div>
      )}
      {!paused && !work.care && <ProjectAccess act={act} busy={busy} path={project} />}
      {!paused && result?.output && project && /^PULSE-[a-f0-9]+-[a-f0-9]+\.(txt|json|csv|py)$/.test(result.output) && (
        <Button
          size="sm"
          variant="outline"
          onClick={async () => {
            if (!(await window.pulseDesktop?.revealPath?.(project + '/' + result.output)))
              setError('I couldn’t reveal this result.')
          }}
        >
          <Check size={14} /> Show verified result <ArrowUpRight size={13} />
        </Button>
      )}
      {error && (
        <p role="alert" className="text-sm">
          {error}
        </p>
      )}
    </section>
  )
}
