import { atom, type WritableAtom } from 'nanostores'

import type { LayoutMode } from '@/store/layout-mode'

import { type Codec, Codecs } from './persisted'
import { readKey, writeKey } from './storage'

interface LayoutEntry {
  capture(): void
  forget(mode: LayoutMode): void
  restore(): void
}

export const LAYOUT_KEYS = {
  floating: 'pulse.desktop.floatingPanes.v1',
  tree: 'pulse.desktop.layoutTree.v2',
  preset: 'pulse.desktop.layoutPreset.active',
  panes: 'pulse.desktop.paneStates.v1',
  dismissed: 'pulse.desktop.dismissedPanes.v1',
  shares: 'pulse.desktop.paneShare.v1',
  sharePartners: 'pulse.desktop.paneSharePartners.v1',
  hiddenTabs: 'pulse.desktop.hiddenStripTabs.v1',
  placed: 'pulse.desktop.userPlacedPanes.v1',
  flipped: 'pulse.desktop.panesFlipped',
  collapsed: 'pulse.desktop.collapsedTreeSides.v1'
} as const

/** Layout state switches as a unit: changing layout mode must not edit either
 *  tree while the other stores are still loading. Workspace persists under the
 *  legacy keys; Focused is a window session — it inherits the saved Workspace
 *  arrangement on entry, keeps its own edits in memory, and never writes to
 *  storage, so switching back restores the saved layout untouched. */
export function createLayoutPersistence(initialMode: LayoutMode, persistent: boolean) {
  const entries: LayoutEntry[] = []
  const listeners = new Set<() => void>()
  const snapshots: Record<LayoutMode, Set<string>> = { focused: new Set(), workspace: new Set() }
  let mode = initialMode
  let restoring = false

  function write(key: string, raw: null | string) {
    if (restoring) {
      return
    }

    snapshots[mode].add(key)

    if (persistent && mode === 'workspace') {
      writeKey(key, raw)
    }
  }

  function scopedAtom<T>(
    key: string,
    fallback: () => T,
    codec: Codec<T> = Codecs.json<T>(),
    manual = false
  ): WritableAtom<T> {
    const memory = new Map<LayoutMode, T>()

    const load = (): T => {
      if (memory.has(mode)) {
        return memory.get(mode)!
      }

      // Focused inherits the saved Workspace arrangement (geometry, sizes,
      // pinned panes) as its starting point; chrome density comes from the
      // session-scoped preference defaults, not from a second stored layout.
      const raw = persistent ? readKey(key) : null

      if (raw !== null) {
        try {
          const value = codec.decode(raw)
          snapshots[mode].add(key)

          return value
        } catch {
          // Invalid storage falls back within this mode.
        }
      }

      return fallback()
    }

    const $value = atom<T>(load())

    if (!manual) {
      $value.listen(value => write(key, codec.encode(value)))
    }

    entries.push({
      capture() {
        memory.set(mode, $value.get())
        snapshots[mode].add(key)
      },
      forget(target) {
        memory.delete(target)
        snapshots[target].clear()
      },
      restore() {
        $value.set(load())
      }
    })

    return $value
  }

  return {
    atom: scopedAtom,
    get mode() {
      return mode
    },
    get restoring() {
      return restoring
    },
    has(key: string) {
      return snapshots[mode].has(key)
    },
    onRestore(listener: () => void) {
      listeners.add(listener)

      return () => void listeners.delete(listener)
    },
    write,
    change(next: LayoutMode, publishMode: () => void) {
      if (mode === next) {
        return
      }

      entries.forEach(entry => entry.capture())

      // Each Focused entry is a fresh window session: it inherits the saved
      // Workspace arrangement rather than edits left over from a previous
      // Focused visit.
      if (next === 'focused') {
        entries.forEach(entry => entry.forget('focused'))
      }

      mode = next
      restoring = true

      try {
        publishMode()
        entries.forEach(entry => entry.restore())
        listeners.forEach(listener => listener())
      } finally {
        restoring = false
      }
    }
  }
}
