import { useRef, useState, type FormEvent, type ReactNode } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { get, session } from '../app/runtime'
import { Pending, Problem } from '../components/ui'
import { useSession } from '../auth/screens'
import { MAX_PASSWORD_LENGTH, MIN_NEW_PASSWORD_LENGTH } from '../auth/passwordPolicy'

export const prefix = '/manage'
export function useAdmin() {
  const auth = useSession()
  return auth.kind === 'authenticated' && auth.user.role === 'admin'
}
export function useRead<T>(path: string) {
  return useQuery({
    queryKey: ['staff', path],
    queryFn: ({ signal }) => get<T>(path, signal),
    enabled: !!path,
  })
}
export function Load<T>({
  query,
  children,
}: {
  query: ReturnType<typeof useRead<T>>
  children: (data: T) => ReactNode
}) {
  if (query.isError) return <Problem error={query.error} retry={() => void query.refetch()} />
  return query.data === undefined ? <Pending /> : children(query.data)
}
export async function write<T = void>(path: string, method: string, body?: unknown): Promise<T> {
  const response = await session.fetch(path, {
    method,
    body: body === undefined ? undefined : JSON.stringify(body),
  })
  if (response.status === 204) return undefined as T
  return response.json()
}
export function useAction() {
  const client = useQueryClient()
  const lock = useRef(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<unknown>(null)
  const [notice, setNotice] = useState('')
  async function run(fn: () => Promise<unknown>, message = 'Changes saved.') {
    if (lock.current) return
    lock.current = true
    setBusy(true)
    setError(null)
    setNotice('')
    try {
      await fn()
      await client.invalidateQueries({ queryKey: ['staff'] })
      setNotice(message)
    } catch (e) {
      setError(e)
    } finally {
      lock.current = false
      setBusy(false)
    }
  }
  return {
    run,
    busy,
    feedback: (
      <>
        <Problem error={error} />
        {notice && (
          <p role="status" className="notice">
            {notice}
          </p>
        )}
      </>
    ),
  }
}
export function Field({
  name,
  label,
  value = '',
  required = false,
  max,
  type = 'text',
  options,
  min,
}: {
  name: string
  label: string
  value?: string | number | null
  required?: boolean
  max?: number
  type?: string
  options?: string[]
  min?: number
}) {
  return (
    <label>
      {label}
      {options ? (
        <select aria-label={label} name={name} defaultValue={value ?? ''}>
          {options.map((o) => (
            <option key={o}>{o}</option>
          ))}
        </select>
      ) : type === 'textarea' ? (
        <textarea name={name} defaultValue={value ?? ''} required={required} maxLength={max} rows={3} />
      ) : (
        <input
          name={name}
          type={type}
          defaultValue={value ?? ''}
          required={required}
          min={type === 'number' ? min : undefined}
          max={type === 'number' ? max : undefined}
          minLength={type === 'password' ? MIN_NEW_PASSWORD_LENGTH : undefined}
          maxLength={type === 'password' ? MAX_PASSWORD_LENGTH : type === 'number' ? undefined : max}
          autoComplete={type === 'password' ? 'new-password' : undefined}
        />
      )}
    </label>
  )
}
export function values(e: FormEvent<HTMLFormElement>) {
  e.preventDefault()
  return Object.fromEntries([...new FormData(e.currentTarget)].map(([k, v]) => [k, String(v)]))
}
export function Button({
  children,
  onClick,
  disabled = false,
  submit = false,
}: {
  children: ReactNode
  onClick?: () => void
  disabled?: boolean
  submit?: boolean
}) {
  return (
    <button
      className={'button ' + (submit ? 'primary' : 'secondary')}
      type={submit ? 'submit' : 'button'}
      onClick={onClick}
      disabled={disabled}
    >
      {children}
    </button>
  )
}
export function listPath(path: string, offset: number, q = '', other: Record<string, string> = {}) {
  const params = new URLSearchParams({ offset: String(offset), limit: '20', ...other })
  if (q.trim()) params.set('q', q.trim())
  return path + '?' + params
}
export function Search({
  value,
  change,
  label = 'Search',
}: {
  value: string
  change: (s: string) => void
  label?: string
}) {
  return (
    <label>
      {label}
      <input type="search" value={value} maxLength={120} onChange={(e) => change(e.target.value)} />
    </label>
  )
}
