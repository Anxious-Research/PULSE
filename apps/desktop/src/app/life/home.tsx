import { useStore } from '@nanostores/react'
import { ArrowUpRight, Check, FolderOpen, Pause, Play, SlidersHorizontal } from 'lucide-react'
import { type ReactNode, useEffect, useState } from 'react'
import { useNavigate } from 'react-router'

import { requestVoiceToggle } from '@/app/chat/composer/focus'
import { LIFE_ROUTE } from '@/app/routes'
import { Button } from '@/components/ui/button'
import { Dialog, DialogContent, DialogDescription, DialogTitle } from '@/components/ui/dialog'
import { $interfaceMode } from '@/store/interface-mode'
import { pickProjectFolder } from '@/store/projects'

import { ComputerAccess, VoiceAccess } from './access'
import { activityLabel } from './continuity'
import { PulseMark } from './pulse-mark'
import { pulseRuntime } from './runtime'
import { $mainVoicePhase } from './voice-state'
import { WorkspaceTools } from './workspace-tools'

import type { Life } from './index'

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
          <Button disabled={busy} onClick={() => setFolder('')} size="sm" variant="ghost">
            Cancel
          </Button>
          <Button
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
            size="sm"
          >
            Work on this project
          </Button>
        </>
      ) : (
        <Button disabled={busy} onClick={() => void choose()} size="sm" variant="outline">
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
      aria-label="PULSE home"
      className="pulse-home mx-auto flex w-full max-w-xl flex-col items-center gap-3 px-5 py-5 text-center"
      data-companion={!workspace ? '' : undefined}
      data-slot="aui_intro"
    >
      {workspace && !talking ? (
        <WorkspaceTools />
      ) : (
        <button
          aria-label={talking ? 'End voice chat' : 'Talk to PULSE'}
          className="pulse-talk rounded-full focus-visible:outline-2 focus-visible:outline-offset-4"
          onClick={() => requestVoiceToggle('main')}
          title={talking ? 'End voice chat' : shortcut ? 'Talk to PULSE · ⌃⌥P' : 'Talk to PULSE'}
          type="button"
        >
          <PulseMark
            busy={working || phase === 'thinking' || phase === 'speaking' || heartbeat?.status === 'Verifying'}
            listening={phase === 'listening'}
            paused={paused && !talking}
          />
          {!workspace && !talking && <span className="pulse-voice-hint">Tap to talk</span>}
        </button>
      )}
      {(workspace || working || paused || heartbeat?.status === 'Stopped') && !talking && (
        <div className="flex items-center gap-1 text-xs text-muted-foreground">
          <button
            aria-label="View activity"
            className="flex items-center gap-2 hover:text-foreground"
            onClick={() => navigate(LIFE_ROUTE)}
          >
            <span className="font-medium tracking-[0.18em] text-foreground">PULSE</span> ·{' '}
            {activityLabel(heartbeat?.status)}
          </button>
          <button
            aria-label={paused ? 'Resume' : 'Pause background work'}
            className="grid size-7 place-items-center rounded-full hover:bg-foreground/5 hover:text-foreground"
            disabled={busy || heartbeat?.status === 'Stopped'}
            onClick={() =>
              void act({ action: paused ? 'enable' : 'pause' }).catch(() => setError('Could not confirm the change.'))
            }
            title={paused ? 'Resume background work' : 'Pause background work'}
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
      <p aria-live="polite" className="max-w-sm text-balance break-words text-sm leading-relaxed text-muted-foreground">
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
          onClick={async () => {
            if (!(await pulseRuntime().reveal(result.id))) {setError('I couldn’t reveal this result.')}
          }}
          size="sm"
          variant="outline"
        >
          <Check size={14} /> Show verified result <ArrowUpRight size={13} />
        </Button>
      )}
      {!paused && notice?.folder && <ProjectAccess act={act} busy={busy} path={project} />}
      {!paused && (notice?.kind === 'blocked' || notice?.kind === 'message') && (
        <Button onClick={() => navigate(LIFE_ROUTE, { state: { section } })} size="sm">
          {notice.kind === 'message' ? 'Review and reply' : 'Review project'}
        </Button>
      )}
      {repair && !paused && <ProjectAccess act={act} busy={busy} key={repair} replacing={repair} />}
      {work.desktop && !paused && !panel && (
        <button className="text-xs text-muted-foreground hover:text-foreground" onClick={() => setPanel('Apps')}>
          {work.desktop.app} · {work.desktop.phase} ›
        </button>
      )}
      {!talking && (
        <div className="flex flex-wrap items-center justify-center gap-1 text-muted-foreground">
          {workspace && !paused && !project && !notice && !talking && (
            <Button className="rounded-full" onClick={() => setPanel('Work')} size="sm" variant="ghost">
              <FolderOpen size={14} /> Add background project
            </Button>
          )}
          <Button
            aria-label="PULSE settings"
            className="rounded-full"
            onClick={() => setPanel('Voice')}
            size="sm"
            variant="ghost"
          >
            <SlidersHorizontal size={14} /> {workspace ? 'Voice & access' : 'Voice settings'}
          </Button>
          {needsModel && !paused && (
            <Button onClick={() => setPanel('Work')} size="sm" variant="outline">
              Set up background work
            </Button>
          )}
        </div>
      )}
      <Dialog
        onOpenChange={open => {
          if (!open) {setPanel(null)}
        }}
        open={!!panel}
      >
        <DialogContent bodyClassName="space-y-4 text-sm" className="max-w-md">
          <DialogTitle>
            {panel === 'Work' ? 'Background work' : panel === 'Apps' ? 'Mac access' : 'Voice & access'}
          </DialogTitle>
          <DialogDescription className="sr-only">
            Manage voice, app permissions and background projects.
          </DialogDescription>
          <div className="flex gap-1 rounded-xl bg-foreground/5 p-1">
            {(['Voice', 'Apps', 'Work'] as const).map(name => (
              <button
                aria-pressed={name === panel}
                className="flex-1 rounded-lg py-1.5 text-xs font-medium text-muted-foreground aria-pressed:bg-background aria-pressed:text-foreground aria-pressed:shadow-sm"
                key={name}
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
                            onClick={() =>
                              void pulseRuntime()
                                .reveal('desktop')
                                .then(ok => {
                                  if (!ok) {setError('That finding is no longer available.')}
                                })
                            }
                            size="sm"
                            variant="ghost"
                          >
                            Show finding
                          </Button>
                        )}
                        <Button
                          disabled={busy}
                          onClick={() => void updateApp({ action: 'desktop_stop' })}
                          size="sm"
                          variant="outline"
                        >
                          Stop computer use
                        </Button>
                      </>
                    ) : (
                      <>
                        <select
                          aria-label="App for background work"
                          className="rounded-md border bg-background p-2"
                          onChange={event => setApp(event.target.value)}
                          value={app}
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
                              disabled={busy}
                              onClick={() => void updateApp({ action: 'desktop_grant', value: app })}
                              size="sm"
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
                <ProjectAccess act={act} busy={busy} done={() => setPanel(null)} path={project} />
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
        <p className="text-sm" role="alert">
          {error}
        </p>
      )}
    </section>
  )
}
