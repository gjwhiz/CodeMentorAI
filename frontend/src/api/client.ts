const messages: Record<string, string> = {
  authentication_failed: 'Sign-in failed or your session expired. Check your credentials and try again.',
  password_change_required: 'Change your temporary password to continue.',
  join_code_unavailable: 'This join code is invalid, expired, or no longer available.',
  submission_deadline: 'The deadline for this assignment has passed.',
  submission_archived: 'This assignment is closed to submissions.',
  submission_version_changed: 'A new version was published. Open the current assignment before submitting again.',
  submission_limit: 'You have reached the submission limit. Wait for a grading result or try again shortly.',
  grading_queue_full: 'The grading queue is full. Wait a moment before retrying.',
  idempotency_conflict: 'This request key already belongs to a different submission.',
  request_too_large: 'The request is too large. Reduce the amount of source code and try again.',
}
export class ApiError extends Error {
  constructor(readonly status: number, readonly code: string, readonly retryAfter: string | null = null) {
    super(messages[code] ?? ({
      0: 'The server could not be reached. Check your connection and try again.',
      401: 'Your session has expired. Sign in again.',
      403: 'You do not have permission to access this item.',
      404: 'This item is missing or you no longer have access.',
      413: 'The request exceeds the size limit.',
      422: 'Some values were rejected. Check your entries and try again.',
      429: 'Too many requests. Wait a moment and try again.',
    } as Record<number, string>)[status] ?? 'The server could not complete the request. Try again shortly.')
  }
}

export async function request(path: string, options: RequestInit = {}, token?: string, browserAuth = false) {
  const headers = new Headers(options.headers)
  if (options.body) headers.set('Content-Type', 'application/json')
  if (token) headers.set('Authorization', `Bearer ${token}`)
  if (browserAuth) headers.set('X-CSRF-Protection', '1')
  const timeout = AbortSignal.timeout(15000)
  const signal = options.signal ? AbortSignal.any([options.signal, timeout]) : timeout
  let response: Response
  try {
    response = await fetch(`/api/v1${path}`, {
      ...options, headers, signal, credentials: browserAuth ? 'same-origin' : 'omit',
      cache: 'no-store', redirect: 'error',
    })
  } catch (error) {
    if (options.signal?.aborted) throw error
    throw new ApiError(0, 'network')
  }
  if (!response.ok) {
    const body = await response.json().catch(() => null)
    throw new ApiError(response.status, body?.error?.code ?? 'request_failed', response.headers.get('Retry-After'))
  }
  return response
}
