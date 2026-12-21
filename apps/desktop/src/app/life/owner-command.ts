import { ambientOwnerConnectionId, type ResolvedOwner, resolveOwnerNow } from '@/api/client'

import { pulseRuntime } from './runtime'

// Match only whole utterances. Never interpret a model response as owner consent.
export async function ownerCommand(text: string, owner: ResolvedOwner): Promise<string | null> {
  const current = () => {
    const active = resolveOwnerNow()

    return owner.profile === active.profile && owner.connectionId === active.connectionId
  }

  const phrase = text
    .toLowerCase()
    .trim()
    .replace(/[.!?।]+$/, '')
    .replace(/^(?:hey )?pulse[, ]+/, '')

  if (!current() || ambientOwnerConnectionId() !== 'local') {return null}
  const workspace = /^(?:open workspace|show workspace|workspace kholo|workspace dikhao)$/.test(phrase)

  if (workspace || /^(?:back to chat|open companion|chat par wapas|companion kholo)$/.test(phrase)) {
    const { $interfaceMode, setInterfaceMode } = await import('@/store/interface-mode')

    if (!current()) {return ''}
    const mode = workspace ? 'advanced' : 'simple'

    if ($interfaceMode.get() !== mode) {setInterfaceMode(mode)}
    window.pulseDesktop?.voiceShortcut?.reveal()

    return workspace ? 'Workspace open.' : 'Back in Companion.'
  }

  if (/^(show pulse|open pulse|pulse kholo|show (?:the |my )?chat)$/.test(phrase)) {
    window.pulseDesktop?.voiceShortcut?.reveal()

    return 'Here I am.'
  }

  const action =
    /^(?:show|reveal) (?:me )?(?:my |the )?(?:last |latest )?(?:result|output|finding)$|^(?:latest |last )?(?:result|output) dikhao$/.test(
      phrase
    )
      ? 'latest_result'
      : /^(?:please )?(?:(?:pause|stop) (?:all )?background work|background (?:ka )?(?:kaam|work) (?:rok do|band karo))$/.test(
            phrase
          )
        ? 'pause'
        : /^(resume background work|background work shuru karo|background kaam chalu karo)$/.test(phrase)
          ? 'enable'
          : /^(stop computer use|computer use band karo)$/.test(phrase)
            ? 'desktop_stop'
            : /^(?:what are you doing|kya kar rahe ho|what are you working on)$/.test(phrase)
              ? 'status'
              : null

  if (!action) {return null}

  try {
    const runtime = pulseRuntime(owner)

    if (action === 'status') {
      const reply = await runtime.presence()

      if (!current()) {return ''}

      if (!reply.enabled || reply.paused) {return 'Background work is paused.'}

      if (reply.notice) {return reply.notice.text}

      return reply.heartbeat?.fresh
        ? 'Background status. ' + reply.heartbeat.status
        : 'I cannot confirm the background worker is running.'
    }

    if (action === 'latest_result') {
      return (await runtime.reveal())
        ? 'I highlighted the result in Finder.'
        : 'I could not find a verified result to show.'
    }

    const reply = await runtime.command({ action })

    if (!current()) {return ''}

    if (!reply.ok) {return 'I could not confirm that change.'}

    if (action === 'enable') {return 'Background work resumed.'}

    return action === 'pause' ? 'Background work paused.' : 'Background computer use stopped.'
  } catch {
    return 'I could not reach the background worker.'
  }
}
