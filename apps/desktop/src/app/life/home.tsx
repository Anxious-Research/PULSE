import { useStore } from '@nanostores/react'
import { useEffect, useState, type ReactNode } from 'react'
import { ArrowUpRight, Check, FolderOpen, Pause, Play, SlidersHorizontal } from 'lucide-react'
import { useNavigate } from 'react-router'
import { Button } from '@/components/ui/button'
import { LIFE_ROUTE } from '@/app/routes'
import { Dialog, DialogContent, DialogTitle, DialogDescription } from '@/components/ui/dialog'
import { pickProjectFolder } from '@/store/projects'
import type { Life } from './index'

import { requestVoiceToggle } from '@/app/chat/composer/focus'
import { $mainVoicePhase } from './voice-state'
import { ComputerAccess, VoiceAccess } from './access'
import { $interfaceMode } from '@/store/interface-mode'
import { WorkspaceTools } from './workspace-tools'
import { activityLabel } from './continuity'
import { PulseMark } from './pulse-mark'
import { pulseRuntime } from './runtime'

type Action = (body: Record<string, string>) => Promise<unknown>

export function ProjectAccess({
  act,
  busy,
  path,
  replacing,
  done
}: {
  act: Action
  busy: boolean
  path?: string
  replacing?: string
  done?: () => void
}) {
  const [folder, setFolder] = useState('')
  const [failed, setFailed] = useState(false)
  async function choose() {
    setFailed(false)
    try {
      setFolder(path || (await pickProjectFolder()) || '')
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
            I’ll check Markdown, Python, CSV and JSON files here and in subfolders. I’ll save changes as separate files.
            Your background model may receive project summaries and task excerpts.
            {replacing &&
              ' This stops work on the previous folder and clears its task list. Existing files stay in place.'}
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
                await act(
                  replacing
                    ? { action: 'replace_workspace', id: replacing, value: folder }
                    : { action: 'workspace', id: folder }
                )
                done?.()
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
          {replacing ? 'Choose another folder' : 'Choose a project'}
        </Button>
      )}
      {failed && <p role="alert">Choose a readable project folder, not your Mac home directory.</p>}
    </div>
  )
}

export function Home({ data, act, busy, gateway }: { data: Life; act: Action; busy: boolean; gateway?: ReactNode }) {
  const navigate = useNavigate()
  const [error, setError] = useState('')
  const [app, setApp] = useState('')
  const [panel, setPanel] = useState<'Voice' | 'Apps' | 'Work' | null>(null)
  const [shortcut, setShortcut] = useState(false)
  const phase = useStore($mainVoicePhase)
  const workspace = useStore($interfaceMode) === 'advanced'
  const talking = phase !== 'off'
  useEffect(() => {
    void window.pulseDesktop?.voiceShortcut
      ?.available()
      .then(setShortcut)
      .catch(() => undefined)
  }, [])
  const { work, home, heartbeat, notice } = data
  const project = work.project?.path
  const paused = !!data.paused || !data.enabled
  const needsModel = heartbeat?.status === 'Choose a model'
  const repair = notice?.kind !== 'approval' && work.care?.issue ? work.care.id : undefined
  async function updateApp(body: Record<string, string>) {
    setError('')
    try {
      await act(body)
    } catch {
      setError('I couldn’t change app access. Check the selected model and Mac permissions.')
    }
  }
  const hour = new Date().getHours()
  const result = work.objectives?.find(i => i.id === home?.result)
  const working = !!data.working
  const headline =
    notice?.kind === 'verified'
      ? 'Your result is ready.'
      : notice?.kind === 'project'
        ? 'Which project?'
        : notice?.kind === 'approval'
          ? 'One decision for you.'
          : notice?.kind === 'repair'
            ? 'I need another folder.'
            : notice?.kind === 'blocked'
              ? 'I need your help.'
              : notice?.kind === 'message'
                ? 'A quick check-in.'
                : ''
  const section = notice?.section
  return (
    <section
      data-slot="aui_intro"
      data-companion={!workspace ? '' : undefined}
      aria-label="PULSE home"
      className="pulse-home mx-auto flex w-full max-w-xl flex-col items-center gap-3 px-5 py-5 text-center"
    >
      {workspace && !talking ? (
        <WorkspaceTools />
      ) : (
        <button
          type="button"
          className="pulse-talk rounded-full focus-visible:outline-2 focus-visible:outline-offset-4"
          title={talking ? 'End voice chat' : shortcut ? 'Talk to PULSE · ⌃⌥P' : 'Talk to PULSE'}
          aria-label={talking ? 'End voice chat' : 'Talk to PULSE'}
          onClick={() => requestVoiceToggle('main')}
        >
          <PulseMark
            busy={working || phase === 'thinking' || phase === 'speaking' || heartbeat?.status === 'Verifying'}
            paused={paused && !talking}
            listening={phase === 'listening'}
          />
          {!workspace && !talking && <span className="pulse-voice-hint">Tap to talk</span>}
        </button>
      )}
      {(workspace || working || paused || heartbeat?.status === 'Stopped') && !talking && (
        <div className="flex items-center gap-1 text-xs text-muted-foreground">
          <button
            className="flex items-center gap-2 hover:text-foreground"
            aria-label="View activity"
            onClick={() => navigate(LIFE_ROUTE)}
          >
            <span className="font-medium tracking-[0.18em] text-foreground">PULSE</span> ·{' '}
            {activityLabel(heartbeat?.status)}
          </button>
          <button
            aria-label={paused ? 'Resume' : 'Pause background work'}
            disabled={busy || heartbeat?.status === 'Stopped'}
            title={paused ? 'Resume background work' : 'Pause background work'}
            className="grid size-7 place-items-center rounded-full hover:bg-foreground/5 hover:text-foreground"
            onClick={() =>
              void act({ action: paused ? 'enable' : 'pause' }).catch(() => setError('Could not confirm the change.'))
            }
          >
            {paused ? <Play size={12} /> : <Pause size={12} />}
          </button>
        </div>
      )}
      <h1 className="text-[clamp(1.6rem,3vw,2.15rem)] leading-tight font-medium tracking-tight">
        {talking
          ? (
              {
                idle: 'Getting ready…',
                listening: 'I’m listening.',
                speaking: 'Speaking',
                thinking: 'Thinking…',
                transcribing: 'One moment…'
              } as const
            )[phase]
          : headline ||
            (workspace
              ? 'What are we working on?'
              : hour < 12
                ? 'Good morning.'
                : hour < 18
                  ? 'Good afternoon.'
                  : 'Good evening.')}
      </h1>
      <p className="max-w-sm text-balance break-words text-sm leading-relaxed text-muted-foreground" aria-live="polite">
        {talking
          ? 'Tap the circle to end voice chat.'
          : paused
            ? 'Background work is paused. You can still chat with me.'
            : notice && home?.message
              ? home.message
              : workspace
                ? 'Describe a task below or open a tool to get started.'
                : 'What’s on your mind?'}
      </p>
      {!paused && result?.output && project && /^PULSE-[a-f0-9]+-[a-f0-9]+\.(txt|json|csv|py)$/.test(result.output) && (
        <Button
          size="sm"
          variant="outline"
          onClick={async () => {
            if (!(await pulseRuntime().reveal(result.id))) setError('I couldn’t reveal this result.')
          }}
        >
          <Check size={14} /> Show verified result <ArrowUpRight size={13} />
        </Button>
      )}
      {!paused && notice?.folder && <ProjectAccess act={act} busy={busy} path={project} />}
      {!paused && (notice?.kind === 'blocked' || notice?.kind === 'message') && (
        <Button size="sm" onClick={() => navigate(LIFE_ROUTE, { state: { section } })}>
          {notice.kind === 'message' ? 'Review and reply' : 'Review project'}
        </Button>
      )}
      {repair && !paused && <ProjectAccess key={repair} act={act} busy={busy} replacing={repair} />}
      {work.desktop && !paused && !panel && (
        <button className="text-xs text-muted-foreground hover:text-foreground" onClick={() => setPanel('Apps')}>
          {work.desktop.app} · {work.desktop.phase} ›
        </button>
      )}
      {!talking && (
        <div className="flex flex-wrap items-center justify-center gap-1 text-muted-foreground">
          {workspace && !paused && !project && !notice && !talking && (
            <Button variant="ghost" className="rounded-full" size="sm" onClick={() => setPanel('Work')}>
              <FolderOpen size={14} /> Add background project
            </Button>
          )}
          <Button
            variant="ghost"
            className="rounded-full"
            size="sm"
            aria-label="PULSE settings"
            onClick={() => setPanel('Voice')}
          >
            <SlidersHorizontal size={14} /> {workspace ? 'Voice & access' : 'Voice settings'}
          </Button>
          {needsModel && !paused && (
            <Button variant="outline" size="sm" onClick={() => setPanel('Work')}>
              Set up background work
            </Button>
          )}
        </div>
      )}
      <Dialog
        open={!!panel}
        onOpenChange={open => {
          if (!open) setPanel(null)
        }}
      >
        <DialogContent className="max-w-md" bodyClassName="space-y-4 text-sm">
          <DialogTitle>
            {panel === 'Work' ? 'Background work' : panel === 'Apps' ? 'Mac access' : 'Voice & access'}
          </DialogTitle>
          <DialogDescription className="sr-only">
            Manage voice, app permissions and background projects.
          </DialogDescription>
          <div className="flex gap-1 rounded-xl bg-foreground/5 p-1">
            {(['Voice', 'Apps', 'Work'] as const).map(name => (
              <button
                key={name}
                className="flex-1 rounded-lg py-1.5 text-xs font-medium text-muted-foreground aria-pressed:bg-background aria-pressed:text-foreground aria-pressed:shadow-sm"
                aria-pressed={name === panel}
                onClick={() => setPanel(name)}
              >
                {name === 'Work' ? 'Background' : name}
              </button>
            ))}
          </div>
          {panel === 'Voice' && shortcut && (
            <p className="text-xs text-muted-foreground">
              Press <kbd>⌃ ⌥ P</kbd> from any app to start or end a voice chat.
            </p>
          )}
          {panel === 'Voice' && <VoiceAccess close={() => setPanel(null)} />}
          {panel === 'Apps' && error && <p role="alert">{error}</p>}
          {panel === 'Apps' && (
            <>
              <ComputerAccess />
              <div className="mt-4 border-t border-foreground/10 pt-3">
                <p className="mb-2 font-medium">Background app access</p>
                {!work.route && !work.desktop && (
                  <button className="underline" onClick={() => setPanel('Work')}>
                    Choose a model for background work
                  </button>
                )}
                {paused && <p className="text-xs">Resume background work to start using an app.</p>}
                {!paused && (work.route || work.desktop) && (!!home?.apps?.length || work.desktop) && (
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
                            onClick={() =>
                              void pulseRuntime()
                                .reveal('desktop')
                                .then(ok => {
                                  if (!ok) setError('That finding is no longer available.')
                                })
                            }
                          >
                            Show finding
                          </Button>
                        )}
                        <Button
                          size="sm"
                          variant="outline"
                          disabled={busy}
                          onClick={() => void updateApp({ action: 'desktop_stop' })}
                        >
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
                          {home?.apps?.map(name => (
                            <option key={name} value={name}>
                              {name}
                            </option>
                          ))}
                        </select>
                        {app && (
                          <>
                            <Button
                              size="sm"
                              disabled={busy}
                              onClick={() => void updateApp({ action: 'desktop_grant', value: app })}
                            >
                              Allow background work
                            </Button>
                            <span className="basis-full">
                              Read visible controls, navigate and save findings locally until stopped. Other inputs
                              require your review.
                            </span>
                          </>
                        )}
                      </>
                    )}
                  </div>
                )}
              </div>
            </>
          )}
          {panel === 'Work' && (
            <div className="space-y-3">
              <strong>Background model</strong>
              {gateway}
              {!paused && !work.care && (
                <ProjectAccess act={act} busy={busy} path={project} done={() => setPanel(null)} />
              )}
              {work.care && (
                <button
                  className="block underline"
                  onClick={() => {
                    setPanel(null)
                    navigate(LIFE_ROUTE, { state: { section: 'Projects' } })
                  }}
                >
                  Review project access
                </button>
              )}
            </div>
          )}
        </DialogContent>
      </Dialog>
      {error && (
        <p role="alert" className="text-sm">
          {error}
        </p>
      )}
    </section>
  )
}
