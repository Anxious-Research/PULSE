/**
 * Layout mode controls chrome density, never what PULSE can do. These tests
 * pin the precedence contract — sessionOverride ?? focusedDefault ?? userPref —
 * and the promise that matters to an existing install: Workspace is the
 * default, legacy interface-mode values map to Workspace, and a round trip
 * through Focused leaves every saved preference byte-identical.
 */

import { atom } from 'nanostores'
import { beforeEach, describe, expect, it, vi } from 'vitest'

const MODE_KEY = 'pulse.desktop.layoutMode.v1'
const LEGACY_MODE_KEY = 'pulse.desktop.interfaceMode.v1'

const loadStore = () => import('./layout-mode')

describe('layout mode persistence', () => {
  beforeEach(() => {
    window.localStorage.clear()
    vi.resetModules()
  })

  it('defaults to Workspace and stores only an explicit Focused choice', async () => {
    const first = await loadStore()
    expect(first.$layoutMode.get()).toBe('workspace')
    expect(window.localStorage.getItem(MODE_KEY)).toBeNull()

    first.setLayoutMode('focused')
    expect(window.localStorage.getItem(MODE_KEY)).toBe('focused')

    vi.resetModules()
    const second = await loadStore()
    expect(second.$layoutMode.get()).toBe('focused')

    second.setLayoutMode('workspace')
    expect(window.localStorage.getItem(MODE_KEY)).toBeNull()

    vi.resetModules()
    expect((await loadStore()).$layoutMode.get()).toBe('workspace')
  })

  it.each(['simple', 'advanced', 'intermediate', null] as const)(
    'maps legacy interface mode %s to Workspace',
    async legacy => {
      if (legacy !== null) {
        window.localStorage.setItem(LEGACY_MODE_KEY, legacy)
      }

      const { $layoutMode } = await loadStore()
      expect($layoutMode.get()).toBe('workspace')
    }
  )

  it('toggles between Workspace and Focused', async () => {
    const { $layoutMode, toggleLayoutMode } = await loadStore()

    toggleLayoutMode()
    expect($layoutMode.get()).toBe('focused')
    toggleLayoutMode()
    expect($layoutMode.get()).toBe('workspace')
  })
})

describe('layoutBound resolver', () => {
  beforeEach(() => {
    window.localStorage.clear()
    vi.resetModules()
  })

  it('uses the saved preference in Workspace and writes reach it', async () => {
    const { layoutBound } = await loadStore()
    const $pref = atom(true)
    const $bound = layoutBound('statusbarVisible', $pref, value => $pref.set(value))

    expect($bound.get()).toBe(true)

    $bound.set(false)
    expect($pref.get()).toBe(false)
    expect($bound.get()).toBe(false)
  })

  it('starts from the Focused default without writing the preference, and restores it on the way back', async () => {
    const { layoutBound, setLayoutMode } = await loadStore()
    const $pref = atom(true)
    const $bound = layoutBound('statusbarVisible', $pref, value => $pref.set(value))

    setLayoutMode('focused')
    expect($bound.get()).toBe(false)
    expect($pref.get()).toBe(true)

    setLayoutMode('workspace')
    expect($bound.get()).toBe(true)
  })

  it('routes a toggle made while Focused to the session layer, cleared on the next mode change', async () => {
    const { layoutBound, setLayoutMode } = await loadStore()
    const $pref = atom(false)
    const $bound = layoutBound('terminalOpen', $pref, value => $pref.set(value))

    setLayoutMode('focused')
    $bound.set(true)
    expect($bound.get()).toBe(true)
    expect($pref.get()).toBe(false)

    setLayoutMode('workspace')
    expect($bound.get()).toBe(false)

    setLayoutMode('focused')
    expect($bound.get()).toBe(false)
  })

  it('applies Focused defaults for every bound surface', async () => {
    const { layoutBound, setLayoutMode } = await loadStore()
    setLayoutMode('focused')

    const prefs = {
      fileBrowserOpen: atom(true),
      hideCodeDiffs: atom(false),
      reasoningCollapsedByDefault: atom(false),
      reviewOpen: atom(true),
      terminalOpen: atom(true),
      toolViewMode: atom<'product' | 'technical'>('technical')
    }

    const bound = {
      fileBrowserOpen: layoutBound('fileBrowserOpen', prefs.fileBrowserOpen, value => prefs.fileBrowserOpen.set(value)),
      hideCodeDiffs: layoutBound('hideCodeDiffs', prefs.hideCodeDiffs, value => prefs.hideCodeDiffs.set(value)),
      reasoningCollapsedByDefault: layoutBound(
        'reasoningCollapsedByDefault',
        prefs.reasoningCollapsedByDefault,
        value => prefs.reasoningCollapsedByDefault.set(value)
      ),
      reviewOpen: layoutBound('reviewOpen', prefs.reviewOpen, value => prefs.reviewOpen.set(value)),
      terminalOpen: layoutBound('terminalOpen', prefs.terminalOpen, value => prefs.terminalOpen.set(value)),
      toolViewMode: layoutBound('toolViewMode', prefs.toolViewMode, value => prefs.toolViewMode.set(value))
    }

    expect(bound.fileBrowserOpen.get()).toBe(false)
    expect(bound.hideCodeDiffs.get()).toBe(true)
    expect(bound.reasoningCollapsedByDefault.get()).toBe(true)
    expect(bound.reviewOpen.get()).toBe(false)
    expect(bound.terminalOpen.get()).toBe(false)
    expect(bound.toolViewMode.get()).toBe('product')

    // The saved preferences are untouched.
    expect(prefs.fileBrowserOpen.get()).toBe(true)
    expect(prefs.hideCodeDiffs.get()).toBe(false)
    expect(prefs.reasoningCollapsedByDefault.get()).toBe(false)
    expect(prefs.reviewOpen.get()).toBe(true)
    expect(prefs.terminalOpen.get()).toBe(true)
    expect(prefs.toolViewMode.get()).toBe('technical')
  })

  it('marks a surface session-scoped only while Focused is active', async () => {
    const { setLayoutMode, $layoutSessionScoped } = await loadStore()

    expect($layoutSessionScoped('statusbarVisible').get()).toBe(false)

    setLayoutMode('focused')
    expect($layoutSessionScoped('statusbarVisible').get()).toBe(true)

    setLayoutMode('workspace')
    expect($layoutSessionScoped('statusbarVisible').get()).toBe(false)
  })

  it('keeps the profile rail available in Focused for multiple profiles or gateways', async () => {
    const { layoutBound, setLayoutMode, setLayoutContext } = await loadStore()
    const $pref = atom(true)
    const $bound = layoutBound('profileRailVisible', $pref, value => $pref.set(value))

    setLayoutMode('focused')
    expect($bound.get()).toBe(false)

    setLayoutContext({ profileCount: 2 })
    expect($bound.get()).toBe(true)

    setLayoutContext({ profileCount: 1 })
    expect($bound.get()).toBe(false)

    setLayoutContext({ connectionCount: 2 })
    expect($bound.get()).toBe(true)

    setLayoutContext({ connectionCount: 1 })
    expect($bound.get()).toBe(false)

    // Workspace always follows the saved preference.
    setLayoutMode('workspace')
    expect($bound.get()).toBe(true)
  })
})
