import { setupMockBackend, waitForAppReady } from './fixtures'
import { test, expect } from './test'

test('Life uses the active PULSE profile and preserves the graph', async () => {
  test.setTimeout(180000)
  const fixture = await setupMockBackend()
  try {
    await waitForAppReady(fixture, 60000)
    const { page } = fixture
    const button = (name: string) => page.getByRole('button', { name, exact: true })
    await page.getByText('Life', { exact: true }).first().click({ timeout: 10000 })
    await button('Enable Life').click({ timeout: 10000 })
    await expect(button('Pause Life')).toBeVisible()
    if (process.env.PULSE_E2E_LOCAL_DRAFT === '1') {
      const model = process.env.PULSE_E2E_LIFE_MODEL
      if (model) await page.getByLabel('Local Ollama model').selectOption(model)
      await page
        .getByLabel('Leave a brief')
        .fill(
          'Draft a short status update for our testers. The Mac build passed on Apple Silicon. Intel testing is still pending. Ask for one Intel volunteer.'
        )
      await button('Queue draft').click()
      await expect(button('Useful')).toBeVisible({ timeout: 105000 })
      if (process.env.PULSE_E2E_LIFE_SHOT) await page.screenshot({ path: process.env.PULSE_E2E_LIFE_SHOT })
      await button('Useful').click()
      await expect(button('Useful')).not.toBeVisible()
    }
    await button('Controls').click()
    await button('Watch until stopped').click()
    await button('Stop watching').click()
    await button('Projects').click()
    await expect(button('Choose folder')).toBeVisible()
    await button('Pause Life').click()
    await expect(button('Enable Life')).toBeVisible()
    await button('Brain').click()
    await button('Open memory graph').click()
    await expect(button('Enable Life')).not.toBeVisible()
  } finally {
    await fixture.cleanup()
  }
})
