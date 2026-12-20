/**
 * Layout edit mode force-shows toggle-hidden panes so they can be rearranged.
 * Layout mode never removes panes: edit mode reveals them in Workspace and
 * Focused alike.
 */

import { beforeEach, describe, expect, it, vi } from 'vitest'

describe('$layoutEditRevealsHidden', () => {
  beforeEach(() => {
    window.localStorage.clear()
    vi.resetModules()
  })

  it('reveals hidden panes in every layout mode', async () => {
    const { $layoutEditMode, $layoutEditRevealsHidden } = await import('./edit-mode')
    const { setLayoutMode } = await import('@/store/layout-mode')

    expect($layoutEditRevealsHidden.get()).toBe(false)

    $layoutEditMode.set(true)
    expect($layoutEditRevealsHidden.get()).toBe(true)

    setLayoutMode('focused')
    expect($layoutEditRevealsHidden.get()).toBe(true)

    setLayoutMode('workspace')
    expect($layoutEditRevealsHidden.get()).toBe(true)

    $layoutEditMode.set(false)
    expect($layoutEditRevealsHidden.get()).toBe(false)
  })
})
