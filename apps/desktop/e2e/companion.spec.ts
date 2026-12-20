import { setupMockBackend, waitForAppReady } from './fixtures'
import { test, expect } from './test'

test('Companion and Workspace preserve a draft and chat across view changes', async () => {
  test.setTimeout(210000)
  const fixture = await setupMockBackend()
  try {
    await waitForAppReady(fixture, 60000)
    const { page } = fixture
    const views = page.getByRole('group', { name: 'PULSE view' })
    const companion = views.getByRole('button', { name: 'Companion' })
    const workspace = views.getByRole('button', { name: 'Workspace' })
    const tools = page.getByRole('group', { name: 'Workspace tools' })
    const composer = page.locator('[contenteditable="true"]').first()
    const sidebar = page.getByRole('button', { name: 'Show sidebar', exact: true })
    await expect(sidebar).toBeVisible()
    await expect(views).toBeHidden()
    await expect(page.getByRole('button', { name: 'Talk to PULSE', exact: true })).toBeVisible({ timeout: 30000 })
    if (process.env.COMPANION_SHOT) await page.screenshot({ path: process.env.COMPANION_SHOT, scale: 'css' })
    await composer.click()
    await page.keyboard.type('Summarize my notes')
    await page.getByRole('button', { name: 'Workspace', exact: true }).click()
    await expect(workspace).toHaveAttribute('aria-pressed', 'true')
    await expect(tools).toBeVisible()
    await expect(composer).toHaveText('Summarize my notes')
    if (process.env.WORKSPACE_SHOT) await page.screenshot({ path: process.env.WORKSPACE_SHOT, scale: 'css' })
    await tools.getByText('Files').click()
    await companion.click()
    await expect(tools).toBeHidden()
    await expect(composer).toHaveText('Summarize my notes')
    await composer.click()
    await page.keyboard.press('Enter')
    const answer = page.getByText(/Hello from the mock inference server/)
    await expect(answer.first()).toBeVisible({ timeout: 30000 })
    for (const [phrase, button] of [
      ['workspace kholo', workspace],
      ['back to chat', companion]
    ] as const) {
      await composer.click()
      await page.keyboard.type(phrase)
      await page.keyboard.press('Enter')
      if (button === companion) await expect(sidebar).toBeVisible()
      else await expect(button).toHaveAttribute('aria-pressed', 'true')
      await expect(answer.first()).toBeVisible()
    }
  } finally {
    await fixture.cleanup()
  }
})
