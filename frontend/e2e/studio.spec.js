import { test, expect } from '@playwright/test'
import AxeBuilder from '@axe-core/playwright'

test('studio templates, section drag, autosave, approval and both exports', async ({ page }, testInfo) => {
  const versionName = `Studio browser version ${testInfo.repeatEachIndex}`
  await page.goto('/login')
  await page.getByLabel('Email').fill('candidate@example.com')
  await page.getByLabel('Password', { exact: true }).fill('Example-password-123')
  await page.getByRole('button', { name: 'Sign in', exact: true }).click()
  await expect(page).not.toHaveURL(/\/login/)
  await page.goto('/resume-ai')
  await page.getByLabel('Job description', { exact: true }).fill('Python developer building reliable APIs with FastAPI and SQL. Docker required.')
  await page.getByRole('button', { name: 'Preview draft', exact: true }).click()
  await page.getByRole('button', { name: 'Analyze job requirements', exact: true }).click()
  await expect(page.getByRole('region', { name: 'Job requirement coverage' })).toContainText('No evidence found')
  const studio = page.getByRole('region', { name: 'Resume template studio' })
  await expect(studio.getByRole('button', { name: /ATS-friendly structure/ })).toHaveCount(9)
  await studio.getByRole('button', { name: /Executive Blue/ }).click()
  await page.getByRole('button', { name: 'Undo edit', exact: true }).click()
  await expect(studio.getByRole('button', { name: /Modern Professional/ })).toHaveAttribute('aria-pressed', 'true')
  await page.getByRole('button', { name: 'Redo edit', exact: true }).click()
  await expect(studio.getByRole('button', { name: /Executive Blue/ })).toHaveAttribute('aria-pressed', 'true')
  for (const [template, label] of [
    ['executive_two_column', 'Executive Two-Column'],
    ['professional_single_column_ats', 'Professional Single-Column ATS'],
    ['elegant_professional_sidebar', 'Elegant Professional Sidebar'],
  ]) {
    await studio.getByRole('button', { name: new RegExp(label) }).click()
    const render = page.waitForResponse(response => response.url().endsWith('/resume-versions/preview.pdf') && response.request().method() === 'POST')
    await page.getByRole('button', { name: 'Refresh preview', exact: true }).click()
    const rendered = await render
    expect(rendered.status(), `${template} authoritative preview`).toBe(200)
    expect((await rendered.body()).subarray(0, 4).toString()).toBe('%PDF')
  }
  await page.getByLabel('Page size', { exact: true }).selectOption('Letter')
  await page.getByLabel('Resume font', { exact: true }).selectOption('serif')
  await studio.getByRole('list', { name: 'Reorder resume sections' }).scrollIntoViewIfNeeded()
  const handles = studio.getByRole('button', { name: /^Reorder /  })
  const first = await handles.first().getAttribute('aria-label')
  await handles.first().dragTo(studio.locator('[data-section-order]').nth(1))
  await expect(handles.nth(1)).toHaveAttribute('aria-label', first)
  await page.getByLabel('Saved version name').fill(versionName)
  const save = page.waitForResponse(r => r.url().endsWith('/resume-versions') && r.request().method() === 'POST')
  await page.getByRole('button', { name: 'Save named version', exact: true }).click()
  const saved = await save
  expect(saved.status()).toBe(201)
  const version = await saved.json()
  expect(version.content.design.page_size).toBe('Letter')
  const row = page.getByRole('listitem').filter({ hasText: versionName })
  await row.getByRole('button', { name: 'Edit draft', exact: true }).click()
  await page.getByLabel('Autosave while editing an existing draft').check()
  const autosave = page.waitForResponse(r => r.url().endsWith(`/resume-versions/${version.id}`) && r.request().method() === 'PUT')
  await page.getByLabel('Resume font size', { exact: true }).fill('12')
  expect((await autosave).status()).toBe(200)
  await page.reload()
  await row.getByRole('button', { name: 'Edit draft', exact: true }).click()
  await expect(page.getByLabel('Resume font size', { exact: true })).toHaveValue('12')
  await expect(page.getByLabel('Page size', { exact: true })).toHaveValue('Letter')
  await expect(studio.getByRole('button', { name: /Executive Blue/ })).toHaveAttribute('aria-pressed', 'true')
  for (const width of [320, 375, 390, 768, 1024, 1280, 1440, 1920]) {
    await page.setViewportSize({ width, height: 900 })
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true)
  }
  const accessibility = await new AxeBuilder({ page }).include('.studio-workspace').withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa']).analyze()
  expect(accessibility.violations).toEqual([])
  await page.getByRole('button', { name: 'Update draft', exact: true }).click()
  await expect(page.getByRole('button', { name: 'Update draft', exact: true })).toHaveCount(0)
  page.once('dialog', dialog => dialog.accept())
  await row.getByRole('button', { name: 'Candidate approve', exact: true }).click()
  for (const format of ['PDF', 'DOCX']) {
    const download = page.waitForEvent('download')
    await row.getByRole('button', { name: `Export ${format}`, exact: true }).click()
    expect((await download).suggestedFilename()).toMatch(new RegExp(`\\.${format.toLowerCase()}$`))
  }
  await expect(row.getByRole('button', { name: 'Edit draft' })).toHaveCount(0)
})

