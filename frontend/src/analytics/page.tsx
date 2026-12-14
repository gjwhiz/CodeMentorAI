import { lazy, Suspense, useState, type FormEvent } from 'react'
import { Link, useSearchParams } from 'react-router'
import { useQuery } from '@tanstack/react-query'
import { session, get } from '../app/runtime'
import { Badge, Empty, LabelledDate, PageHeading, Pending, Problem } from '../components/ui'
import type { Assignment, Classroom, Role } from '../api/contracts'
import type { Member } from '../staff/types'

const Chart = lazy(() => import('./charts'))
const labels = { student: 'My progress', teacher: 'Classroom analytics', admin: 'Academic overview' }
const summaries = {
  completed_attempts: 'Completed attempts',
  attempted_assignments: 'Attempted assignments',
  solved_assignments: 'Solved assignments',
  participating_students: 'Students with completed grades',
  active_students: 'Active students',
  published_assignments: 'Published assignments',
  average_score: 'Average best score',
} as const

type Summary = Record<
  | keyof typeof summaries
  | 'first_score'
  | 'latest_score'
  | 'roster_attempts'
  | 'roster_solves'
  | 'opportunities',
  number | null
>
interface Count {
  category: string
  count: number
}
interface Analytics {
  period: { start: string; end: string; language: string | null }
  summary: Summary
  concepts?: { tag: string; assignments: number; score: number; band: string; recent: string }[]
  languages?: { language: string; attempts: number; assignments: number; score: number }[]
  trend?: { week: string; score: number }[]
  recent?: { id: string; title: string; status: string; created_at: string; score: number | null }[]
  practice?: {
    id: string
    classroom_id: string
    title: string
    difficulty: string
    language: string
    concept: string | null
    previous_score: number | null
    deadline: string | null
  }[]
  students?: {
    student_id: string
    full_name: string
    attempted: number
    solved: number
    score: number | null
  }[]
  assignments?:
    | {
        id: string
        title: string
        difficulty: string
        language: string
        participating: number
        solved: number
        score: number | null
        active_students: number
        roster_participating: number
        roster_solved: number
      }[]
    | Count[]
  accounts?: Count[]
  classrooms?: Count[]
  statuses?: Count[]
  errors?: { kind: string; category: string; count: number }[]
  distribution?: { lower: number; count: number }[]
}

const percent = (value: number | null | undefined) => (value == null ? '—' : value.toFixed(1) + '%')
const rate = (value: number | null, total: number | null) =>
  total ? percent((100 * (value ?? 0)) / total) : '—'
const words = (value: string) => value.replaceAll('_', ' ')
const reports = {
  student: [
    ['progress', 'Progress'],
    ['history', 'Submission history'],
    ['concepts', 'Concept performance'],
  ],
  teacher: [
    ['classroom', 'Classroom performance'],
    ['assignments', 'Assignment performance'],
    ['students', 'Student performance'],
    ['concepts', 'Classroom concepts'],
  ],
  admin: [['overview', 'Academic overview']],
}

function Reports({ role, search, end }: { role: Role; search: string; end: string }) {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<unknown>()
  async function download(report: string) {
    setBusy(true)
    setError(undefined)
    try {
      const response = await session.fetch('/analytics/reports/' + report + search)
      const url = URL.createObjectURL(await response.blob())
      const link = document.createElement('a')
      link.href = url
      link.download = report + '-' + end + '.csv'
      link.click()
      window.setTimeout(() => URL.revokeObjectURL(url), 1000)
    } catch (failure) {
      setError(failure)
    } finally {
      setBusy(false)
    }
  }
  return (
    <section className="card stack">
      <h2>Download reports</h2>
      <p className="muted">CSV exports use the current filters and allow up to 1,000 rows per report.</p>
      <Problem error={error} />
      <div className="actions">
        {reports[role].map(([key, title]) => (
          <button
            key={key}
            type="button"
            className="button secondary"
            disabled={busy}
            onClick={() => void download(key)}
          >
            {title} CSV
          </button>
        ))}
      </div>
    </section>
  )
}

function Results({ role, data, classroom }: { role: Role; data: Analytics; classroom: string }) {
  const s = data.summary
  return (
    <>
      <div className="grid cards">
        {Object.entries(summaries)
          .filter(
            ([key]) => role !== 'student' || (key !== 'active_students' && key !== 'participating_students'),
          )
          .map(([key, label]) => (
            <div key={key} className="card metric">
              <div>
                <span>{label}</span>
                <strong>
                  {key === 'average_score' ? percent(s.average_score) : s[key as keyof typeof summaries]}
                </strong>
              </div>
            </div>
          ))}
      </div>
      {role === 'admin' && (
        <div className="card stack">
          <h2>Institution-wide participation</h2>
          <p>
            {s.participating_students} distinct learners received a completed grade in this period.{' '}
            {s.active_students} active enrolled learners are currently in the institution.
          </p>
        </div>
      )}
      {role !== 'admin' && (
        <>
          <div className="card stack">
            <h2>Assignment participation and completion</h2>
            <p>
              Participation {rate(s.roster_attempts, s.opportunities)} · Completion{' '}
              {rate(s.roster_solves, s.opportunities)}
            </p>
            <p className="small muted">
              {s.opportunities} published assignment opportunities for current enrolments
            </p>
            <p>
              First {percent(s.first_score)} · Latest {percent(s.latest_score)} · Best{' '}
              {percent(s.average_score)}
            </p>
          </div>
          <Suspense fallback={<Pending text="Loading charts…" />}>
            <Chart
              title="Weekly performance"
              percentage
              points={(data.trend ?? []).map((row) => ({
                label: row.week,
                value: Number(row.score.toFixed(1)),
              }))}
            />
            {role === 'teacher' && (
              <>
                <Chart
                  title="Best-score distribution"
                  points={(data.distribution ?? []).map((row) => ({
                    label: row.lower + '–' + (row.lower === 80 ? '100' : 'under ' + (row.lower + 20)),
                    value: row.count,
                  }))}
                />
                <Chart
                  title="Programming errors by evidence type"
                  points={(data.errors ?? []).map((row) => ({
                    label: words(row.kind) + ' · ' + words(row.category),
                    value: row.count,
                  }))}
                />
                <Chart
                  title="Concept performance"
                  percentage
                  points={(data.concepts ?? []).map((row) => ({
                    label: row.tag,
                    value: Number(row.score.toFixed(1)),
                  }))}
                />
              </>
            )}
          </Suspense>
          <section className="card stack">
            <h2>Programming languages</h2>
            {data.languages?.length ? (
              data.languages.map((row) => (
                <p key={row.language}>
                  {row.language === 'python' ? 'Python' : 'C'} · {row.attempts} completed · {row.assignments}{' '}
                  assignments · {percent(row.score)}
                </p>
              ))
            ) : (
              <Empty text="No completed grades in this period." />
            )}
          </section>
          <section className="card stack">
            <h2>Concept evidence</h2>
            <p className="muted">
              Bands summarize observed assignment scores. Two distinct graded assignments are required.
            </p>
            {data.concepts?.length ? (
              data.concepts.map((row) => (
                <div className="staff-row" key={row.tag}>
                  <div>
                    <strong>{row.tag}</strong>
                    <p>
                      {row.assignments} assignments · {percent(row.score)}
                    </p>
                  </div>
                  <div>
                    <Badge value={row.band} /> · <LabelledDate value={row.recent} />
                  </div>
                </div>
              ))
            ) : (
              <Empty text="No graded concept evidence in this period." />
            )}
          </section>
          <section className="card stack">
            <h2>Recent activity</h2>
            {data.recent?.length ? (
              data.recent.map((row) => (
                <Link
                  key={row.id}
                  className="staff-row"
                  to={(role === 'teacher' ? '/manage' : '') + '/submissions/' + row.id}
                >
                  <div>
                    <strong>{row.title}</strong>
                    <p>
                      <LabelledDate value={row.created_at} />
                    </p>
                  </div>
                  <span>
                    <Badge value={row.status} /> {percent(row.score)}
                  </span>
                </Link>
              ))
            ) : (
              <Empty text="No submissions in this period." />
            )}
          </section>
        </>
      )}
      {role === 'student' && (
        <section className="stack">
          <h2>Practice recommendations</h2>
          {data.practice?.length ? (
            <div className="grid cards">
              {data.practice.map((row) => (
                <Link
                  className="card linked"
                  key={row.id}
                  to={'/classrooms/' + row.classroom_id + '/assignments/' + row.id}
                >
                  <strong>{row.title}</strong>
                  <span>
                    {row.language === 'python' ? 'Python' : 'C'} · {row.difficulty}
                  </span>
                  <p>
                    {row.concept
                      ? 'Practice ' + row.concept + ', where observed scores are below 60%.'
                      : 'General practice available in one of your classrooms.'}
                  </p>
                  {row.previous_score !== null && (
                    <p>Previous best in this period {percent(row.previous_score)}</p>
                  )}
                  <LabelledDate value={row.deadline} />
                </Link>
              ))}
            </div>
          ) : (
            <Empty text="No eligible practice assignments." />
          )}
        </section>
      )}
      {role === 'teacher' && (
        <>
          <section className="card stack">
            <h2>Student performance</h2>
            {data.students?.length ? (
              <div className="analytics-table">
                <table>
                  <thead>
                    <tr>
                      <th scope="col">Student</th>
                      <th scope="col">Attempted</th>
                      <th scope="col">Solved</th>
                      <th scope="col">Average best score</th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.students.map((row) => (
                      <tr key={row.student_id}>
                        <th scope="row">{row.full_name}</th>
                        <td>{row.attempted}</td>
                        <td>{row.solved}</td>
                        <td>{percent(row.score)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : (
              <Empty text="No active students in this selection." />
            )}
          </section>
          <section className="card stack">
            <h2>Assignment performance</h2>
            {data.assignments?.length ? (
              data.assignments.map(
                (row) =>
                  'id' in row && (
                    <Link
                      key={row.id}
                      className="staff-row"
                      to={'/manage/classrooms/' + classroom + '/assignments/' + row.id}
                    >
                      <strong>{row.title}</strong>
                      <span>
                        {row.difficulty} · {row.participating} participating · {row.solved} solved ·{' '}
                        {percent(row.score)} · {rate(row.roster_solved, row.active_students)} current roster
                        completion
                      </span>
                    </Link>
                  ),
              )
            ) : (
              <Empty text="No published assignments in this selection." />
            )}
          </section>
        </>
      )}
      {role === 'admin' && (
        <div className="grid cards">
          {(
            [
              ['Active accounts by role', data.accounts],
              ['Classrooms', data.classrooms],
              ['Assignments', data.assignments],
              ['Submission status', data.statuses],
            ] as const
          ).map(([title, rows]) => (
            <section className="card stack" key={title}>
              <h2>{title}</h2>
              {rows?.length ? (
                rows.map(
                  (row) =>
                    'category' in row && (
                      <p key={row.category} className="spread">
                        <span>{words(row.category)}</span>
                        <strong>{row.count}</strong>
                      </p>
                    ),
                )
              ) : (
                <Empty text="No records." />
              )}
            </section>
          ))}
        </div>
      )}
    </>
  )
}

export function AnalyticsPage({ role }: { role: Role }) {
  const [filters, setFilters] = useSearchParams()
  const classroom = filters.get('classroom_id') ?? ''
  const [offset, setOffset] = useState(0)
  const selectedAssignment = filters.get('assignment_id') ?? ''
  const selectedStudent = filters.get('student_id') ?? ''
  const rooms = useQuery({
    queryKey: ['analytics', 'classrooms'],
    enabled: role === 'teacher',
    queryFn: ({ signal }) => get<Classroom[]>('/classrooms?limit=100', signal),
  })
  const roomPath = '/classrooms/' + classroom
  const assignments = useQuery({
    queryKey: ['analytics', 'assignments', classroom],
    enabled: role === 'teacher' && !!classroom,
    queryFn: ({ signal }) => get<Assignment[]>(roomPath + '/assignments?limit=100', signal),
  })
  const roster = useQuery({
    queryKey: ['analytics', 'roster', classroom],
    enabled: role === 'teacher' && !!classroom,
    queryFn: ({ signal }) => get<Member[]>(roomPath + '/members?limit=100', signal),
  })
  const search = '?' + filters.toString()
  const tracked = useQuery({
    queryKey: ['analytics', search, offset],
    refetchOnMount: 'always',
    enabled: role !== 'teacher' || !!classroom,
    queryFn: ({ signal }) =>
      get<Analytics>('/analytics' + search + (filters.size ? '&' : '') + 'offset=' + offset, signal),
  })
  const data = tracked.data
  function apply(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const next = new URLSearchParams()
    for (const [key, value] of new FormData(event.currentTarget)) if (value) next.set(key, String(value))
    if (next.get('classroom_id') !== classroom) {
      next.delete('assignment_id')
      next.delete('student_id')
    }
    setOffset(0)
    setFilters(next)
  }
  return (
    <>
      <PageHeading title={labels[role]} />
      <div className="stack">
        <form key={search} className="card stack" onSubmit={apply}>
          <div className="grid cards">
            {role === 'teacher' && (
              <>
                <label>
                  Classroom
                  <select aria-label="Classroom" name="classroom_id" defaultValue={classroom} required>
                    <option value="">Choose a classroom</option>
                    {classroom && !rooms.data?.some((row) => row.id === classroom) && (
                      <option value={classroom}>Selected classroom</option>
                    )}
                    {(rooms.data ?? []).map((row) => (
                      <option key={row.id} value={row.id}>
                        {row.name}
                      </option>
                    ))}
                  </select>
                </label>
                {classroom && (
                  <>
                    <label>
                      Assignment
                      <select aria-label="Assignment" name="assignment_id" defaultValue={selectedAssignment}>
                        <option value="">All assignments</option>
                        {selectedAssignment &&
                          !assignments.data?.some((row) => row.id === selectedAssignment) && (
                            <option value={selectedAssignment}>Selected assignment</option>
                          )}
                        {(assignments.data ?? []).map((row) => (
                          <option key={row.id} value={row.id}>
                            {row.title}
                          </option>
                        ))}
                      </select>
                    </label>
                    <label>
                      Student
                      <select aria-label="Student" name="student_id" defaultValue={selectedStudent}>
                        <option value="">All students</option>
                        {selectedStudent &&
                          !roster.data?.some((row) => row.student_id === selectedStudent) && (
                            <option value={selectedStudent}>Selected student</option>
                          )}
                        {(roster.data ?? []).map((row) => (
                          <option key={row.id} value={row.student_id}>
                            {row.student_name}
                          </option>
                        ))}
                      </select>
                    </label>
                  </>
                )}
              </>
            )}
            <label>
              From (UTC)
              <input type="date" name="start" defaultValue={filters.get('start') ?? ''} />
            </label>
            <label>
              Through (UTC)
              <input type="date" name="end" defaultValue={filters.get('end') ?? ''} />
            </label>
            <label>
              Language
              <select aria-label="Language" name="language" defaultValue={filters.get('language') ?? ''}>
                <option value="">All languages</option>
                <option value="python">Python</option>
                <option value="c">C</option>
              </select>
            </label>
          </div>
          <Problem error={rooms.error ?? assignments.error ?? roster.error} />
          <div>
            <button className="button primary" type="submit">
              Apply filters
            </button>
          </div>
        </form>
        {role === 'teacher' && !classroom ? (
          <Empty text="Choose a classroom to see its analytics." />
        ) : tracked.isPending ? (
          <Pending />
        ) : (
          <Problem error={tracked.error} retry={() => void tracked.refetch()} />
        )}
        {data && !tracked.isError && (
          <>
            <p className="small muted">
              Activity from {data.period.start} through {data.period.end} UTC.
            </p>
            <Results role={role} data={data} classroom={classroom} />
            {role !== 'admin' && (
              <nav className="actions" aria-label="Analytics pagination">
                <button
                  className="button secondary"
                  disabled={!offset}
                  onClick={() => setOffset(offset - 20)}
                >
                  Previous
                </button>
                <span>Page {offset / 20 + 1}</span>
                <button
                  className="button secondary"
                  disabled={
                    offset >= 10000 ||
                    Math.max(
                      data.students?.length ?? 0,
                      data.assignments?.length ?? 0,
                      data.concepts?.length ?? 0,
                    ) < 20
                  }
                  onClick={() => setOffset(offset + 20)}
                >
                  Next
                </button>
              </nav>
            )}
            <Reports role={role} search={search} end={data.period.end} />
          </>
        )}
      </div>
    </>
  )
}
