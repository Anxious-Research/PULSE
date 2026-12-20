import { useStore } from '@nanostores/react'
import { useState } from 'react'
import { ArrowUpRight, Check, FolderOpen, Pause, Play } from 'lucide-react'
import { useNavigate } from 'react-router'
import { Button } from '@/components/ui/button'
import { useI18n } from '@/i18n'
import { LIFE_ROUTE } from '@/app/routes'
import { $activeProjectId, $projectTree, projectRootCwd, pickProjectFolder } from '@/store/projects'
import type { Life } from './index'

import { Orb } from './orb'

type Action = (body: Record<string, string>) => Promise<unknown>

export function ProjectAccess({ act, busy, path }: { act: Action; busy: boolean; path?: string }) {
  const { t } = useI18n()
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
          <p className="my-2 text-xs leading-relaxed text-muted-foreground">{t.life.projectAccessDesc}</p>
          <Button size="sm" variant="ghost" disabled={busy} onClick={() => setFolder('')}>
            {t.life.cancel}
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
            {t.life.workOnProject}
          </Button>
        </>
      ) : (
        <Button size="sm" variant="outline" disabled={busy} onClick={() => void choose()}>
          <FolderOpen size={14} />
          {t.life.chooseProject}
        </Button>
      )}
      {failed && <p role="alert">{t.life.projectAccessError}</p>}
    </div>
  )
}

export function Home({ data, act, busy }: { data: Life; act: Action; busy: boolean }) {
  const { t } = useI18n()
  const navigate = useNavigate()
  const [error, setError] = useState('')
  const [app, setApp] = useState('')
  const { work, home, heartbeat } = data
  const project = work.project?.path
  const paused = !data.enabled || heartbeat?.status === 'Stopped'
  const hour = new Date().getHours()
  const greeting = hour < 12 ? t.life.greetingMorning : hour < 18 ? t.life.greetingAfternoon : t.life.greetingEvening
  const result = work.objectives?.find(i => i.id === home?.result)
  const working =
    work.items.some(i => i.status === 'working') ||
    ['Thinking', 'Observing', 'Acting'].includes(work.desktop?.phase ?? '')
  return (
    <section
      data-slot="aui_intro"
      aria-label={t.life.homeLabel}
      className="mx-auto flex w-full max-w-xl flex-col items-center gap-3 px-4 py-4 text-center"
    >
      <Orb busy={working || heartbeat?.status === 'Verifying'} paused={paused} />
      <div className="flex items-center gap-1 text-xs text-muted-foreground">
        <button
          className="flex items-center gap-2 hover:text-foreground"
          aria-label={t.life.viewActivity}
          onClick={() => navigate(LIFE_ROUTE)}
        >
          <span className="font-medium tracking-[0.18em] text-foreground">PULSE</span> ·{' '}
          {paused ? t.life.statusPaused : working ? t.life.statusWorking : heartbeat?.fresh ? heartbeat.status : t.life.onThisMac}
        </button>
        <button
          aria-label={paused ? t.life.resumeBackground : t.life.pauseBackground}
          disabled={busy || heartbeat?.status === 'Stopped'}
          className="p-1 hover:text-foreground"
          onClick={() =>
            void act({ action: paused ? 'enable' : 'pause' }).catch(() => setError(t.life.changeFailed))
          }
        >
          {paused ? <Play size={12} /> : <Pause size={12} />}
        </button>
      </div>
      <h1 className="text-3xl font-semibold tracking-tight">{greeting}.</h1>
      <p
        className="max-h-32 max-w-md overflow-y-auto whitespace-pre-line break-words text-base leading-relaxed text-muted-foreground"
        aria-live="polite"
      >
        {paused ? t.life.homePaused : home?.message || t.life.homeQuestion}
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
                  {t.life.showFinding}
                </Button>
              )}
              <Button size="sm" variant="outline" disabled={busy} onClick={() => void act({ action: 'desktop_stop' })}>
                {t.life.stopComputerUse}
              </Button>
            </>
          ) : (
            <>
              <select
                className="rounded-md border bg-background p-2"
                aria-label={t.life.appForBackground}
                value={app}
                onChange={event => setApp(event.target.value)}
              >
                <option value="">{t.life.chooseMacApp}</option>
                {home.apps.map(name => (
                  <option key={name} value={name}>
                    {name}
                  </option>
                ))}
              </select>
              {app && (
                <>
                  <Button size="sm" disabled={busy} onClick={() => void act({ action: 'desktop_grant', value: app })}>
                    {t.life.allowBackground}
                  </Button>
                  <span className="basis-full">{t.life.appGrantDesc}</span>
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
              setError(t.life.revealFailed)
          }}
        >
          <Check size={14} /> {t.life.showVerifiedResult} <ArrowUpRight size={13} />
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
