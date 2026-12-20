import { useStore } from '@nanostores/react'
import { useNavigate } from 'react-router'
import { SETTINGS_ROUTE } from '@/app/routes'
import { useState } from 'react'
import { useMutation } from '@tanstack/react-query'
import { $apiRequestScope } from '@/api/client'
import { setToolsetEnabled } from '@/api/toolsets'
import { Button } from '@/components/ui/button'
import { useToolsetsQuery } from '@/app/capabilities/toolsets/toolsets-data'
import { ComputerUsePanel } from '@/app/settings/computer-use-panel'
import { ToolsetConfigPanel } from '@/app/settings/toolset-config-panel'
import { $wakeWord, toggleWakeWord } from '@/store/wake-word'
import { MinimizeToTraySetting } from '@/app/settings/minimize-to-tray-setting'

export function VoiceAccess({ close }: { close: () => void }) {
  const navigate = useNavigate()
  const configure = () => {
    close()
    navigate(SETTINGS_ROUTE + '?tab=config:voice&page=transcription')
  }
  const wake = useStore($wakeWord)
  const setup = /speech.to.text|transcription|\bstt\b/i.test(wake.notice)
  return (
    <div className="space-y-3">
      <div className="flex items-center justify-between gap-4">
        <div>
          <strong>Hands-free voice</strong>
          <p className="text-xs text-muted-foreground">
            {wake.listening
              ? 'Listening for “' + (wake.phrase || 'Hey PULSE') + '”.'
              : 'Listen for a wake phrase while PULSE runs in the background.'}
          </p>
        </div>
        <Button
          variant="outline"
          size="sm"
          disabled={wake.pending}
          onClick={() => (setup && !wake.enabled ? configure() : void toggleWakeWord())}
        >
          {wake.listening || wake.enabled ? 'Turn off' : setup ? 'Set up voice' : 'Enable'}
        </Button>
      </div>
      {wake.notice && (
        <p role="status" className="text-xs">
          {setup ? 'Choose a speech recognition provider to start using voice.' : wake.notice}
        </p>
      )}
      {(!setup || wake.enabled) && (
        <button className="text-xs underline underline-offset-4" onClick={configure}>
          Speech recognition settings
        </button>
      )}
      <MinimizeToTraySetting compact />
      <p className="text-xs text-muted-foreground">
        Try “What are you working on?”, “Show my latest result” or “Pause background work”. Say “stop” to end voice
        chat.
      </p>
    </div>
  )
}

export function ComputerAccess() {
  const scope = useStore($apiRequestScope)
  const tools = useToolsetsQuery(scope)
  const tool = tools.data?.find(row => row.name === 'computer_use')
  const [setup, setSetup] = useState(false)
  const toggle = useMutation({
    mutationFn: async (enabled: boolean) => {
      const result = await setToolsetEnabled('computer_use', enabled, scope)
      if (!result.ok || result.enabled !== enabled) throw new Error('Tool unavailable')
    },
    onSuccess: () => tools.refetch()
  })
  return (
    <div className="space-y-3">
      <div className="flex items-center justify-between gap-3">
        <div>
          <strong>Use this Mac in chat</strong>
          <p className="text-xs text-muted-foreground">
            Allow the chat model to use apps by voice or text. Your approval rules still apply.
          </p>
        </div>
        {tool && (
          <Button variant="outline" size="sm" disabled={toggle.isPending} onClick={() => toggle.mutate(!tool.enabled)}>
            {tool.enabled ? 'Turn off' : 'Enable'}
          </Button>
        )}
      </div>
      {toggle.isError || tools.isError || (!tools.isPending && !tool) ? (
        <p role="alert">Computer Use is unavailable on this gateway. Check its tool settings.</p>
      ) : null}
      {toggle.isSuccess && tool?.enabled && <p className="text-xs">Start a new chat to use the updated tools.</p>}
      <ComputerUsePanel onConfiguredChange={() => void tools.refetch()} />
      <button className="text-xs underline underline-offset-4" onClick={() => setSetup(!setup)}>
        {setup ? 'Close driver setup' : 'Install or update the Mac driver'}
      </button>
      {setup && (
        <ToolsetConfigPanel toolset="computer_use" profile={scope} onConfiguredChange={() => void tools.refetch()} />
      )}
    </div>
  )
}
