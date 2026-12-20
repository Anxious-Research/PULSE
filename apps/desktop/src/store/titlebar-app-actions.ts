import { type Codec, persistentAtom } from '@/lib/persisted'

export type TitlebarAppActionsSide = 'left' | 'right'

const STORAGE_KEY = 'pulse.desktop.titlebarAppActions'

/** Right is the original titlebar: Settings / Layout / HUD stay off the tab strip. */
export const TITLEBAR_APP_ACTIONS_DEFAULT: TitlebarAppActionsSide = 'right'

const codec: Codec<TitlebarAppActionsSide> = {
  decode: raw => (raw === 'left' || raw === 'right' ? raw : TITLEBAR_APP_ACTIONS_DEFAULT),
  encode: value => value
}

export const $titlebarAppActionsSide = persistentAtom<TitlebarAppActionsSide>(
  STORAGE_KEY,
  TITLEBAR_APP_ACTIONS_DEFAULT,
  codec
)

export function setTitlebarAppActionsSide(side: TitlebarAppActionsSide) {
  $titlebarAppActionsSide.set(side)
}

/**
 * The fixed titlebar tools. ONE table: the buttons spread their entry to
 * render, the width reservation counts the same entries. Layout mode never
 * hides a tool — every tool is available in Workspace and Focused.
 */
export const TITLEBAR_FIXED_TOOLS = {
  'flip-panes': {},
  hud: {},
  layout: {},
  'right-sidebar': {},
  settings: {},
  sidebar: {}
} satisfies Record<string, object>

export type TitlebarFixedToolId = keyof typeof TITLEBAR_FIXED_TOOLS

/** The app actions that follow `side`; the sidebar toggle is always left, flip and the right-sidebar toggle always right. */
const APP_ACTION_IDS: readonly TitlebarFixedToolId[] = ['settings', 'layout', 'hud']
const RIGHT_FIXED_IDS: readonly TitlebarFixedToolId[] = ['flip-panes', 'right-sidebar']

/** Button counts for the two titlebar clusters. */
export function titlebarAppActionsClusterCounts(
  side: TitlebarAppActionsSide,
  leftExtras = 0,
  rightExtras = 0
): { left: number; right: number } {
  const sidebar = 1
  const appActions = APP_ACTION_IDS.length
  const rightFixed = RIGHT_FIXED_IDS.length

  if (side === 'left') {
    return { left: sidebar + appActions + leftExtras, right: rightFixed + rightExtras }
  }

  return { left: sidebar + leftExtras, right: appActions + rightFixed + rightExtras }
}
