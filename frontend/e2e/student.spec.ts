import { expect, test, type Page } from '@playwright/test'
import { readFileSync } from 'node:fs'

interface Fixture {
  email: string; password: string; newPassword: string
  teacherEmail: string; teacherPassword: string; joinCodes: Record<string, string>
}
const fixture = () => JSON.parse(readFileSync('tmp/e2e/fixture.json', 'utf8')) as Fixture
const wrongPython = 'a=list(map(int,input().split()))\ns=5\nfor x in a:\n    s+=x\nprint(s)'
const correctC = '#include <stdio.h>\nint main(void) { int n; scanf("%d", &n); printf("%d\\n", 2*n); }'

async function login(page: Page, email: string, password: string) {
  await page.goto('/login')
  await page.getByLabel('Email address').fill(email)
  await page.getByLabel('Password', { exact: true }).fill(password)
  await page.getByRole('button', { name: 'Sign in', exact: true }).click()
}
async function join(page: Page, name: string, code: string) {
  await page.getByRole('link', { name: 'Classrooms', exact: true }).click()
  await page.getByLabel('Join code').fill(code)
  await page.getByRole('button', { name: 'Join classroom' }).click()
  await expect(page.getByRole('heading', { name })).toBeVisible()
}
async function editAndSubmit(page: Page, code: string, simulateLostResponse = false) {
  const editor = page.getByRole('textbox', { name: 'Source code' })
  await expect(editor).toBeAttached()
  await page.locator('.monaco-editor .view-lines').click()
  await page.keyboard.press('ControlOrMeta+a')
  await page.keyboard.insertText(code)
  await expect(page.getByRole('button', { name: 'Submit code' })).toBeEnabled()
  let submittedKey: string | undefined
  if (simulateLostResponse) {
    await page.route('**/api/v1/submissions', async route => {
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
  if (simulateLostResponse) {
    expect(submittedKey).toBeTruthy()
    expect(reply.request().headers()['idempotency-key']).toBe(submittedKey)
  }
  await expect(page.getByRole('heading', { name: 'Grading result' })).toBeVisible()
  await expect(page.getByText('completed', { exact: true })).toBeVisible({ timeout: 30000 })
}
test('student completes password change, enrolment and Python/C grading with progressive hints', async ({ page, context }) => {
  const data = fixture()
  const errors: string[] = []
  page.on('pageerror', error => errors.push(error.message))
  await login(page, data.email, data.password)
  await expect(page.getByRole('heading', { name: 'Change password' })).toBeVisible()
  await page.goto('/classrooms')
  await expect(page).toHaveURL(/change-password$/)
  await page.getByLabel('Current password').fill(data.password)
  await page.getByLabel('New password', { exact: true }).fill(data.newPassword)
  await page.getByLabel('Confirm new password').fill(data.newPassword)
  await page.getByRole('button', { name: 'Update password' }).click()
  await expect(page.getByText('Password updated.', { exact: false })).toBeVisible()
  await login(page, data.email, data.newPassword)
  await expect(page.getByRole('heading', { name: 'Welcome, Avery' })).toBeVisible()
  expect((await context.cookies()).some(cookie => cookie.httpOnly && cookie.name.includes('refresh'))).toBe(true)
  expect(await page.evaluate(() => [...Object.keys(localStorage), ...Object.keys(sessionStorage)]
    .some(key => /token|password/i.test(key)))).toBe(false)
  await expect(page.getByText('You have not joined a classroom yet.')).toHaveCount(0)
  await page.getByRole('link', { name: 'Classrooms', exact: true }).click()
  await expect(page.getByText('You have not joined a classroom yet.')).toBeVisible()
  await page.getByLabel('Join code').fill('THIS-IS-NOT-A-CODE')
  await page.getByRole('button', { name: 'Join classroom' }).click()
  await expect(page.getByRole('alert')).toContainText('invalid, expired')
  await join(page, 'Algorithms Lab', data.joinCodes['Algorithms Lab'])
  await page.screenshot({ path: 'tmp/e2e/classroom.png', fullPage: true })
  await page.getByRole('link', { name: /Sum a list/ }).click()
  await expect(page.getByRole('heading', { name: 'Sum a list' })).toBeVisible()
  await editAndSubmit(page, wrongPython, true)
  await expect(page.getByText('0%', { exact: true })).toBeVisible()
  await expect(page.getByText('Advisory diagnosis.', { exact: false })).toBeVisible({ timeout: 30000 })
  await expect(page.getByRole('heading', { name: 'Hint 1' })).toBeVisible()
  await page.getByRole('button', { name: 'Show hint 2' }).click()
  await expect(page.getByRole('heading', { name: 'Hint 2' })).toBeVisible()
  await page.getByRole('button', { name: 'Show hint 3' }).click()
  await expect(page.getByRole('heading', { name: 'Hint 3' })).toBeVisible()
  await expect(page.getByText('20 17244', { exact: false })).toHaveCount(0)
  await expect(page.getByText('17264', { exact: false })).toHaveCount(0)
  await page.evaluate(() => window.scrollTo(0, 0))
  await page.screenshot({ path: 'tmp/e2e/workspace.png', fullPage: true })

  // Both tabs restore against the same rotating refresh cookie concurrently.
  const second = await context.newPage()
  await Promise.all([page.reload(), second.goto('/')])
  await expect(page.getByRole('heading', { name: 'Sum a list' })).toBeVisible()
  await expect(second.getByRole('heading', { name: 'Welcome, Avery' })).toBeVisible()
  await second.close()

  await page.getByRole('link', { name: '← Classroom' }).click()
  await page.getByRole('link', { name: /Double an integer/ }).click()
  await editAndSubmit(page, correctC)
  await expect(page.getByText('100%', { exact: true })).toBeVisible()
  await expect(page.getByText('All tests passed. No debugging hint is needed.')).toBeVisible()
  await join(page, 'Practice Lab', data.joinCodes['Practice Lab'])
  await page.getByRole('link', { name: /Practice sum/ }).click()
  await editAndSubmit(page, wrongPython)
  await expect(page.getByText('General or execution-based guidance.')).toBeVisible({ timeout: 30000 })
  await expect(page.getByText('Advisory diagnosis.', { exact: false })).toHaveCount(0)
  await page.getByRole('link', { name: 'Submissions', exact: true }).click()
  await expect(page.getByRole('heading', { name: 'Submission history' })).toBeVisible()
  await expect(page.getByRole('link', { name: /Double an integer/ })).toContainText('100%')
  await expect(page.getByRole('link', { name: /Sum a list/ })).toHaveCount(1)
  await page.setViewportSize({ width: 390, height: 844 })
  await page.getByRole('button', { name: 'Open navigation' }).click()
  await expect(page.getByRole('navigation', { name: 'Workspace' })).toBeVisible()
  await page.getByRole('button', { name: 'Close navigation menu', exact: true }).click()
  await page.screenshot({ path: 'tmp/e2e/mobile-history.png', fullPage: true })
  await page.getByRole('button', { name: 'Switch to dark theme' }).click()
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark')
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true)
  await page.getByRole('button', { name: 'Sign out' }).click()
  await expect(page.getByRole('heading', { name: 'Sign in' })).toBeVisible()
  await page.goto('/submissions')
  await expect(page.getByRole('heading', { name: 'Sign in' })).toBeVisible()
  expect(errors).toEqual([])
})

test('teacher role shell blocks student routes', async ({ page }) => {
  const data = fixture()
  await login(page, data.teacherEmail, data.teacherPassword)
  await expect(page.getByRole('heading', { name: 'Teacher workspace' })).toBeVisible()
  await page.goto('/classrooms')
  await expect(page.getByRole('heading', { name: 'Access denied' })).toBeVisible()
})
