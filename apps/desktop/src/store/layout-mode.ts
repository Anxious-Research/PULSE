import { atom, computed, type ReadableAtom, type WritableAtom } from 'nanostores'

import { createLayoutPersistence } from '@/lib/layout-persistence'
import { type Codec, persistentAtom } from '@/lib/persisted'
import type { SidebarRowMeta } from '@/store/layout'
import type { ToolViewMode } from '@/store/tool-view'
import { isBrowserWindow, isHudWindow, isSecondaryWindow } from '@/store/windows'

// Layout mode: how much chrome this window shows, not what PULSE can do.
// WORKSPACE is the full workspace as the user arranged it — every preference
// honoured. FOCUSED is the quiet view: tool panes, status bar and extra
// readouts start closed for this window session. Mode changes what is SHOWN by
// default, never what PULSE can do: every destination stays in the sidebar and
// command palette, every pane still answers its keybind and the agent's
// `focus_pane`.
//
// Focused defaults are SESSION-SCOPED initial values, not a shadowing policy
// table that owns a preference forever:
//
//   effective(surface) = sessionOverride ?? focusedDefault ?? userPreference
//
// In Workspace the effective value is the saved preference and writes go
// straight to it. In Focused the effective value starts at the Focused default
// (or a session override once the user acts in this window) and writes NEVER
// touch the saved preference. Switching back to Workspace clears the session
// layer, so the user's saved preferences return untouched. Legacy
// `pulse.desktop.interfaceMode.v1` values (`simple`, `advanced`, missing) all
// map to Workspace; Focused is only stored once the user explicitly picks it.

export type LayoutMode = 'workspace' | 'focused'

/** Picker order — the default first. */
export const LAYOUT_MODES: readonly LayoutMode[] = ['workspace', 'focused']

export const DEFAULT_LAYOUT_MODE: LayoutMode = 'workspace'

const LAYOUT_MODE_STORAGE_KEY = 'pulse.desktop.layoutMode.v1'

// Workspace is the default. Keep an explicit Focused selection across launches.
const layoutModeCodec: Codec<LayoutMode> = {
  decode: raw => (raw === 'focused' ? 'focused' : DEFAULT_LAYOUT_MODE),
  encode: mode => (mode === DEFAULT_LAYOUT_MODE ? null : mode)
}

export const $layoutMode = persistentAtom<LayoutMode>(LAYOUT_MODE_STORAGE_KEY, DEFAULT_LAYOUT_MODE, layoutModeCodec)

export const layoutPersistence = createLayoutPersistence(
  $layoutMode.get(),
  !isSecondaryWindow() && !isBrowserWindow() && !isHudWindow()
)

export function setLayoutMode(mode: LayoutMode) {
  layoutPersistence.change(mode, () => $layoutMode.set(mode))
}

/** The ⌘K row and the rebindable `view.layoutMode` action. */
export function toggleLayoutMode() {
  setLayoutMode($layoutMode.get() === 'focused' ? 'workspace' : 'focused')
}

// ---------------------------------------------------------------------------
// Focused defaults: the initial session values for surfaces that rest in
// Focused. Typed by what they hold, so a new preference cannot be added to the
// resolver without a default.
// ---------------------------------------------------------------------------

/** What a default may look at when its answer depends on the install. */
export interface LayoutContext {
  connectionCount: number
  profileCount: number
}

export interface LayoutPreferences {
  fileBrowserOpen: boolean
  hideCodeDiffs: boolean
  profileRailVisible: boolean
  reasoningCollapsedByDefault: boolean
  reviewOpen: boolean
  sidebarRowMeta: SidebarRowMeta[]
  statusbarVisible: boolean
  terminalOpen: boolean
  toolViewMode: ToolViewMode
}

export type LayoutPreferenceKey = keyof LayoutPreferences

type DefaultEntry<K extends LayoutPreferenceKey> =
  | ((context: LayoutContext) => LayoutPreferences[K])
  | LayoutPreferences[K]

type DefaultTable = { readonly [K in LayoutPreferenceKey]?: DefaultEntry<K> }

const FOCUSED_DEFAULTS: DefaultTable = {
  // Hide-style panes rest closed; their keybinds and the agent still reveal them.
  fileBrowserOpen: false,
  // Inline diffs are the review pane's job; the changed-files summary stays.
  hideCodeDiffs: true,
  // Without the statusbar, multi-gateway installs still need the rail even
  // when the active gateway has only one profile.
  profileRailVisible: context => context.profileCount > 1 || context.connectionCount > 1,
  // A quiet "Thought for Ns" row instead of a live reasoning stream.
  reasoningCollapsedByDefault: true,
  reviewOpen: false,
  // What was said and when — cost, tokens, PR and profile chips are readouts.
  sidebarRowMeta: ['preview', 'updated'],
  statusbarVisible: false,
  terminalOpen: false,
  // Product summaries; the technical payload view is one click away.
  toolViewMode: 'product'
}

// The install facts a default may consult. Fed by the app shell (profiles and
// gateways), kept off this module's imports so preference stores can depend on
// it without dragging the session graph in.
export const $layoutContext = atom<LayoutContext>({ connectionCount: 1, profileCount: 1 })

export function setLayoutContext(patch: Partial<LayoutContext>) {
  $layoutContext.set({ ...$layoutContext.get(), ...patch })
}

// ---------------------------------------------------------------------------
// Session layer: changes made while Focused is active. In memory only, so a
// restart returns to Focused's resting state and switching back to Workspace
// restores the saved preferences.
// ---------------------------------------------------------------------------

const $sessionOverrides = atom<Partial<LayoutPreferences>>({})

$layoutMode.listen(() => $sessionOverrides.set({}))

function resolveFocusedDefault<K extends LayoutPreferenceKey>(
  key: K,
  context: LayoutContext
): LayoutPreferences[K] | undefined {
  const entry = FOCUSED_DEFAULTS[key] as DefaultEntry<K> | undefined

  return typeof entry === 'function' ? (entry as (context: LayoutContext) => LayoutPreferences[K])(context) : entry
}

/**
 * Wrap a preference in the layout-mode resolver. Reads give the EFFECTIVE
 * value; writes land in the saved preference in Workspace and in the
 * session-only layer while Focused is active, so every existing toggle keeps
 * working unchanged and Focused can never overwrite a Workspace preference.
 */
export function layoutBound<K extends LayoutPreferenceKey>(
  key: K,
  $preference: ReadableAtom<LayoutPreferences[K]>,
  setPreference: (value: LayoutPreferences[K]) => void
): WritableAtom<LayoutPreferences[K]> {
  const $effective = computed(
    [$layoutMode, $sessionOverrides, $layoutContext, $preference],
    (mode, overrides, context, preference): LayoutPreferences[K] => {
      if (mode !== 'focused') {
        return preference
      }

      if (key in overrides) {
        return overrides[key] as LayoutPreferences[K]
      }

      return resolveFocusedDefault(key, context) ?? preference
    }
  )

  // A computed store updates itself through its own `set`, so the routed write
  // cannot live on it. Mirror it into a plain atom and route that atom's `set`.
  const $bound = atom<LayoutPreferences[K]>($effective.get())
  const mirror = $bound.set

  $effective.subscribe(value => mirror(value as LayoutPreferences[K]))

  $bound.set = value => {
    if ($layoutMode.get() !== 'focused') {
      setPreference(value)
    } else {
      $sessionOverrides.set({ ...$sessionOverrides.get(), [key]: value })
    }
  }

  return $bound
}

const sessionScopedCache = new Map<LayoutPreferenceKey, ReadableAtom<boolean>>()

/** Is this surface's value session-scoped (Focused), not the saved preference?
 *  Settings rows read it to say who owns the value. Cached per key so
 *  `useStore` keeps one subscription. */
export function $layoutSessionScoped(key: LayoutPreferenceKey): ReadableAtom<boolean> {
  let cached = sessionScopedCache.get(key)

  if (!cached) {
    cached = computed($layoutMode, mode => mode === 'focused')
    sessionScopedCache.set(key, cached)
  }

  return cached
}
