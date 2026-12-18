import { setupMockBackend, waitForAppReady } from './fixtures'
import { test, expect } from './test'

test('Life reads this profile, toggles automatic review and retains StarMap', async () => {
  const fixture = await setupMockBackend()
  try {
    await waitForAppReady(fixture, 40000)
    const { page } = fixture
    await page.getByText('Life · StarMap', { exact: true }).first().click({ timeout: 8000 })
    await page.getByRole('button', { name: 'Enable local reviews' }).click({ timeout: 8000 })
    await page.getByRole('button', { name: 'Pause reviews' }).click({ timeout: 8000 })
    await expect(page.getByRole('button', { name: 'Enable local reviews' })).toBeVisible()
    await page.getByRole('button', { name: 'StarMap', exact: true }).click()
    await expect(page.getByRole('button', { name: 'Life', exact: true })).toBeVisible()
  } finally {
    await fixture.cleanup()
  }
})
