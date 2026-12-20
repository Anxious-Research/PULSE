import { setupMockBackend, waitForAppReady, launchDesktop, buildAppEnv } from './fixtures'
import { test, expect } from './test'

test('Life uses the active PULSE profile and preserves the graph', async () => {
  test.setTimeout(180000)
  const fixture = await setupMockBackend()
  try {
    await waitForAppReady(fixture, 60000)
    const { page } = fixture
    const button = (name: string) => page.getByRole('button', { name, exact: true })
    if (await page.getByRole('button', { name: 'Show sidebar', exact: true }).isVisible()) {
      await page.getByRole('button', { name: 'Show sidebar', exact: true }).click()
    }
    await page.getByText('Activity', { exact: true }).first().click({ timeout: 10000 })
    await expect(button('Pause work')).toBeVisible({ timeout: 15000 })
    if (process.env.PULSE_E2E_LOCAL_DRAFT === '1') {
      await page.locator('summary').filter({ hasText: 'Drafts' }).click()
      await button('New brief').click()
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
    if (process.env.ACTIVITY_SHOT) await page.screenshot({ path: process.env.ACTIVITY_SHOT, scale: 'css' })
    await button('Controls').click()
    await button('Watch until stopped').click()
    await button('Stop watching').click()
    await button('Projects').click()
    await expect(button('Choose folder')).toBeVisible()
    await button('Pause work').click()
    await expect(button('Resume work')).toBeVisible()
    await page.getByRole('navigation', { name: 'Activity sections' }).getByRole('button', { name: 'Brain' }).click()
    await button('Open memory graph').click()
    await expect(button('Resume work')).not.toBeVisible()
  } finally {
    await fixture.cleanup()
  }
})

test('approve a project function, close Desktop and verify its output with the gateway scheduler', async () => {
  test.setTimeout(210000)
  const { execFileSync } = await import('node:child_process')
  const { mkdirSync, writeFileSync, readFileSync, readdirSync } = await import('node:fs')
  const { join, resolve } = await import('node:path')
  const fixture = await setupMockBackend()
  const { sandbox, app, page } = fixture
  try {
    const project = join(sandbox.root, 'Example')
    mkdirSync(project)
    const examples = [
      ['Hello World', 'hello-world'],
      ['  One ', 'one'],
      ['A   B', 'a-b']
    ]
    writeFileSync(join(project, 'spec.json'), JSON.stringify({ name: 'slug', examples }))
    await app.evaluate(({ dialog }, folder) => {
      dialog.showOpenDialog = async () => ({ canceled: false, filePaths: [folder] })
    }, project)
    await waitForAppReady(fixture, 60000)
    const button = (name: string) => page.getByRole('button', { name, exact: true })
    if (await page.getByRole('button', { name: 'Show sidebar', exact: true }).isVisible()) {
      await page.getByRole('button', { name: 'Show sidebar', exact: true }).click()
    }
    await page.getByText('Activity', { exact: true }).first().click()
    await expect(button('Pause work')).toBeVisible({ timeout: 15000 })
    await button('Projects').click()
    await button('Choose folder').click()
    await button('Use folder').click()
    await button('New objective').click()
    await page.getByLabel('Objective', { exact: true }).fill('Build a Python function that turns titles into slugs')
    await page.getByLabel('Input file').fill('spec.json')
    await button('Review plan').click()
    await button('Approve and queue').click()
    await expect(button('Stop objective')).toBeVisible()
    await app.close()
    const root = resolve(import.meta.dirname, '../../..')
    const python = process.env.PULSE_DESKTOP_PYTHON || 'python3'
    const options = {
      cwd: root,
      timeout: 45000,
      env: { HOME: sandbox.root, PULSE_HOME: sandbox.pulseHome, PATH: process.env.PATH, PYTHONDONTWRITEBYTECODE: '1' }
    }
    execFileSync(python, ['scripts/life_soak.py', '--worker', '10'], options)
    const outputs = readdirSync(project).filter(name => name.endsWith('.py'))
    expect(outputs).toHaveLength(1)
    const item = JSON.parse(readFileSync(join(sandbox.pulseHome, 'life', 'work.json'), 'utf8')).objectives[0]
    expect(item.status).toBe('verified')
    expect(item.output).toBe(outputs[0])
    expect(readFileSync(join(project, 'spec.json'), 'utf8')).toBe(JSON.stringify({ name: 'slug', examples }))
    const probe = "import runpy, sys; print(runpy.run_path(sys.argv[1])['slug'](' Fresh   TITLE '))"
    expect(
      execFileSync(python, ['-I', '-S', '-c', probe, join(project, item.output)], options)
        .toString()
        .trim()
    ).toBe('fresh-title')
    const reopened = await launchDesktop(buildAppEnv(sandbox))
    try {
      await waitForAppReady({ ...fixture, ...reopened }, 60000)
      if (await reopened.page.getByRole('button', { name: 'Show sidebar', exact: true }).isVisible()) {
        await reopened.page.getByRole('button', { name: 'Show sidebar', exact: true }).click()
      }
      await reopened.page.getByText('Activity', { exact: true }).first().click()
      await reopened.page.getByRole('button', { name: 'Projects', exact: true }).click()
      await expect(reopened.page.getByText(/3.3 examples passed/)).toBeVisible()
      if (process.env.PULSE_PROJECT_SHOT) await reopened.page.screenshot({ path: process.env.PULSE_PROJECT_SHOT })
    } finally {
      await reopened.app.close()
    }
  } finally {
    await fixture.cleanup()
  }
})

test('standing focus reaches out and accepts an owner correction locally', async () => {
  test.skip(process.env.PULSE_E2E_FOCUS !== '1', 'Requires a running local Ollama')
  test.setTimeout(320000)
  const { mkdirSync, writeFileSync, readdirSync, readFileSync } = await import('node:fs')
  const { join } = await import('node:path')
  const fixture = await setupMockBackend()
  const { sandbox, app, page } = fixture
  try {
    const project = join(sandbox.root, 'Mac beta')
    mkdirSync(project)
    writeFileSync(
      join(project, 'Release notes.md'),
      '## Testing\n- [ ] Find an Intel tester\n- [x] Apple Silicon smoke test'
    )
    await app.evaluate(({ dialog }, folder) => {
      dialog.showOpenDialog = async () => ({ canceled: false, filePaths: [folder] })
    }, project)
    await waitForAppReady(fixture, 60000)
    const button = (name: string) => page.getByRole('button', { name, exact: true })
    if (await page.getByRole('button', { name: 'Show sidebar', exact: true }).isVisible()) {
      await page.getByRole('button', { name: 'Show sidebar', exact: true }).click()
    }
    await page.getByText('Activity', { exact: true }).first().click()
    await expect(button('Pause work')).toBeVisible({ timeout: 15000 })
    await button('Projects').click()
    await button('Choose folder').click()
    await button('Use folder').click()
    await page.getByLabel('Extract open tasks from Markdown').check()
    await page.getByLabel('Remove duplicate CSV rows').check()
    await button('Start automatic work').click()
    await expect(button('Stop automatic work')).toBeVisible()
    await button('Today').click()
    await button('Set focus').click()
    await page
      .getByLabel('Ongoing focus')
      .fill('Help me prepare the Mac beta. Keep track of open tasks from my release notes and ask what to prioritize.')
    await page.getByLabel('Focus model').selectOption(process.env.PULSE_E2E_LIFE_MODEL || 'qwen3.5:0.8b')
    await button('Follow this focus').click()
    await expect(page.getByLabel('Reply to PULSE')).toBeVisible({ timeout: 115000 })
    const output = readdirSync(project).filter(n => n.startsWith('PULSE-'))
    expect(output).toHaveLength(1)
    expect(readFileSync(join(project, output[0]), 'utf8')).toBe('2\tFind an Intel tester\n')
    if (process.env.PULSE_FOCUS_SHOT) await page.screenshot({ path: process.env.PULSE_FOCUS_SHOT })
    await page.getByLabel('Reply to PULSE').fill('I prefer short testing updates in English.')
    await page.getByLabel('Remember as a preference in Brain').check()
    await button('Reply').click()
    await expect(page.getByText('Earlier check-ins')).toBeVisible({ timeout: 115000 })
    await expect(page.getByLabel('Reply to PULSE')).toBeVisible({ timeout: 115000 })
    await page.getByRole('navigation', { name: 'Activity sections' }).getByRole('button', { name: 'Brain' }).click()
    await expect(page.getByText('I prefer short testing updates in English.', { exact: true })).toBeVisible()
    await button('Projects').click()
    await button('Stop automatic work').click()
    await expect(button('Start automatic work')).toBeVisible()
  } finally {
    await fixture.cleanup()
  }
})

test('PULSE home starts the conversation and delivers tested code without opening Life', async () => {
  test.skip(process.env.PULSE_E2E_WORKSPACE !== '1', 'Runs with local Ollama and a disposable project')
  test.setTimeout(270000)
  const { mkdirSync, writeFileSync, readFileSync, readdirSync, existsSync } = await import('node:fs')
  const { join } = await import('node:path')
  const { execFileSync } = await import('node:child_process')
  const fixture = await setupMockBackend()
  const { sandbox, app, page } = fixture
  try {
    await waitForAppReady(fixture, 90000)
    await page.keyboard.press('Escape')
    const project = join(sandbox.root, 'Northstar')
    mkdirSync(join(project, 'tests'), { recursive: true })
    const original =
      'def test_slug():\n    assert slug(" Green tea ") == "green-tea"\n    assert slug("Tea") == "tea"\n    assert slug("Milk  Tea") == "milk-tea"\n'
    const source = join(project, 'tests', 'test_slug.py')
    writeFileSync(source, original)
    writeFileSync(join(project, 'README.md'), '# Northstar\nA tea shop.\n')
    await app.evaluate(({ dialog }, folder) => {
      dialog.showOpenDialog = async () => ({ canceled: false, filePaths: [folder] })
    }, project)
    const button = (name: string) => page.getByRole('button', { name, exact: true })
    try {
      await expect(button('PULSE settings')).toBeVisible({ timeout: 45000 })
    } catch (error) {
      console.log(
        'first open',
        existsSync(join(sandbox.pulseHome, 'life', 'enabled')),
        existsSync(join(sandbox.pulseHome, 'life', 'work.json'))
      )
      throw error
    }
    await expect(button('Pause background work')).toBeVisible({ timeout: 20000 })
    await expect(page.getByRole('tab', { name: 'Bots' })).toHaveCount(0)
    await page.emulateMedia({ reducedMotion: 'no-preference' })
    const orb = page.locator('.pulse-orb:visible').first()
    await expect(orb).toBeVisible()
    const rotation = () => orb.locator('.layer-0').evaluate(el => getComputedStyle(el).transform)
    const initial = await rotation()
    await expect.poll(rotation).not.toBe(initial)
    if (process.env.HOME_SHOT) await page.screenshot({ path: process.env.HOME_SHOT, scale: 'css' })
    const inChat = process.env.PULSE_TEST_NORMAL_CHAT === '1'
    if (inChat) {
      const composer = page.locator('[contenteditable="true"]').first()
      await composer.click()
      await composer.type('Keep working on my project in the background and build helpers from tests.')
      await page.keyboard.press('Enter')
      await expect(page.getByText('Which project should I work on?', { exact: true })).toBeVisible({ timeout: 45000 })
    }
    if (!inChat) {
      await button('PULSE settings').click()
      await expect(page.getByRole('dialog')).toBeVisible()
      await expect(page.getByText('Hands-free voice')).toBeVisible()
      if (process.env.VOICE_SHOT) await page.screenshot({ path: process.env.VOICE_SHOT, scale: 'css' })
      await page.keyboard.press('Escape')
      await expect(page.getByRole('dialog')).toBeHidden()
      await button('PULSE settings').click()
      await button('Apps').click()
      await expect(page.getByText('Use this Mac in chat')).toBeVisible()
      await button('Background').click()
      await expect(button('Choose a project')).toBeVisible()
      if (process.env.BACKGROUND_SHOT) await page.screenshot({ path: process.env.BACKGROUND_SHOT, scale: 'css' })
    }
    await button('Choose a project').click()
    await expect(button('Work on this project')).toBeVisible()
    expect(readdirSync(project).filter(s => s.startsWith('PULSE-'))).toHaveLength(0)
    await button('Work on this project').click()
    await expect(button('Show verified result')).toBeVisible({ timeout: 100000 })
    const files = readdirSync(project).filter(s => s.startsWith('PULSE-') && s.endsWith('.py'))
    expect(files).toHaveLength(1)
    expect(readFileSync(source, 'utf8')).toBe(original)
    const probe = "import runpy,sys;print(runpy.run_path(sys.argv[1])['slug'](' Iced   COFFEE '))"
    expect(
      execFileSync(process.env.PULSE_DESKTOP_PYTHON || 'python3', ['-I', '-S', '-c', probe, join(project, files[0])], {
        env: {},
        encoding: 'utf8'
      }).trim()
    ).toBe('iced-coffee')
    if (inChat) {
      await expect(page.getByText(/tests\/test_slug.py.*3\/3/)).toBeVisible()
      if (process.env.WORK_SHOT) await page.screenshot({ path: process.env.WORK_SHOT, scale: 'css' })
      await page.keyboard.press('Meta+n')
      await expect(orb).toBeVisible({ timeout: 15000 })
      await expect(page.getByLabel('PULSE home')).toContainText('3/3')
      if (process.env.RETURN_SHOT) await page.screenshot({ path: process.env.RETURN_SHOT })
      return
    }
    await expect(page.getByLabel('PULSE home')).toContainText('3/3')
    await expect(page.getByLabel('PULSE home').locator('input, textarea')).toHaveCount(0)
    if (process.env.WORK_SHOT) await page.screenshot({ path: process.env.WORK_SHOT, scale: 'css' })
    const composer = page.locator('[data-slot="composer-root"] [contenteditable="true"]').first()
    await composer.fill('Pause background work')
    await composer.press('Enter')
    await expect(button('Resume')).toBeVisible()
    await composer.fill('Resume background work')
    await composer.press('Enter')
    await expect(button('Pause background work')).toBeVisible()
    await button('Pause background work').click()
    await expect(button('Resume')).toBeVisible()
    await page.reload()
    await waitForAppReady(fixture, 60000)
    await expect(button('Resume')).toBeVisible({ timeout: 15000 })
    expect(existsSync(join(sandbox.pulseHome, 'life', 'enabled'))).toBe(false)
  } finally {
    await fixture.cleanup()
  }
})
