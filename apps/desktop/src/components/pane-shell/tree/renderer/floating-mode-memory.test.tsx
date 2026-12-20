import { act, cleanup, fireEvent, render } from '@testing-library/react'
import { afterEach, expect, it, vi } from 'vitest'

afterEach(cleanup)

it.each([false, true])(
  'inherits saved floating geometry in Focused and keeps Focused collapse session-only (keep-alive=%s)',
  async keepAlive => {
    window.localStorage.clear()
    vi.resetModules()
    const saved = JSON.stringify({ card: { x: 37, y: 71 } })
    window.localStorage.setItem('pulse.desktop.floatingPanes.v1', saved)
    const { registry } = await import('@/contrib/registry')
    const { setLayoutMode } = await import('@/store/layout-mode')
    const { FloatingPanes } = await import('./floating-panes')

    const dispose = registry.register({
      area: 'panes',
      id: 'card',
      title: 'Card',
      data: { placement: 'floating', width: 240, height: 180, lifecycleKeepAlive: keepAlive },
      render: () => <input aria-label="Floating draft" defaultValue="original" />
    })

    try {
      const view = render(<FloatingPanes />)
      const card = () => view.container.querySelector<HTMLElement>('[data-floating-pane="card"]')!
      expect(card().style.left).toBe('37px')
      expect(card().style.top).toBe('71px')
      const input = view.getByRole('textbox') as HTMLInputElement
      fireEvent.change(input, { target: { value: 'unsaved' } })

      // Focused inherits the saved Workspace geometry.
      act(() => setLayoutMode('focused'))
      expect(card().style.left).toBe('37px')
      expect(card().style.top).toBe('71px')

      // Collapsing in Focused is a session action: the saved geometry is untouched.
      fireEvent.click(view.getByRole('button'))
      expect(input.isConnected).toBe(keepAlive)
      expect(window.localStorage.getItem('pulse.desktop.floatingPanes.v1')).toBe(saved)

      act(() => setLayoutMode('workspace'))
      expect(card().style.left).toBe('37px')
      expect(card().style.top).toBe('71px')
      expect(view.getByRole('textbox')).toBeDefined()

      if (keepAlive) {
        expect(view.getByRole('textbox')).toBe(input)
        expect(input.value).toBe('unsaved')
      }

      // A fresh Focused session starts from the saved Workspace arrangement again.
      act(() => setLayoutMode('focused'))
      expect(card().style.left).toBe('37px')
      expect(card().style.top).toBe('71px')
      expect(view.getByRole('textbox')).toBeDefined()
      expect(window.localStorage.getItem('pulse.desktop.floatingPanes.v1')).toBe(saved)
    } finally {
      act(dispose)
    }
  }
)
