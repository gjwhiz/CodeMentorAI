import { lazy, Suspense, useRef, useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { ArrowUpRight, Code2, RotateCcw, Send } from 'lucide-react'
import { Link, useParams } from 'react-router'
import { ApiError } from '../api/client'
import type { AssignmentDetails, Classroom, Language, Submission } from '../api/contracts'
import { get, queryClient, session } from '../app/runtime'
import { Badge, Empty, Example, LabelledDate, languageName, PageHeading, Pending, Problem } from '../components/ui'
import { SubmissionPanel } from './submissions'

const CodeEditor = lazy(() => import('./Editor'))

interface Attempt {
  key: string
  body: { classroom_id: string; assignment_id: string; expected_version_id: string; language: Language; source_code: string }
}

export function makeAttempt(item: AssignmentDetails, code: string, key: string): Attempt {
  return { key, body: { classroom_id: item.classroom_id, assignment_id: item.id,
    expected_version_id: item.version_id, language: item.language, source_code: code } }
}

async function send(attempt: Attempt): Promise<Submission> {
  const response = await session.fetch('/submissions', { method: 'POST',
    headers: { 'Idempotency-Key': attempt.key }, body: JSON.stringify(attempt.body) })
  const submission = await response.json() as Submission
  if (response.status !== 202 || response.headers.get('Location') !== `/api/v1/submissions/${submission.id}` ||
      submission.assignment_id !== attempt.body.assignment_id || submission.version_id !== attempt.body.expected_version_id) {
    throw new Error('Unable to confirm this submission. Check submission history before trying again.')
  }
  return submission
}

function Statement({ assignment }: { assignment: AssignmentDetails }) {
  const details = [['Learning objectives', assignment.learning_objectives], ['Input format', assignment.input_format],
    ['Output format', assignment.output_format], ['Constraints', assignment.constraints]]
  return <section className="card statement">
    <h2>Problem</h2><p className="description">{assignment.description}</p>
    {details.map(([title, value]) => value && <section key={title}><h3>{title}</h3><p className="description">{value}</p></section>)}
    <section><h3>Public examples</h3>
      {assignment.public_examples.length ? assignment.public_examples.map(test => <Example key={test.position} item={test} />)
        : <Empty text="No public examples are available." />}
    </section>
    {!!assignment.tags.length && <div className="tags">{assignment.tags.map(tag => <span key={tag} className="badge">{tag}</span>)}</div>}
  </section>
}

function Workspace({ assignment, classroom }: { assignment: AssignmentDetails; classroom: Classroom }) {
  const [source, setSource] = useState(assignment.starter_code ?? '')
  const [font, setFont] = useState(14)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<unknown>(null)
  const [retry, setRetry] = useState<Attempt | null>(null)
  const [last, setLast] = useState<Submission | null>(null)
  const locked = useRef(false)
  const dialog = useRef<HTMLDialogElement>(null)
  const closed = !!classroom.archived_at || assignment.status !== 'published'
  const expired = !!assignment.deadline && new Date(assignment.deadline).getTime() <= Date.now()
  const tooLong = Array.from(source).length > 20000
  const outdated = error instanceof ApiError && error.code === 'submission_version_changed'
  async function submit() {
    if (locked.current || (!retry && (closed || expired || tooLong || outdated || !source.trim()))) return
    locked.current = true
    setBusy(true); setError(null)
    const attempt = retry ?? makeAttempt(assignment, source, crypto.randomUUID())
    try {
      const submission = await send(attempt)
      setLast(submission); setRetry(null)
      void queryClient.invalidateQueries({ queryKey: ['submissions'] })
    } catch (failure) {
      setError(failure)
      if (!(failure instanceof ApiError) || failure.status === 0 || failure.status >= 500 || failure.status === 429) {
        setRetry(attempt)
      } else {
        setRetry(null)
      }
    } finally { locked.current = false; setBusy(false) }
  }
  return <>
    <PageHeading title={assignment.title} text={classroom.name}
      action={<div className="tags"><Badge value={assignment.difficulty} /><Badge value={assignment.status} /></div>} />
    <div className="assignment-meta"><span>{languageName(assignment.language)}</span><span>Version {assignment.number}</span>
      <span><LabelledDate value={assignment.deadline} /></span><span>Published <LabelledDate value={assignment.published_at} /></span></div>
    {(closed || expired) && <p className="notice">{closed ? 'This assignment is closed to new submissions.' : 'The submission deadline has passed.'}</p>}
    <div className="workspace">
      <Statement assignment={assignment} />
      <div className="stack">
        <section className="editor-panel">
          <header className="editor-header"><div className="heading-icon"><Code2 size={19} aria-hidden /><h2>Code editor</h2></div>
            <div className="editor-tools"><label className="inline-label">Font size <select value={font} onChange={event => setFont(Number(event.currentTarget.value))}>{[12, 14, 16, 18, 20].map(size => <option key={size}>{size}</option>)}</select></label>
              <button type="button" className="icon" aria-label="Reset to starter code" title="Reset to starter code" disabled={busy || !!retry} onClick={() => dialog.current?.showModal()}><RotateCcw size={17} /></button></div>
          </header>
          <Suspense fallback={<Pending text="Loading code editor…" />}><CodeEditor source={source} language={assignment.language} fontSize={font}
            update={setSource} readonly={busy || !!retry} submit={() => void submit()} /></Suspense>
          <div className="editor-footer"><span className="muted small">{Array.from(source).length.toLocaleString()} / 20,000 characters</span>
            <button className="button primary" onClick={() => void submit()}
              disabled={busy || (!retry && (closed || expired || tooLong || outdated || !source.trim()))}><Send size={16} />
              {busy ? 'Submitting…' : retry ? 'Retry submission' : 'Submit code'}</button></div>
        </section>
        <dialog ref={dialog}><form method="dialog" className="stack"><h2>Reset your code?</h2><p>This replaces your edits with the starter code.</p>
          <div className="actions"><button className="button secondary" value="cancel" autoFocus>Cancel</button><button className="button primary" onClick={() => setSource(assignment.starter_code ?? '')}>Reset code</button></div>
        </form></dialog>
        <Problem error={error} />
        {retry && <p className="notice">Retry uses the same request key so an earlier accepted attempt is not duplicated. {error instanceof ApiError && error.retryAfter && `Wait ${error.retryAfter} seconds before retrying.`} <button className="button quiet compact" onClick={() => setRetry(null)}>Stop retrying</button></p>}
        {outdated && <button className="button secondary" onClick={() => {
          if (window.confirm('Load the current assignment version? Your unsaved edits will be discarded.')) window.location.reload()
        }}>Load current version</button>}
        {last ? <><Link className="text-link" to={`/submissions/${last.id}`}>Open submission details <ArrowUpRight size={16} /></Link>
          <SubmissionPanel key={last.id} id={last.id} initial={last} /></> : <Empty text="Submit your code to see grading results and hints here." />}
      </div>
    </div>
  </>
}

export function AssignmentPage() {
  const { classroomId, assignmentId } = useParams()
  const classroom = useQuery({ queryKey: ['classroom', classroomId], queryFn: ({ signal }) =>
    get<Classroom>(`/classrooms/${classroomId}`, signal) })
  const assignment = useQuery({ queryKey: ['assignment', classroomId, assignmentId],
    staleTime: Infinity, refetchOnWindowFocus: false,
    queryFn: ({ signal }) => get<AssignmentDetails>(`/classrooms/${classroomId}/assignments/${assignmentId}`, signal) })
  return <><Link className="back" to={`/classrooms/${classroomId}`}>← Classroom</Link>
    {(classroom.isPending || assignment.isPending) && <Pending />}
    <Problem error={classroom.error ?? assignment.error} retry={() => { void classroom.refetch(); void assignment.refetch() }} />
    {classroom.data && assignment.data && !classroom.error && !assignment.error && assignment.data.status !== 'draft' &&
      <Workspace key={assignment.data.version_id} assignment={assignment.data} classroom={classroom.data} />}
  </>
}
