import { afterEach, beforeEach, expect, it, vi } from 'vitest'

import { createLayoutPersistence, LAYOUT_KEYS } from './layout-persistence'
import { Codecs } from './persisted'

beforeEach(() => window.localStorage.clear())
afterEach(() => vi.unstubAllGlobals())

const stored = () =>
  Object.fromEntries(
    Array.from({ length: window.localStorage.length }, (_, i) => {
      const key = window.localStorage.key(i)!

      return [key, window.localStorage.getItem(key)]
    })
  )

it('persists Workspace changes and keeps Focused edits in memory without writing storage', () => {
  const scope = createLayoutPersistence('workspace', true)
  const $panes = scope.atom(LAYOUT_KEYS.panes, () => ({ width: 200 }), Codecs.json())

  expect($panes.get()).toEqual({ width: 200 })

  $panes.set({ width: 300 })
  expect(JSON.parse(window.localStorage.getItem(LAYOUT_KEYS.panes)!)).toEqual({ width: 300 })

  scope.change('focused', () => {})
  // Focused inherits the saved Workspace arrangement as its starting point.
  expect($panes.get()).toEqual({ width: 300 })

  $panes.set({ width: 420 })
  expect($panes.get()).toEqual({ width: 420 })
  // The saved Workspace preference is never overwritten while Focused is active.
  expect(JSON.parse(window.localStorage.getItem(LAYOUT_KEYS.panes)!)).toEqual({ width: 300 })

  scope.change('workspace', () => {})
  expect($panes.get()).toEqual({ width: 300 })

  // Each Focused entry is a fresh window session: it inherits the saved
  // Workspace arrangement again instead of a previous Focused visit's edits.
  scope.change('focused', () => {})
  expect($panes.get()).toEqual({ width: 300 })
  scope.change('workspace', () => {})
})

it('boots Focused from the saved Workspace layout and never writes it back', () => {
  window.localStorage.setItem(LAYOUT_KEYS.panes, JSON.stringify({ width: 300 }))
  const scope = createLayoutPersistence('focused', true)
  const $panes = scope.atom(LAYOUT_KEYS.panes, () => ({ width: 200 }), Codecs.json())

  expect($panes.get()).toEqual({ width: 300 })

  $panes.set({ width: 500 })
  expect($panes.get()).toEqual({ width: 500 })
  expect(JSON.parse(window.localStorage.getItem(LAYOUT_KEYS.panes)!)).toEqual({ width: 300 })
})

it('falls back on invalid storage without clobbering it from Focused', () => {
  window.localStorage.setItem(LAYOUT_KEYS.panes, 'invalid-json')
  const scope = createLayoutPersistence('focused', true)
  const $panes = scope.atom(LAYOUT_KEYS.panes, () => ({ width: 200 }), Codecs.json())

  expect($panes.get()).toEqual({ width: 200 })
  $panes.set({ width: 500 })
  expect($panes.get()).toEqual({ width: 500 })
  expect(window.localStorage.getItem(LAYOUT_KEYS.panes)).toBe('invalid-json')
})

it('keeps auxiliary layouts in memory and off primary storage', () => {
  window.localStorage.setItem(LAYOUT_KEYS.preset, 'user-custom')
  const before = stored()
  const aux = createLayoutPersistence('workspace', false)
  const $preset = aux.atom(LAYOUT_KEYS.preset, () => 'default', Codecs.text)

  expect($preset.get()).toBe('default')
  $preset.set('custom')
  aux.change('focused', () => {})
  expect($preset.get()).toBe('default')
  $preset.set('focused-custom')
  aux.change('workspace', () => {})
  expect($preset.get()).toBe('custom')
  expect(stored()).toEqual(before)
})

it('notifies restore listeners only when the mode actually changes', () => {
  const scope = createLayoutPersistence('workspace', true)
  const restores: string[] = []
  const off = scope.onRestore(() => restores.push(scope.mode))

  scope.change('workspace', () => {})
  expect(restores).toEqual([])

  scope.change('focused', () => {})
  expect(restores).toEqual(['focused'])
  expect(scope.mode).toBe('focused')
  expect(scope.restoring).toBe(false)

  off()
  scope.change('workspace', () => {})
  expect(restores).toEqual(['focused'])
})
