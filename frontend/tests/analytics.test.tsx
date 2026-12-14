import { cleanup, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter } from 'react-router'
import { afterEach, expect, it, vi } from 'vitest'
import { get } from '../src/app/runtime'
import { AnalyticsPage } from '../src/analytics/page'

vi.mock('../src/app/runtime', () => ({ get: vi.fn(), session: { fetch: vi.fn() } }))
vi.mock('../src/analytics/charts', () => ({ default: () => null }))

afterEach(() => {
  cleanup()
  vi.clearAllMocks()
})

it('renders an empty academic history without a fabricated score and sends language filters', async () => {
  vi.mocked(get).mockResolvedValue({
    period: { start: '2026-09-16', end: '2026-12-14' },
    summary: {
      average_score: null,
      completed_attempts: 0,
      attempted_assignments: 0,
      solved_assignments: 0,
      published_assignments: 0,
    },
    recent: [],
    practice: [],
  })
  render(
    <MemoryRouter>
      <QueryClientProvider client={new QueryClient()}>
        <AnalyticsPage role="student" />
      </QueryClientProvider>
    </MemoryRouter>,
  )
  expect((await screen.findByText('Average best score')).parentElement?.textContent).toContain('—')
  expect(screen.getByText('No submissions in this period.')).toBeTruthy()
  expect(screen.getByText('No eligible practice assignments.')).toBeTruthy()
  await userEvent.selectOptions(screen.getByLabelText('Language'), 'c')
  await userEvent.click(screen.getByRole('button', { name: 'Apply filters' }))
  expect(
    vi
      .mocked(get)
      .mock.calls.some(([path]) => new URL(path, 'http://example.com').searchParams.get('language') === 'c'),
  ).toBe(true)
})
