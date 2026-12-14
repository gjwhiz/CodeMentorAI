import {expect, type Page} from '@playwright/test'
export async function login(page: Page, email: string, password: string) {
  await page.goto('/login')
  await page.getByLabel('Email address').fill(email)
  await page.getByLabel('Password', { exact: true }).fill(password)
  await page.getByRole('button', { name: 'Sign in', exact: true }).click()
}
export async function join(page: Page, name: string, code: string) {
  await page.getByRole('link', { name: 'Classrooms', exact: true }).click()
  await page.getByLabel('Join code').fill(code)
  await page.getByRole('button', { name: 'Join classroom' }).click()
  await expect(page.getByRole('heading', { name })).toBeVisible()
}
export async function editAndSubmit(page: Page, code: string, simulateLostResponse = false) {
  const editor = page.getByRole('textbox', { name: 'Source code' })
  await expect(editor).toBeAttached()
  await page.locator('.monaco-editor .view-lines').click()
  await page.keyboard.press('ControlOrMeta+a')
  if (code.includes('\n')) {
    await page.context().grantPermissions(['clipboard-read', 'clipboard-write'])
    await page.evaluate(source => navigator.clipboard.writeText(source), code)
    await page.keyboard.press('ControlOrMeta+v')
  } else {
    await page.keyboard.insertText(code)
  }
  await expect(page.getByRole('button', { name: 'Submit code' })).toBeEnabled()
  let submittedKey: string | undefined
  if (simulateLostResponse) {
    await page.route('**/api/v1/submissions', async route => {
      expect(route.request().postDataJSON().source_code).toBe(code)
      submittedKey = route.request().headers()['idempotency-key']
      const accepted = await route.fetch()
      expect(accepted.status()).toBe(202)
      await route.abort('failed')
    }, { times: 1 })
    await page.getByRole('button', { name: 'Submit code' }).click()
    await expect(page.getByRole('button', { name: 'Retry submission' })).toBeEnabled()
  }
  const accepted = page.waitForResponse(response => response.url().endsWith('/api/v1/submissions') && response.request().method() === 'POST')
  await page.getByRole('button', { name: simulateLostResponse ? 'Retry submission' : 'Submit code' }).click()
  const reply = await accepted
  expect(reply.status()).toBe(202)
  expect(reply.request().postDataJSON().source_code).toBe(code)
  if (simulateLostResponse) {
    expect(submittedKey).toBeTruthy()
    expect(reply.request().headers()['idempotency-key']).toBe(submittedKey)
  }
  await expect(page.getByRole('heading', { name: 'Grading result' })).toBeVisible()
  await expect(page.getByText('completed', { exact: true })).toBeVisible({ timeout: 30000 })
}
