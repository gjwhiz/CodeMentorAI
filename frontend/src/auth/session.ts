import { ApiError, request } from '../api/client'
import type { User } from '../api/contracts'

type State = { kind: 'loading' | 'anonymous' | 'offline'; notice?: string } | { kind: 'authenticated'; user: User }
const COOKIE_LOCK = 'codementor-auth-cookie'
const UNCERTAIN = 'codementor-refresh-uncertain'
const EPOCH = 'codementor-session-change'

export function coordinate<T>(action: () => Promise<T>): Promise<T> {
  const locks = navigator.locks
  if (!locks) return Promise.reject(new Error('Use a current browser with secure-context support to sign in.'))
  return locks.request(COOKIE_LOCK, { signal: AbortSignal.timeout(20000) }, action)
}

export function createSession(clearCache: () => void) {
  let state: State = { kind: 'loading' }
  let token: string | undefined
  let generation = 0
  let pending: Promise<void> | undefined
  const listeners = new Set<() => void>()
  function publish(next: State) {
    state = next
    listeners.forEach((listener) => listener())
  }
  function clear(next: State = { kind: 'anonymous' }) {
    generation += 1
    token = undefined
    clearCache()
    publish(next)
  }
  function announce() {
    localStorage.setItem(EPOCH, crypto.randomUUID())
  }
  function invalidateFromOtherTab(event: StorageEvent) {
    if (event.key === EPOCH) clear({ kind: 'anonymous', notice: 'The session changed in another tab. Sign in or restore your session.' })
  }
  async function install(response: Response, epoch: number, expected?: string) {
    const { access_token } = await response.json() as { access_token: string }
    const user = await (await request('/auth/me', {}, access_token)).json() as User
    if (epoch !== generation) return
    if (expected && user.id !== expected) {
      clear({ kind: 'anonymous', notice: 'The signed-in account changed. Restore the current session to continue.' })
      return
    }
    token = access_token
    publish({ kind: 'authenticated', user })
  }
  function restore() {
    if (pending) return pending
    const epoch = generation
    const expected = state.kind === 'authenticated' ? state.user.id : undefined
    pending = coordinate(async () => {
      if (epoch !== generation) return
      if (localStorage.getItem(UNCERTAIN)) {
        clear({ kind: 'anonymous', notice: 'A previous session refresh was interrupted. Sign in again to continue.' })
        return
      }
      localStorage.setItem(UNCERTAIN, '1')
      try {
        const response = await request('/auth/refresh', { method: 'POST' }, undefined, true)
        localStorage.removeItem(UNCERTAIN)
        await install(response, epoch, expected)
      } catch (error) {
        if (error instanceof ApiError && error.status === 401) {
          localStorage.removeItem(UNCERTAIN)
          if (epoch === generation) clear()
        } else if (epoch === generation) {
          clear({ kind: 'offline', notice: 'Could not restore your session. Check the connection or sign in again.' })
        }
      }
    }).catch((error: Error) => {
      if (epoch === generation) clear({ kind: 'offline', notice: error.message })
    }).finally(() => { pending = undefined })
    return pending
  }
  return {
    getSnapshot: () => state,
    subscribe(listener: () => void) { listeners.add(listener); return () => { listeners.delete(listener) } },
    listen() {
      window.addEventListener('storage', invalidateFromOtherTab)
      return () => window.removeEventListener('storage', invalidateFromOtherTab)
    },
    restore,
    async login(email: string, password: string) {
      await coordinate(async () => {
        const response = await request('/auth/login', {
          method: 'POST', body: JSON.stringify({ email, password }),
        }, undefined, true)
        clear()
        localStorage.removeItem(UNCERTAIN)
        announce()
        await install(response, generation)
      })
    },
    async changePassword(current_password: string, new_password: string) {
      const supplied = token
      await coordinate(async () => {
        if (!supplied || token !== supplied) throw new ApiError(401, 'authentication_failed')
        await request('/auth/change-password', {
          method: 'POST', body: JSON.stringify({ current_password, new_password }),
        }, supplied, true)
        clear({ kind: 'anonymous', notice: 'Password updated. Sign in with your new password.' })
        announce()
      })
    },
    async logout() {
      await coordinate(async () => {
        try {
          await request('/auth/logout', { method: 'POST' }, undefined, true)
          localStorage.removeItem(UNCERTAIN)
          clear()
        } catch (error) {
          localStorage.setItem(UNCERTAIN, '1')
          clear({ kind: 'anonymous', notice: 'Signed out here. The server could not confirm session revocation.' })
          void error
        } finally {
          announce()
        }
      })
    },
    async fetch(path: string, options?: RequestInit) {
      const before = token
      const epoch = generation
      if (!before) throw new ApiError(401, 'authentication_failed')
      async function scopedRequest(access: string) {
        const response = await request(path, options, access)
        if (generation !== epoch) throw new ApiError(401, 'authentication_failed')
        return response
      }
      try {
        return await scopedRequest(before)
      } catch (error) {
        if (!(error instanceof ApiError) || error.status !== 401 || options?.signal?.aborted) throw error
        if (generation === epoch && token === before) await restore()
        if (!token || generation !== epoch) throw error
        try {
          return await scopedRequest(token)
        } catch (retry) {
          if (retry instanceof ApiError && retry.status === 401 && generation === epoch) clear()
          throw retry
        }
      }
    },
  }
}
