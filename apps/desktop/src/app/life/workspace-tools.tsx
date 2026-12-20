import { Files, SquareTerminal, GitCompare } from 'lucide-react'
import { setTerminalTakeover } from '@/app/right-sidebar/store'
import { toggleTerminalPane } from '@/app/right-sidebar/terminal/reveal-focus'
import { setFileBrowserOpen } from '@/store/layout'
import { toggleReview } from '@/store/review'

const tools = [
  {
    label: 'Files',
    icon: Files,
    run: () => {
      setFileBrowserOpen(true)
      setTerminalTakeover(false)
    }
  },
  { label: 'Terminal', icon: SquareTerminal, run: () => toggleTerminalPane() },
  { label: 'Changes', icon: GitCompare, run: () => toggleReview() }
]

export function WorkspaceTools() {
  return (
    <div role="group" aria-label="Workspace tools" className="flex flex-wrap justify-center gap-2">
      {tools.map(({ label, icon: Icon, run }) => (
        <button
          key={label}
          type="button"
          onClick={run}
          className="flex items-center gap-2 rounded-xl border border-foreground/10 bg-background px-4 py-3 text-sm font-medium shadow-sm hover:bg-foreground/5"
        >
          <Icon size={16} className="text-muted-foreground" />
          {label}
        </button>
      ))}
    </div>
  )
}
