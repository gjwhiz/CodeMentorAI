import { afterEach, expect, it, vi } from 'vitest'
import { cleanup, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes } from 'react-router'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { UserPage } from '../src/staff/accounts'
import { Builder } from '../src/staff/builder'
import { get, session } from '../src/app/runtime'
import { listPath } from '../src/staff/shared'

const state = vi.hoisted(() => ({ kind: 'authenticated', user: { role: 'admin' } }))
vi.mock('../src/app/runtime', () => ({
  get: vi.fn(),
  session: { getSnapshot: () => state, subscribe: () => () => {}, fetch: vi.fn() },
}))
afterEach(() => {
  cleanup()
  vi.clearAllMocks()
  vi.restoreAllMocks()
})
function show(path: string, route: string, element: React.ReactNode) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[path]}>
        <Routes>
          <Route path={route} element={element} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  )
}
it('encodes literal search and preserves pagination and classroom scope', () => {
  const url = new URL(listPath('/submissions', 20, 'a+b&c', { classroom_id: 'room' }), 'http://localhost')
  expect(Object.fromEntries(url.searchParams)).toEqual({
    limit: '20',
    offset: '20',
    q: 'a+b&c',
    classroom_id: 'room',
  })
})
it('cancelled deactivation and reset do not send a request', async () => {
  vi.mocked(get).mockResolvedValue({
    id: 'u',
    full_name: 'Ada',
    email: 'learner@example.com',
    role: 'student',
    is_active: true,
    must_change_password: true,
  })
  const confirm = vi.spyOn(window, 'confirm').mockReturnValue(false)
  show('/manage/accounts/u', '/manage/accounts/:userId', <UserPage />)
  const user = userEvent.setup()
  await user.click(await screen.findByRole('button', { name: 'Deactivate account' }))
  await user.type(screen.getByLabelText('New temporary password'), 'a disposable test phrase')
  await user.click(screen.getByRole('button', { name: 'Reset password' }))
  expect(confirm).toHaveBeenCalledTimes(2)
  expect(session.fetch).not.toHaveBeenCalled()
})
it('administrator can inspect a draft without editing or publishing it', async () => {
  const v = {
    title: 'Arithmetic',
    id: 'a',
    version_id: 'v',
    classroom_id: 'r',
    number: 1,
    status: 'draft',
    tags: [],
    language: 'python',
    references: [],
    test_cases: [],
  }
  vi.mocked(get).mockImplementation(async (path: string) =>
    path.includes('versions?') ? [v] : path.includes('assignments') ? v : { id: 'r', name: 'Workshop' },
  )
  show('/manage/r/a', '/manage/:roomId/:assignmentId', <Builder />)
  expect(((await screen.findByLabelText('Title')) as HTMLInputElement).closest('fieldset')?.disabled).toBe(
    true,
  )
  expect(screen.queryByRole('button', { name: 'Save problem' })).toBeNull()
  await userEvent.click(screen.getByRole('button', { name: 'Publication' }))
  expect(await screen.findByRole('heading', { name: 'Publication checklist' })).toBeTruthy()
  expect(screen.queryByRole('button', { name: 'Validate references' })).toBeNull()
  expect(screen.queryByRole('button', { name: 'Publish version' })).toBeNull()
})
