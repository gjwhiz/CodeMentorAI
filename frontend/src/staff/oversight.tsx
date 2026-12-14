import { useState } from 'react'
import { Link, useParams } from 'react-router'
import { Activity, BookOpen, CalendarDays, Users } from 'lucide-react'
import type { Assignment, Classroom, Diagnostic, User } from '../api/contracts'
import { Badge, Empty, LabelledDate, PageHeading, Pager } from '../components/ui'
import { Load, listPath, prefix, useAdmin, useRead } from './shared'
import { SubmittedSource } from '../features/submissions'
import type { Member, StaffResults, StaffSubmission } from './types'

export function SubmissionList({
  classroom,
  assignment,
  compact = false,
}: {
  classroom?: string
  assignment?: string
  compact?: boolean
}) {
  const [offset, setOffset] = useState(0)
  const params: Record<string, string> = {}
  if (classroom) params.classroom_id = classroom
  if (assignment) params.assignment_id = assignment
  const rows = useRead<StaffSubmission[]>(
    compact ? '/submissions?limit=5' : listPath('/submissions', offset, '', params),
  )
  return (
    <section className="card stack">
      <h2>{compact ? 'Recent submissions' : 'Submission records'}</h2>
      <Load query={rows}>
        {(data) => (
          <>
            {data.map((s) => (
              <Link className="staff-row" key={s.id} to={prefix + '/submissions/' + s.id}>
                <div>
                  <strong>
                    {s.language.toUpperCase()} · <LabelledDate value={s.created_at} />
                  </strong>
                  <p className="muted small">Student {s.student_id}</p>
                  <p className="muted small">Version {s.version_id}</p>
                </div>
                <div>
                  <div className="tags">
                    <Badge value={s.status} /> {s.verdict && <Badge value={s.verdict} />}
                  </div>
                  {s.score !== null && (
                    <p>
                      {s.score}% · {s.passed_tests} passed · {s.failed_tests} failed
                    </p>
                  )}
                </div>
              </Link>
            ))}
            {!data.length && <Empty text="No submissions in this scope." />}
            {!compact && <Pager limit={20} count={data.length} offset={offset} move={setOffset} />}
          </>
        )}
      </Load>
    </section>
  )
}
export function StaffSubmissionPage() {
  const { submissionId } = useParams(),
    base = '/submissions/' + submissionId,
    results = useRead<StaffResults>(base + '/results'),
    diagnostic = useRead<Diagnostic>(base + '/diagnostic')
  return (
    <>
      <PageHeading
        title="Submission detail"
        action={
          <button
            className="button secondary"
            onClick={() => {
              void results.refetch()
              void diagnostic.refetch()
            }}
          >
            Refresh results
          </button>
        }
      />
      <Load query={results}>
        {(r) => (
          <section className="card stack">
            <div className="spread">
              <h2>Grading result</h2>
              <Badge value={r.status} />
            </div>
            <p>Student {r.student_id}</p>
            <p>Assignment {r.assignment_id}</p>
            <p>Version {r.version_id}</p>
            <p>
              Submitted <LabelledDate value={r.created_at} />
            </p>
            {r.score !== null && (
              <p>
                <strong>{r.score}%</strong> · {r.passed_tests} passed · {r.failed_tests} failed · {r.verdict}
              </p>
            )}
            {r.failure_code && <p>Grading infrastructure unavailable.</p>}
            {r.cases.map((c) => (
              <div className="staff-row" key={c.position}>
                Test {c.position} · {c.visibility}
                <Badge value={c.verdict} />
              </div>
            ))}
            <h2>Diagnosis</h2>
            <Load query={diagnostic}>
              {(d) => (
                <p>
                  {d.status}
                  {d.category ? ' · ' + d.category.replaceAll('_', ' ') : ''}
                  {d.advisory ? ' · Advisory diagnosis' : ''}
                </p>
              )}
            </Load>
          </section>
        )}
      </Load>
      {submissionId && <SubmittedSource key={submissionId} id={submissionId} />}
    </>
  )
}
function ClassroomSummary({ room }: { room: Classroom }) {
  const base = '/classrooms/' + room.id,
    assignments = useRead<Assignment[]>(base + '/assignments?limit=20'),
    members = useRead<Member[]>(base + '/members?limit=100')
  return (
    <article className="card stack">
      <div className="spread">
        <Link className="text-link" to={prefix + base}>
          {room.name}
        </Link>
        {room.archived_at && <Badge value="archived" />}
      </div>
      <Load query={members}>
        {(m) => (
          <p>
            <Users size={15} aria-hidden className="inline" /> {m.length}
            {m.length === 100 ? '+' : ''} enrolled
          </p>
        )}
      </Load>
      <Load query={assignments}>
        {(a) => (
          <>
            <p>
              {a.filter((x) => x.status === 'published').length} published ·{' '}
              {a.filter((x) => x.status === 'draft').length} draft among {a.length} latest versions shown
            </p>
            {a
              .filter((x) => x.deadline)
              .map((x) => (
                <Link className="text-link" key={x.id} to={prefix + base + '/assignments/' + x.id}>
                  <CalendarDays size={16} />
                  {x.title} · <LabelledDate value={x.deadline} />
                </Link>
              ))}
          </>
        )}
      </Load>
    </article>
  )
}
function AdminSummary() {
  const users = useRead<User[]>('/admin/users?limit=100'),
    health = useRead<{ status: string }>('/ready')
  return (
    <section className="card stack">
      <div className="spread">
        <h2>Account overview</h2>
        <Link className="text-link" to={prefix + '/accounts'}>
          Manage accounts
        </Link>
      </div>
      <Load query={users}>
        {(u) => (
          <>
            <p>
              First {u.length} accounts · {u.filter((x) => x.is_active).length} active ·{' '}
              {u.filter((x) => !x.is_active).length} inactive
            </p>
            <div className="tags">
              {(['admin', 'teacher', 'student'] as const).map((r) => (
                <span className="badge" key={r}>
                  {u.filter((x) => x.role === r).length} {r}
                </span>
              ))}
            </div>
          </>
        )}
      </Load>
      <Load query={health}>
        {(h) => (
          <p>
            <Activity size={16} className="inline" /> Backend readiness · {h.status}
          </p>
        )}
      </Load>
    </section>
  )
}
export function StaffHome() {
  const admin = useAdmin(),
    rooms = useRead<Classroom[]>('/classrooms?limit=6')
  return (
    <>
      <PageHeading
        title={admin ? 'Administrator workspace' : 'Teacher workspace'}
        action={
          <Link className="button primary" to={prefix + '/classrooms'}>
            <BookOpen size={17} /> Manage classrooms
          </Link>
        }
      />
      <div className="stack">
        {admin && <AdminSummary />}
        <section className="stack">
          <h2>Classroom overview</h2>
          <p className="muted small">
            Up to six classrooms, with the latest version of up to 20 assignments per classroom.
          </p>
          <Load query={rooms}>
            {(rows) =>
              rows.length ? (
                <div className="grid cards">
                  {rows.map((r) => (
                    <ClassroomSummary key={r.id} room={r} />
                  ))}
                </div>
              ) : (
                <Empty text="No classrooms available." />
              )
            }
          </Load>
        </section>
        <SubmissionList compact />
      </div>
    </>
  )
}
