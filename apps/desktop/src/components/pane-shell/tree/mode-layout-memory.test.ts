import { computed } from 'nanostores'
import { assert, beforeEach, expect, it, vi } from 'vitest'

import type { LayoutNode } from './model'

beforeEach(() => {
  window.localStorage.clear()
  vi.resetModules()
})

async function boot() {
  const mode = await import('@/store/layout-mode')
  const panes = await import('@/store/panes')
  const layout = await import('@/store/layout')
  const tree = await import('./store')
  const model = await import('./model')
  const { registry } = await import('@/contrib/registry')
  const presets = await import('./presets')
  const { registerLayoutPresets, DEFAULT_TREE } = await import('@/app/contrib/layout-presets')
  const terminal = await import('@/app/right-sidebar/store')
  const { bindLayoutSides } = await import('@/app/contrib/layout-sides')

  for (const [id, placement] of [
    ['sessions', 'left'],
    ['workspace', 'main'],
    ['files', 'right'],
    ['review', 'right'],
    ['terminal', 'bottom']
  ] as const) {
    registry.register({ id, area: 'panes', data: { placement }, render: () => null })
  }

  registry.register({
    id: 'bots',
    area: 'panes',
    render: () => null,
    data: { placement: 'left', dock: { pane: 'sessions', pos: 'center' } }
  })
  registerLayoutPresets()
  tree.declareDefaultTree(DEFAULT_TREE)
  tree.watchContributedPanes()
  bindLayoutSides()
  tree.bindPaneVisibility(
    'files',
    layout.$fileBrowserOpen,
    () => layout.setFileBrowserOpen(false),
    () => layout.setFileBrowserOpen(true)
  )
  tree.bindToolPaneCollapse(
    'terminal',
    terminal.$terminalTakeover,
    () => terminal.setTerminalTakeover(false),
    () => terminal.setTerminalTakeover(true),
    computed(mode.$layoutMode, current => current !== 'focused')
  )

  const apply = (id: string) => {
    const preset = registry.getArea('layouts').find(p => p.id === id)!
    presets.applyLayoutPreset(id, preset.data as LayoutNode)
  }

  const snapshot = () => ({
    tree: structuredClone(tree.$layoutTree.get()),
    panes: structuredClone(panes.$paneStates.get()),
    preset: tree.$activePresetId.get(),
    hidden: [...tree.$hiddenStripTabs.get()],
    dismissed: [...tree.$dismissedPanes.get()],
    placed: [...tree.$userPlacedPanes.get()],
    collapsed: [...tree.$collapsedTreeSides.get()].sort(),
    flipped: layout.$panesFlipped.get()
  })

  return { mode, panes, layout, tree, model, registry, presets, terminal, apply, snapshot }
}

it('keeps Workspace customizations across Focused and reloads without writing Focused edits', async () => {
  let app = await boot()
  const { mode, panes, layout, tree, model, terminal } = app

  for (const deckId of ['default', 'focus', 'quad', 'sidebar-left', 'sidebar-right']) {
    mode.setLayoutMode('workspace')
    app.apply(deckId)
    tree.setStripTabHidden('bots', true)
    panes.setPaneWidthOverride('chat-sidebar', 317)
    panes.setPaneHeightOverride('terminal', 243)
    tree.setTreeGroupMinimized(model.findGroupOfPane(tree.$layoutTree.get()!, 'terminal')!.id, true)
    layout.setSidebarOpen(false)
    const workspace = app.snapshot()
    const savedTree = window.localStorage.getItem('pulse.desktop.layoutTree.v2')
    const savedPanes = window.localStorage.getItem('pulse.desktop.paneStates.v1')
    const savedTerminal = window.localStorage.getItem('pulse.desktop.terminalTakeover')
    const savedFileOpen = panes.$paneStates.get()[layout.FILE_BROWSER_PANE_ID]?.open ?? false

    mode.setLayoutMode('focused')
    expect(model.allPaneIds(tree.$layoutTree.get()!).sort()).toEqual(model.allPaneIds(workspace.tree!).sort())
    // Focused starts with its tool panes closed; saved preferences are untouched.
    expect(tree.$hiddenTreePanes.get().has('files')).toBe(true)
    expect(tree.$hiddenTreePanes.get().has('terminal')).toBe(true)
    expect(model.findGroupOfPane(tree.$layoutTree.get()!, 'terminal')?.minimized).toBe(true)
    expect(window.localStorage.getItem('pulse.desktop.layoutTree.v2')).toBe(savedTree)
    expect(window.localStorage.getItem('pulse.desktop.paneStates.v1')).toBe(savedPanes)

    // Session actions in Focused flip panes without changing saved prefs.
    layout.setFileBrowserOpen(!savedFileOpen)
    terminal.setTerminalTakeover(true)
    expect(tree.$hiddenTreePanes.get().has('files')).toBe(savedFileOpen)
    expect(tree.$hiddenTreePanes.get().has('terminal')).toBe(false)
    expect(panes.$paneStates.get()[layout.FILE_BROWSER_PANE_ID]?.open ?? false).toBe(savedFileOpen)
    expect(window.localStorage.getItem('pulse.desktop.terminalTakeover')).toBe(savedTerminal)

    mode.setLayoutMode('workspace')
    expect(app.snapshot()).toEqual(workspace)
    expect(window.localStorage.getItem('pulse.desktop.layoutTree.v2')).toBe(savedTree)
  }

  // A moved/customized tree and an unfinished resize survive too.
  mode.setLayoutMode('workspace')
  app.apply('default')
  tree.moveTreePane('files', {
    groupId: model.findGroupOfPane(tree.$layoutTree.get()!, 'workspace')!.id,
    pos: 'center'
  })
  const root = tree.$layoutTree.get()!

  if (root.type !== 'split') {
    throw new Error('fixture must have a split')
  }

  tree.setTreeSplitWeights(
    root.id,
    root.weights.map((weight, i) => weight + i)
  )
  tree.persistTree()
  const workspace = app.snapshot()

  mode.setLayoutMode('focused')
  panes.setPaneWidthOverride('chat-sidebar', 210)
  tree.setStripTabHidden('bots', false)
  mode.setLayoutMode('workspace')
  expect(app.snapshot()).toEqual(workspace)

  vi.resetModules()
  app = await boot()
  const expected = JSON.parse(
    JSON.stringify({ ...workspace, tree: app.model.normalize(workspace.tree!) })
  )
  expect(app.snapshot()).toEqual(expected)
  expect(app.mode.$layoutMode.get()).toBe('workspace')

  // Newly opened shared work is adopted, not lost when restoring an older tree.
  app.registry.register({ id: 'new-shared-pane', area: 'panes', data: { placement: 'main' }, render: () => null })
  expect(app.model.allPaneIds(app.tree.$layoutTree.get()!)).toContain('new-shared-pane')
})

it.each(['simple', 'advanced', null] as const)(
  'boots Workspace with legacy data (%s) and never overwrites it from Focused',
  async legacyMode => {
    const { group, split, normalize } = await import('./model')

    const legacyTree = split(
      'row',
      [group(['sessions', 'bots']), group(['workspace']), group(['files', 'review', 'terminal'])],
      [2, 8, 3]
    )

    const legacyPanes = { 'chat-sidebar': { open: false, widthOverride: 301 }, 'file-browser': { open: true } }
    window.localStorage.setItem('pulse.desktop.layoutTree.v2', JSON.stringify(legacyTree))
    window.localStorage.setItem('pulse.desktop.paneStates.v1', JSON.stringify(legacyPanes))
    window.localStorage.setItem('pulse.desktop.layoutPreset.active', 'custom')
    window.localStorage.setItem('pulse.desktop.hiddenStripTabs.v1', '["bots"]')

    if (legacyMode !== null) {
      window.localStorage.setItem('pulse.desktop.interfaceMode.v1', legacyMode)
    }

    const { mode, tree, panes } = await boot()
    expect(mode.$layoutMode.get()).toBe('workspace')
    expect(panes.$paneStates.get()).toEqual(legacyPanes)
    expect(tree.$hiddenStripTabs.get().has('bots')).toBe(true)
    const settled = structuredClone(tree.$layoutTree.get())

    mode.setLayoutMode('focused')
    // Focused edits are session-only and never touch the saved records.
    tree.setStripTabHidden('bots', false)
    panes.setPaneWidthOverride('chat-sidebar', 210)
    expect(window.localStorage.getItem('pulse.desktop.hiddenStripTabs.v1')).toBe('["bots"]')
    expect(JSON.parse(window.localStorage.getItem('pulse.desktop.paneStates.v1')!)).toEqual(legacyPanes)

    vi.resetModules()
    const reloaded = await boot()
    // The explicit Focused choice persisted; the saved layout underneath did not change.
    expect(reloaded.mode.$layoutMode.get()).toBe('focused')
    expect(reloaded.tree.$hiddenStripTabs.get().has('bots')).toBe(true)
    expect(reloaded.panes.$paneStates.get()).toEqual(legacyPanes)

    reloaded.mode.setLayoutMode('workspace')
    expect(reloaded.tree.$layoutTree.get()).toEqual(settled)
    expect(reloaded.panes.$paneStates.get()).toEqual(legacyPanes)
    const restoredTree = reloaded.tree.$layoutTree.get()
    const expectedTree = normalize(legacyTree)
    assert(restoredTree && expectedTree)
    expect(reloaded.model.allPaneIds(restoredTree)).toEqual(reloaded.model.allPaneIds(expectedTree))
    expect(JSON.parse(window.localStorage.getItem('pulse.desktop.paneStates.v1')!)).toEqual(legacyPanes)
  }
)
