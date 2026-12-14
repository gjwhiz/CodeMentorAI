import { expect, test } from '@playwright/test'
import { readFileSync } from 'node:fs'
import { join, login } from './helpers'

test('browser smoke signs in, restores a session, types in Monaco, grades, and downloads a report', async ({ page, context }) => {
  const data = JSON.parse(readFileSync('tmp/e2e/fixture.json', 'utf8'))
  await login(page, data.secondEmail, data.secondPassword)
  await expect(page.getByRole('heading', { name: 'Welcome, Riley' })).toBeVisible()
  expect((await context.cookies()).some(cookie => cookie.httpOnly && cookie.name.includes('refresh'))).toBe(true)
  await page.reload()
  await expect(page.getByRole('heading', { name: 'Welcome, Riley' })).toBeVisible()
  await join(page, 'Algorithms Lab', data.joinCodes['Algorithms Lab'])
  await page.getByRole('link', { name: /Sum a list/ }).click()
  await page.locator('.monaco-editor .view-lines').click()
  await page.keyboard.press('Control+a')
  await page.keyboard.press('Backspace')
  const source = 'print(0)'
  await page.keyboard.type(source)
  const response = page.waitForResponse(reply => reply.url().endsWith('/api/v1/submissions') && reply.request().method() === 'POST')
  await page.getByRole('button', { name: 'Submit code' }).click()
  const accepted = await response
  expect(accepted.status()).toBe(202)
  expect(accepted.request().postDataJSON().source_code).toBe(source)
  await expect(page.getByText('wrong answer', { exact: true }).first()).toBeVisible({timeout: 30000})
  await expect(page.getByText('General or execution-based guidance.')).toBeVisible()
  await page.getByRole('link', { name: 'My progress' }).click()
  await expect(page.locator('.metric').filter({ hasText: 'Completed attempts' })).toContainText('1')
  const downloading = page.waitForEvent('download')
  await page.getByRole('button', { name: 'Submission history CSV' }).click()
  expect(readFileSync((await (await downloading).path())!, 'utf8')).toContain('wrong_answer')
  await page.setViewportSize({ width: 390, height: 844 })
  await page.getByRole('button', { name: 'Open navigation' }).click()
  await expect(page.getByRole('navigation', { name: 'Workspace' })).toBeVisible()
})
