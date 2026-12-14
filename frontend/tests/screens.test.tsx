import { cleanup, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router'
import { afterEach, expect, it, vi } from 'vitest'
import { App } from '../src/app/App'
import { LoginPage } from '../src/auth/screens'
import { Empty, Problem } from '../src/components/ui'
import { ApiError } from '../src/api/client'

const fake = vi.hoisted(() => ({
  state: { kind: 'anonymous' } as Record<string, unknown>,
  login: vi.fn(),
}))

vi.mock('../src/app/runtime', () => ({
  session: {
    getSnapshot: () => fake.state,
    subscribe: () => () => undefined,
    login: fake.login,
    listen: () => () => undefined,
    restore: vi.fn(),
  },
}))

afterEach(() => { cleanup(); fake.login.mockReset(); fake.state = { kind: 'anonymous' } })

it('submits login credentials and reports invalid credentials with structured wording', async () => {
  const user = userEvent.setup()
  fake.login.mockRejectedValueOnce(new ApiError(401, 'authentication_failed'))
  render(<MemoryRouter><LoginPage /></MemoryRouter>)
  await user.type(screen.getByLabelText('Email address'), 'student@example.com')
  await user.type(screen.getByLabelText('Password', { exact: true }), 'disposable-test-value')
  await user.click(screen.getByRole('button', { name: 'Sign in' }))
  expect(fake.login).toHaveBeenCalledWith('student@example.com', 'disposable-test-value')
  expect((await screen.findByRole('alert')).textContent).toContain('Sign-in failed')
})

it('routes a temporary-password account away from protected classrooms', async () => {
  fake.state = { kind: 'authenticated', user: { id: 's', full_name: 'Student', role: 'student', must_change_password: true } }
  render(<MemoryRouter initialEntries={['/classrooms']}><App /></MemoryRouter>)
  expect(await screen.findByRole('heading', { name: 'Change password' })).toBeTruthy()
  expect(screen.queryByRole('heading', { name: 'Classrooms' })).toBeNull()
})

it('renders an empty state and a safe infrastructure message', () => {
  render(<><Empty text="No assignments available." /><Problem error={new ApiError(503, 'private_details')} /></>)
  expect(screen.getByText('No assignments available.')).toBeTruthy()
  expect(screen.getByRole('alert').textContent).not.toContain('private_details')
})
