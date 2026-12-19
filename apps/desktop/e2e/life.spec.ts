import { setupMockBackend, waitForAppReady, launchDesktop, buildAppEnv } from './fixtures'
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
    await page.getByText('Life', { exact: true }).first().click()
    await button('Enable Life').click()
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
      await reopened.page.getByText('Life', { exact: true }).first().click()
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
    await page.getByText('Life', { exact: true }).first().click()
    await button('Enable Life').click()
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
    await button('Brain').click()
    await expect(page.getByText('I prefer short testing updates in English.', { exact: true })).toBeVisible()
    await button('Projects').click()
    await button('Stop automatic work').click()
    await expect(button('Start automatic work')).toBeVisible()
  } finally {
    await fixture.cleanup()
  }
})
