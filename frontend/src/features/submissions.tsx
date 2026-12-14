import { useState } from 'react'
import { useQueries, useQuery } from '@tanstack/react-query'
import { ArrowRight, CircleAlert, CircleCheck, Lightbulb } from 'lucide-react'
import { Link, useParams } from 'react-router'
import type { Assignment, Diagnostic, Hint, Submission, SubmissionResults } from '../api/contracts'
import { get } from '../app/runtime'
import { Badge, Empty, Example, LabelledDate, languageName, PageHeading, Pager, Pending, Problem } from '../components/ui'
import { useClassrooms } from './classrooms'

const isLive = (state?: Submission['status']) => state === 'queued' || state === 'running'
export const pollGrade = (state?: Submission['status'], error?: unknown) => isLive(state) && !error ? 1200 : false

interface ResultWire {
  cases: (SubmissionResults['cases'][number] & { visibility?: string })[]
}

export function projectResults(data: ResultWire): Pick<SubmissionResults, 'cases'> {
  return { cases: data.cases.filter(test => !test.visibility || test.visibility === 'public')
    .map(({ position, input, expected_output, verdict }) => ({ position, input, expected_output, verdict })) }
}

export function SubmissionList({ items, names = new Map() }: { items: Submission[]; names?: Map<string, string> }) {
  if (!items.length) return <Empty text="No submissions on this page." />
  return <div className="card submission-list">
    {items.map(item => <Link className="submission-row" key={item.id} to={`/submissions/${item.id}`}>
      <div><strong>{names.get(item.assignment_id) ?? `Assignment ${item.assignment_id.slice(0, 8)}`}</strong>
        <small>{languageName(item.language)} · <code title={item.version_id}>v {item.version_id.slice(0, 8)}</code> · <LabelledDate value={item.created_at} /></small></div>
      <div className="submission-status"><Badge value={item.verdict ?? item.status} /><strong>{item.score == null ? '—' : `${item.score}%`}</strong><ArrowRight size={16} aria-hidden /></div>
    </Link>)}
  </div>
}

export function HistoryPage() {
  const [offset, move] = useState(0)
  const history = useQuery({ queryKey: ['submissions', offset], queryFn: ({ signal }) =>
    get<Submission[]>(`/submissions?limit=20&offset=${offset}`, signal),
    refetchInterval: ({ state }) => !state.error && state.data?.some(item => isLive(item.status)) ? 2500 : false })
  const rooms = useClassrooms(0, 100)
  const lists = useQueries({ queries: (rooms.data ?? []).slice(0, 12).map(room => ({
    queryKey: ['history-assignments', room.id],
    queryFn: ({ signal }: { signal: AbortSignal }) => get<Assignment[]>(`/classrooms/${room.id}/assignments?limit=100`, signal),
  })) })
  const names = new Map(lists.flatMap(list => (list.data ?? []).map(item => [item.id, item.title] as const)))
  return <>
    <PageHeading title="Submission history" text="Track the status and results of code you submitted." />
    {history.isPending && <Pending />}<Problem error={history.error} retry={() => void history.refetch()} />
    {history.data && !history.error && <><SubmissionList items={history.data} names={names} />
      <Pager offset={offset} count={history.data.length} limit={20} move={move} /></>}
  </>
}

function Mentor({ submission }: { submission: Submission }) {
  const [level, setLevel] = useState(1)
  const path = `/submissions/${submission.id}`
  const diagnosis = useQuery({ queryKey: ['diagnosis', submission.id],
    queryFn: ({ signal }) => get<Diagnostic>(`${path}/diagnostic`, signal),
    enabled: submission.status === 'completed' && submission.verdict !== 'passed',
    refetchInterval: ({ state }) => !state.error && state.data?.status === 'processing' ? 1600 : false,
  })
  const levels = useQueries({ queries: Array.from({ length: level }, (_, index) => ({
    queryKey: ['hint', submission.id, index + 1],
    queryFn: ({ signal }: { signal: AbortSignal }) => get<Hint>(`${path}/hints/${index + 1}`, signal),
    enabled: diagnosis.data?.status === 'available' || diagnosis.data?.status === 'fallback',
  })) })
  const last = levels.at(-1)
  return <section className="card mentor section"><div className="heading-icon"><Lightbulb size={20} aria-hidden /><h2>AI Mentor</h2></div>
    {submission.verdict === 'passed' ? <p className="muted">All tests passed. No debugging hint is needed.</p>
      : submission.status === 'failed' ? <p className="muted">Feedback is unavailable because grading did not complete.</p>
      : submission.status !== 'completed' ? <p className="muted">Hints become available after grading.</p>
      : <>
        {(diagnosis.isPending || diagnosis.data?.status === 'processing') && <div role="status" className="notice">Preparing feedback…</div>}
        <Problem error={diagnosis.error} retry={() => void diagnosis.refetch()} />
        {diagnosis.data?.status === 'unavailable' && <p className="muted">Feedback is unavailable for this submission.</p>}
        {(diagnosis.data?.status === 'available' || diagnosis.data?.status === 'fallback') && <>
          <p className="muted small">{diagnosis.data.advisory ? 'Advisory diagnosis. Use the hint as a suggestion and check it against your code.'
            : submission.language === 'c' ? 'Deterministic and general guidance for C.' : 'General or execution-based guidance.'}</p>
          {levels.map((query, i) => <section key={i} className="hint-step">
            {query.isPending && <Pending text={`Loading hint ${i + 1}…`} />}
            <Problem error={query.error} retry={() => void query.refetch()} />
            {query.data && !query.error && <><h3>Hint {i + 1}</h3><p>{query.data.message}</p>
              {query.data.evidence && i === 2 && <Example item={query.data.evidence} />}</>}
          </section>)}
          {last?.data?.next_hint_available && level < 3 && <button className="button secondary" onClick={() => setLevel(level + 1)}>Show hint {level + 1}</button>}
        </>}
      </>}
  </section>
}

export function SubmissionPanel({ id, initial }: { id: string; initial?: Submission }) {
  const status = useQuery({
    queryKey: ['submission', id], queryFn: ({ signal }) => get<Submission>(`/submissions/${id}`, signal),
    initialData: initial, staleTime: 0, refetchOnWindowFocus: true,
    refetchInterval: ({ state }) => pollGrade(state.data?.status, state.error),
  })
  const results = useQuery({
    queryKey: ['results', id], queryFn: async ({ signal }) => projectResults(await get<ResultWire>(`/submissions/${id}/results`, signal)),
    enabled: status.data?.status === 'completed' && !status.error,
  })
  if (status.error) return <Problem error={status.error} retry={() => void status.refetch()} />
  if (!status.data) return <Pending text="Loading submission…" />
  const item = status.data
  return <div className="stack">
    <section className="card section"><div className="spread"><h2>Grading result</h2><Badge value={item.status} /></div>
      <p className="small muted">{languageName(item.language)} · Version <code>{item.version_id.slice(0, 8)}</code> · <LabelledDate value={item.created_at} /></p>
      {isLive(item.status) && <p className="notice" role="status">{item.status === 'queued' ? 'Queued for grading.' : 'Running tests.'} This panel updates automatically while visible.</p>}
      {item.status === 'failed' && <p className="problem" role="status">Grading was unavailable. You can return to the assignment and submit again.</p>}
      {item.status === 'completed' && <div className="score">{item.verdict === "passed" ? <CircleCheck size={22} aria-hidden /> : <CircleAlert size={22} aria-hidden className="score-warning" />}<strong>{item.score}%</strong>
        <span>{item.passed_tests} passed · {item.failed_tests} failed</span>{item.verdict && <Badge value={item.verdict} />}</div>}
      <Problem error={results.error} retry={() => void results.refetch()} />
      {results.data && !results.error && <div className="stack public-results"><h3>Public test feedback</h3>
        {results.data.cases.map(test => <details key={test.position}><summary>Test {test.position} <Badge value={test.verdict} /></summary><Example item={test} /></details>)}
        {!results.data.cases.length && <p className="muted">No public test results are available.</p>}
      </div>}
    </section>
    <Mentor key={id} submission={item} />
  </div>
}

export function SubmittedSource({id}: {id:string}) {
  const [opened, setOpened] = useState(false)
  const source = useQuery({
    queryKey: ['submission-source', id],
    queryFn: ({signal}) => get<{language: 'python' | 'c'; source_code: string}>(`/submissions/${id}/source`, signal),
    enabled: opened,
    gcTime: 0,
    staleTime: 0,
  })
  return <section className="card stack">
    <div className="spread"><h2>Submitted source</h2>
      <button type="button" className="button secondary" aria-expanded={opened}
        onClick={() => setOpened(!opened)}>
        {opened ? 'Hide submitted source' : 'View submitted source'}
      </button>
    </div>
    {opened && (source.isError ? <Problem error={source.error} retry={() => void source.refetch()}/> :
      source.data && !source.isFetching ? <pre className="source-viewer" aria-label="Read-only submitted source"
        tabIndex={0}><code>{source.data.source_code}</code></pre> : <Pending text="Loading submitted source…"/>)}
  </section>
}

export function SubmissionPage() {
  const { submissionId } = useParams()
  return <><Link to="/submissions" className="back">← Submission history</Link><PageHeading title="Submission details" />
    {submissionId && <div className="stack"><SubmissionPanel key={submissionId} id={submissionId} />
      <SubmittedSource key={submissionId} id={submissionId} /></div>}</>
}
