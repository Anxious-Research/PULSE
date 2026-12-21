import { beforeEach, describe, expect, it, vi } from 'vitest'

import { ownerCommand } from './owner-command'

const fixture = vi.hoisted(() => ({
  owner: { profile: 'personal', connectionId: 'local' },
  command: vi.fn(),
  reveal: vi.fn(),
  presence: vi.fn()
}))

vi.mock('@/api/client', () => ({
  ambientOwnerConnectionId: () => fixture.owner.connectionId,
  resolveOwnerNow: () => fixture.owner
}))
vi.mock('./runtime', () => ({ pulseRuntime: () => fixture }))

describe('local chat and voice commands', () => {
  const owner = { ...fixture.owner }
  beforeEach(() => {
    vi.resetAllMocks()
    fixture.owner = { ...owner }
    fixture.command.mockResolvedValue({ ok: true })
  })

  it.each([
    ['Hey PULSE, pause background work.', 'pause'],
    ['background kaam rok do', 'pause'],
    ['Resume background work', 'enable'],
    ['computer use band karo', 'desktop_stop']
  ])('executes %s once for its owner', async (text, action) => {
    expect(await ownerCommand(text, owner)).toBeTruthy()
    expect(fixture.command).toHaveBeenCalledExactlyOnceWith({ action })
  })

  it('ignores embedded and negated commands, remote owners and stale profiles', async () => {
    for (const text of ['Do not pause background work', 'Explain how to stop computer use', 'keep working']) {
      expect(await ownerCommand(text, owner)).toBeNull()
    }

    fixture.owner.profile = 'work'
    expect(await ownerCommand('pause background work', owner)).toBeNull()
    fixture.owner.connectionId = 'remote'
    expect(await ownerCommand('pause background work', fixture.owner)).toBeNull()
    expect(fixture.command).not.toHaveBeenCalled()
  })

  it('uses the active decision and suppresses late answers after profile switch', async () => {
    fixture.presence.mockResolvedValue({ enabled: true, notice: { text: 'Review a project.' } })
    expect(await ownerCommand('what are you doing?', owner)).toBe('Review a project.')
    const answer = ownerCommand('kya kar rahe ho', owner)
    fixture.owner.profile = 'work'
    expect(await answer).toBe('')
  })

  it('never claims a missing output was revealed', async () => {
    fixture.reveal.mockResolvedValue(false)
    expect(await ownerCommand('result dikhao', owner)).toContain('could not')
  })
})
