import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { AssignmentDetails } from '../src/api/contracts'
import { createSession } from '../src/auth/session'
import { makeAttempt } from '../src/features/assignments'
import { pollGrade, projectResults } from '../src/features/submissions'

function json(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } })
}
const user = { id: 'demo', role: 'student', full_name: 'Avery Student', must_change_password: false }
const token = 'memory-only-test-fixture'
const signedIn = () => json({ access_token: token })

describe('browser session orchestration', () => {
  beforeEach(() => {
    localStorage.clear()
    let jobs: Promise<unknown> = Promise.resolve()
    Object.defineProperty(navigator, 'locks', { configurable: true, value: {
      request: (_name: string, _options: unknown, task: () => Promise<unknown>) => {
        const next = jobs.then(task)
        jobs = next.catch(() => undefined)
        return next
      },
    } })
  })
  afterEach(() => vi.unstubAllGlobals())

  it('coalesces within a tab and serializes rotation between tabs', async () => {
    let active = 0, maxActive = 0, rotations = 0
    const fetch = vi.fn(async (url: string, options: RequestInit) => {
      if (url.endsWith('/refresh')) {
        expect(new Headers(options.headers).get('X-CSRF-Protection')).toBe('1')
        expect(options.credentials).toBe('same-origin')
        active++; rotations++; maxActive = Math.max(maxActive, active)
        await new Promise(resolve => setTimeout(resolve, 8))
        active--
        return signedIn()
      }
      expect(new Headers(options.headers).get('Authorization')).toBe(`Bearer ${token}`)
      return json(user)
    })
    vi.stubGlobal('fetch', fetch)
    const first = createSession(vi.fn())
    const second = createSession(vi.fn())
    await Promise.all([first.restore(), first.restore(), second.restore()])
    expect(rotations).toBe(2)
    expect(maxActive).toBe(1)
    expect(first.getSnapshot()).toEqual({ kind: 'authenticated', user })
    expect(second.getSnapshot()).toEqual({ kind: 'authenticated', user })
    expect(JSON.stringify(localStorage)).not.toContain(token)
  })

  it('blocks replay after a lost refresh response until an explicit login', async () => {
    const fetch = vi.fn(async (url: string) => {
      if (url.endsWith('/refresh')) throw new Error('network')
      if (url.endsWith('/login')) return signedIn()
      return json(user)
    })
    vi.stubGlobal('fetch', fetch)
    const first = createSession(vi.fn())
    await first.restore()
    expect(first.getSnapshot().kind).toBe('offline')
    const second = createSession(vi.fn())
    await second.restore()
    expect(second.getSnapshot().kind).toBe('anonymous')
    expect(fetch.mock.calls.filter(([path]) => path.endsWith('/refresh'))).toHaveLength(1)
    await second.login('avery@example.com', 'fixture')
    expect(second.getSnapshot().kind).toBe('authenticated')
  })

  it('clears protected state on logout and does not retry indefinitely on 401', async () => {
    const clear = vi.fn()
    let protectedCalls = 0
    vi.stubGlobal('fetch', vi.fn(async (url: string) => {
      if (url.endsWith('/me')) return json(user)
      if (url.endsWith('/logout')) return new Response(null, { status: 204 })
      if (url.endsWith('/refresh') || url.endsWith('/login')) return signedIn()
      protectedCalls++
      return json({}, 401)
    }))
    const session = createSession(clear)
    await session.login('avery@example.com', 'fixture')
    await expect(session.fetch('/classrooms')).rejects.toMatchObject({ status: 401 })
    expect(protectedCalls).toBe(2)
    expect(session.getSnapshot().kind).toBe('anonymous')
    await session.login('avery@example.com', 'fixture')
    const before = clear.mock.calls.length
    await session.logout()
    expect(clear).toHaveBeenCalledTimes(before + 1)
    expect(session.getSnapshot().kind).toBe('anonymous')
  })
})

it('creates a stable retry payload bound to the displayed version', () => {
  const item = { id: 'assignment', classroom_id: 'room', version_id: 'version', language: 'c' } as AssignmentDetails
  const attempt = makeAttempt(item, 'int main() {}', 'stable-key')
  expect(attempt).toEqual({ key: 'stable-key', body: {
    assignment_id: 'assignment', classroom_id: 'room', expected_version_id: 'version',
    language: 'c', source_code: 'int main() {}',
  } })
  expect(makeAttempt(item, 'int main() {}', attempt.key)).toEqual(attempt)
})

it('polls active grades only and stops on errors', () => {
  expect(pollGrade('queued')).toBe(1200)
  expect(pollGrade('running')).toBe(1200)
  expect(pollGrade('completed')).toBe(false)
  expect(pollGrade('failed')).toBe(false)
  expect(pollGrade('queued', new Error())).toBe(false)
})

it('drops hidden-labelled rows and never projects raw evidence or references', () => {
  const wire = { id: 's', status: 'completed', references: ['secret'],
    cases: [{ position: 1, input: 'safe', expected_output: 'hint', verdict: 'passed' as const, stdout: 'secret' },
      { position: 2, input: 'secret', expected_output: 'secret', verdict: 'passed' as const, visibility: 'hidden' }],
  }
  const result = projectResults(wire)
  expect(result.cases).toEqual([{ position: 1, input: 'safe', expected_output: 'hint', verdict: 'passed' }])
  expect(JSON.stringify(result)).not.toContain('secret')
})
