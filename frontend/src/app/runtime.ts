import { QueryClient } from '@tanstack/react-query'
import { ApiError } from '../api/client'
import { createSession } from '../auth/session'

export const queryClient = new QueryClient({
  defaultOptions: { queries: {
    staleTime: 10000,
    retry: (attempt, error) => attempt < 1 && error instanceof ApiError && (error.status === 0 || error.status >= 500),
  } },
})
export const session = createSession(() => {
  void queryClient.cancelQueries()
  queryClient.clear()
})
export async function get<T>(path: string, signal?: AbortSignal): Promise<T> {
  return (await session.fetch(path, { signal })).json() as Promise<T>
}
export async function post<T>(path: string, body: unknown): Promise<T> {
  return (await session.fetch(path, { method: 'POST', body: JSON.stringify(body) })).json() as Promise<T>
}
