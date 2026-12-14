import { expect, test } from '@playwright/test'
import { readFileSync } from 'node:fs'

import { login, join, editAndSubmit } from './helpers'

interface Fixture {
  email: string
  password: string
  newPassword: string
  secondEmail: string
  secondPassword: string
  teacherEmail: string
  teacherPassword: string
  joinCodes: Record<string, string>
}
const fixture = () => JSON.parse(readFileSync('tmp/e2e/fixture.json', 'utf8')) as Fixture
const wrongPython = 'a=list(map(int,input().split()))\ns=5\nfor x in a:\n    s+=x\nprint(s)'
const correctC = '#include <stdio.h>\nint main(void) { int n; scanf("%d", &n); printf("%d\\n", 2*n); }'

test('student completes password change, enrolment and Python/C grading with progressive hints', async ({
  page,
  context,
  browser,
}) => {
  const data = fixture()
  const errors: string[] = []
  page.on('pageerror', (error) => errors.push(error.message))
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
  expect((await context.cookies()).some((cookie) => cookie.httpOnly && cookie.name.includes('refresh'))).toBe(
    true,
  )
  expect(
    await page.evaluate(() =>
      [...Object.keys(localStorage), ...Object.keys(sessionStorage)].some((key) =>
        /token|password/i.test(key),
      ),
    ),
  ).toBe(false)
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
  await page.getByRole('link', { name: 'My progress' }).click()
  await expect(page.getByRole('heading', { name: 'My progress' })).toBeVisible()
  await expect(page.getByText('Average best score').locator('..')).toContainText('33.3%')
  await expect(page.getByText('Completed attempts').locator('..')).toContainText('3')
  await expect(page.getByText('Solved assignments').locator('..')).toContainText('1')
  await expect(page.getByText(/Practice iteration, where observed scores/)).toHaveCount(2)
  const historyDownload = page.waitForEvent('download')
  await page.getByRole('button', { name: 'Submission history CSV' }).click()
  const downloaded = await historyDownload
  const history = readFileSync((await downloaded.path())!, 'utf8')
  expect(history).toContain('assignment_id,version_id')
  expect(history.trim().split(/\r?\n/)).toHaveLength(4)
  expect(history).not.toContain('17244')
  await page.screenshot({ path: 'tmp/e2e/student-progress.png', fullPage: true })
  const learner = await browser.newPage()
  const teacherPage = await browser.newPage()
  try {
    await login(learner, data.secondEmail, data.secondPassword)
    await expect(learner.getByRole('heading', { name: 'Welcome, Riley' })).toBeVisible()
    await join(learner, 'Algorithms Lab', data.joinCodes['Algorithms Lab'])
    await learner.getByRole('link', { name: /Sum a list/ }).click()
    await editAndSubmit(learner, 'print(sum(map(int,input().split())))')
    await expect(learner.getByText('100%', { exact: true })).toBeVisible()
    await login(teacherPage, data.teacherEmail, data.teacherPassword)
    await expect(teacherPage.getByRole('heading', { name: 'Teacher workspace' })).toBeVisible()
    await teacherPage.getByRole('link', { name: 'Classroom analytics' }).click()
    await teacherPage.getByLabel('Classroom', { exact: true }).selectOption({ label: 'Algorithms Lab' })
    await teacherPage.getByRole('button', { name: 'Apply filters' }).click()
    await expect(teacherPage.locator('.metric').filter({ hasText: 'Average best score' })).toContainText(
      '66.7%',
    )
    await expect(teacherPage.getByText('Active students').locator('..')).toContainText('2')
    await expect(teacherPage.getByRole('rowheader', { name: 'Riley Student' })).toBeVisible()
    await expect(teacherPage.getByText('Participation 75.0% · Completion 50.0%')).toBeVisible()
    const pendingReport = teacherPage.waitForEvent('download')
    await teacherPage.getByRole('button', { name: 'Student performance CSV' }).click()
    const report = readFileSync((await (await pendingReport).path())!, 'utf8')
    expect(report).toMatch(/Riley Student,1,1,100/)
    expect(report).toMatch(/Avery Student,2,1,50/)
    await teacherPage.getByLabel('Language', { exact: true }).selectOption('c')
    await teacherPage.getByRole('button', { name: 'Apply filters' }).click()
    await expect(teacherPage.locator('.metric').filter({ hasText: 'Average best score' })).toContainText(
      '100.0%',
    )
    await teacherPage.screenshot({ path: 'tmp/e2e/teacher-analytics.png', fullPage: true })
  } finally {
    await learner.close()
    await teacherPage.close()
  }
  await join(page, 'Algorithms Lab', data.joinCodes['Algorithms Lab'])
  await page.getByRole('link', { name: /Sum a list/ }).click()
  const corrected = 'print(sum(map(int,input().split())))'
  await editAndSubmit(page, corrected)
  await expect(page.getByText('100%', { exact: true })).toBeVisible()
  await page.getByRole('link', { name: 'My progress' }).click()
  await expect(page.locator('.metric').filter({ hasText: 'Average best score' })).toContainText('66.7%')
  await expect(page.locator('.metric').filter({ hasText: 'Solved assignments' })).toContainText('2')
  await expect(
    page.locator('.staff-row').filter({ hasText: 'iteration' }).filter({ hasText: '2 assignments' }),
  ).toContainText('50.0%')
  await expect(
    page.getByRole('link', { name: /Sum a list.*General practice|Sum a list.*Practice iteration/ }),
  ).toHaveCount(0)
  await page.getByRole('link', { name: 'Submissions', exact: true }).click()
  await expect(page.getByRole('heading', { name: 'Submission history' })).toBeVisible()
  await expect(page.getByRole('link', { name: /Double an integer/ })).toContainText('100%')
  await expect(page.getByRole('link', { name: /Sum a list/ })).toHaveCount(2)
  await page.getByRole('link', { name: /Sum a list.*passed/ }).click()
  await page.getByRole('button', { name: 'View submitted source' }).click()
  await expect(page.getByLabel('Read-only submitted source')).toHaveText(corrected)
  await page.getByRole('link', { name: '← Submission history' }).click()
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
