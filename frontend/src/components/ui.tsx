import type { ReactNode } from 'react'
import { AlertCircle, ArrowLeft, ArrowRight, CircleHelp, LoaderCircle } from 'lucide-react'
import { Link } from 'react-router'
import type { Assignment, Language, PublicExample } from '../api/contracts'

export function PageHeading({ title, text, action }: { title: string; text?: string; action?: ReactNode }) {
  return <div className="page-heading"><div><h1>{title}</h1>{text && <p>{text}</p>}</div>{action}</div>
}

export function loadingText(value: string) {
  return value.replaceAll('_', ' ')
}

export function Badge({ value }: { value: string }) {
  return <span className={`badge badge-${value}`}>{loadingText(value)}</span>
}

export function LabelledDate({ value }: { value: string | null }) {
  return value ? <time dateTime={value}>{new Intl.DateTimeFormat(undefined, {
    dateStyle: 'medium', timeStyle: 'short',
  }).format(new Date(value))}</time> : <span>No deadline</span>
}

export function Pending({ text = 'Loading…' }: { text?: string }) {
  return <div className="empty" role="status"><LoaderCircle aria-hidden className="spinner" size={21} />{text}</div>
}

export function Problem({ error, retry }: { error: unknown; retry?: () => void }) {
  if (!error) return null
  return <div className="problem" role="alert"><AlertCircle size={18} aria-hidden />
    <span>{error instanceof Error ? error.message : 'Something went wrong. Try again.'}</span>
    {retry && <button className="button secondary compact" onClick={retry}>Try again</button>}
  </div>
}

export function Empty({ text }: { text: string }) {
  return <div className="empty"><CircleHelp aria-hidden size={19} />{text}</div>
}

export function Pager({ offset, count, limit, move }: { offset: number; count: number; limit: number; move: (offset: number) => void }) {
  return <nav className="pager" aria-label="Pagination">
    <button className="button secondary compact" disabled={!offset} onClick={() => move(offset - limit)}><ArrowLeft size={16} /> Previous</button>
    <span>Page {Math.floor(offset / limit) + 1}</span>
    <button className="button secondary compact" disabled={count < limit || offset + limit > 10000} onClick={() => move(offset + limit)}>Next <ArrowRight size={16} /></button>
  </nav>
}

export const languageName = (value: Language) => value === 'python' ? 'Python' : 'C'
export const assignmentPath = (item: Assignment) => `/classrooms/${item.classroom_id}/assignments/${item.id}`

export function AssignmentCard({ item }: { item: Assignment }) {
  return <Link to={assignmentPath(item)} className="card linked">
    <div className="spread"><span className="label">{languageName(item.language)} · v{item.number}</span><ArrowRight aria-hidden size={16} /></div>
    <h3>{item.title}</h3>
    <div className="tags"><Badge value={item.difficulty} />{item.status === 'archived' && <Badge value="archived" />}</div>
    <p className="small muted"><LabelledDate value={item.deadline} /></p>
  </Link>
}

export function Example({ item }: { item: Pick<PublicExample, 'input' | 'expected_output'> }) {
  return <div className="example"><div><span className="label">Input</span><pre>{item.input || '(empty)'}</pre></div>
    <div><span className="label">Expected output</span><pre>{item.expected_output || '(empty)'}</pre></div></div>
}
