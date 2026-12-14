import { useState } from 'react'
import { Link, useParams, useNavigate } from 'react-router'
import type { Assignment, Classroom } from '../api/contracts'
import { Badge, Empty, LabelledDate, PageHeading, Pager } from '../components/ui'
import {
  Button,
  Field,
  Load,
  Search,
  listPath,
  prefix,
  useAction,
  useAdmin,
  useRead,
  values,
  write,
} from './shared'
import type { Gate, Member } from './types'
import { SubmissionList } from './oversight'

function RoomForm({ room }: { room?: Classroom }) {
  const admin = useAdmin(),
    action = useAction(),
    navigate = useNavigate()
  return (
    <form
      className="card stack"
      onSubmit={(e) => {
        const data = values(e)
        void action.run(async () => {
          const result = await write<Classroom>(
            room ? '/classrooms/' + room.id : '/classrooms',
            room ? 'PATCH' : 'POST',
            { ...data, academic_year: Number(data.academic_year) },
          )
          if (!room) navigate(prefix + '/classrooms/' + result.id)
        })
      }}
    >
      <h2>{room ? 'Edit classroom' : 'Create classroom'}</h2>
      <Field name="name" label="Classroom name" value={room?.name} required max={120} />
      <Field name="subject" label="Subject" value={room?.subject} required max={120} />
      <div className="grid cards">
        <Field name="semester" label="Semester" value={room?.semester} required max={40} />
        <Field
          name="academic_year"
          label="Academic year"
          value={room?.academic_year ?? new Date().getFullYear()}
          type="number"
          min={1900}
          max={2200}
          required
        />
      </div>
      <Field name="description" label="Description" type="textarea" max={2000} value={room?.description} />
      {admin && !room && <Field name="teacher_id" label="Active teacher UUID (from Accounts)" required />}
      {action.feedback}
      <Button submit disabled={action.busy}>
        {room ? 'Save classroom' : 'Create classroom'}
      </Button>
    </form>
  )
}
export function Rooms() {
  const [q, setQ] = useState(''),
    [offset, setOffset] = useState(0),
    [create, setCreate] = useState(false)
  const rooms = useRead<Classroom[]>(listPath('/classrooms', offset, q))
  return (
    <>
      <PageHeading
        title="Classrooms"
        action={<Button onClick={() => setCreate(!create)}>{create ? 'Close form' : 'New classroom'}</Button>}
      />
      <div className="stack">
        {create && <RoomForm />}
        <Search
          value={q}
          change={(v) => {
            setQ(v)
            setOffset(0)
          }}
          label="Search classrooms"
        />
        <Load query={rooms}>
          {(rows) => (
            <>
              <div className="grid cards">
                {rows.map((r) => (
                  <Link className="card linked" key={r.id} to={prefix + '/classrooms/' + r.id}>
                    <span className="label">{r.subject}</span>
                    <h2>{r.name}</h2>
                    <p>
                      {r.semester} · {r.academic_year}
                    </p>
                    {r.archived_at && <Badge value="archived" />}
                  </Link>
                ))}
              </div>
              {!rows.length && <Empty text="No classrooms found." />}
              <Pager limit={20} count={rows.length} offset={offset} move={setOffset} />
            </>
          )}
        </Load>
      </div>
    </>
  )
}
function Roster({ room }: { room: Classroom }) {
  const base = '/classrooms/' + room.id,
    action = useAction()
  const [q, setQ] = useState(''),
    [offset, setOffset] = useState(0)
  const members = useRead<Member[]>(listPath(base + '/members', offset, q))
  return (
    <section className="card stack">
      <h2>Student roster</h2>
      {!room.archived_at && (
        <form
          className="inline-form"
          onSubmit={(e) => {
            const form = e.currentTarget,
              data = values(e)
            void action.run(async () => {
              await write(base + '/members', 'POST', data)
              form.reset()
            }, 'Student enrolled.')
          }}
        >
          <Field name="student_id" label="Existing student UUID" required />
          <Button submit disabled={action.busy}>
            Enrol student
          </Button>
        </form>
      )}
      {action.feedback}
      <Search
        value={q}
        change={(v) => {
          setQ(v)
          setOffset(0)
        }}
        label="Find enrolled students"
      />
      <Load query={members}>
        {(rows) => (
          <>
            {rows.map((m) => (
              <div className="staff-row" key={m.id}>
                <div>
                  <strong>{m.student_name}</strong>
                  <p>
                    {m.student_email} · {m.student_is_active ? 'Active' : 'Inactive'}
                  </p>
                </div>
                <Button
                  disabled={action.busy}
                  onClick={() => {
                    if (confirm('Remove ' + m.student_name + ' from this classroom?'))
                      void action.run(
                        () => write(base + '/members/' + m.student_id, 'DELETE'),
                        'Student removed.',
                      )
                  }}
                >
                  Remove
                </Button>
              </div>
            ))}
            {!rows.length && <Empty text="No matching enrolments." />}
            <Pager count={rows.length} limit={20} offset={offset} move={setOffset} />
          </>
        )}
      </Load>
    </section>
  )
}
function Access({ room }: { room: Classroom }) {
  const base = '/classrooms/' + room.id,
    action = useAction(),
    admin = useAdmin()
  const gate = useRead<Gate>(base + '/ml-assistance')
  const [code, setCode] = useState<{ code: string; expires_at: string } | null>(null)
  return (
    <section className="card stack">
      <h2>Classroom access</h2>
      <div className="actions">
        <Button
          disabled={action.busy || !!room.archived_at}
          onClick={() => {
            if (confirm('Generate a join code? This revokes any previous code.'))
              void action.run(async () => {
                setCode(null)
                setCode(await write(base + '/join-code', 'POST', {}))
              }, 'Code generated.')
          }}
        >
          Generate join code
        </Button>
        <Button
          disabled={action.busy}
          onClick={() => {
            if (confirm('Revoke the current join code?'))
              void action.run(async () => {
                await write(base + '/join-code', 'DELETE')
                setCode(null)
              }, 'Code revoked.')
          }}
        >
          Revoke join code
        </Button>
      </div>
      {code && (
        <div className="notice">
          <strong aria-label="Generated join code">{code.code}</strong>Expires{' '}
          <LabelledDate value={code.expires_at} />
          <Button onClick={() => setCode(null)}>Hide code</Button>
        </div>
      )}
      <h2>AI assistance</h2>
      <Load query={gate}>
        {(g) => (
          <>
            <p>
              Classroom preference {g.enabled ? 'on' : 'off'} · Operator {g.operator_enabled ? 'on' : 'off'} ·
              Effective assistance {g.effective ? 'on' : 'off'}
            </p>
            <p className="muted">
              Python diagnoses are advisory. C receives deterministic and generic guidance. Grading continues
              with either setting.
            </p>
            {!admin && (
              <Button
                disabled={action.busy || !!room.archived_at}
                onClick={() =>
                  void action.run(() => write(base + '/ml-assistance', 'PUT', { enabled: !g.enabled }))
                }
              >
                {g.enabled ? 'Disable' : 'Enable'} classroom assistance
              </Button>
            )}
          </>
        )}
      </Load>
      {action.feedback}
    </section>
  )
}
function AssignmentList({ room }: { room: Classroom }) {
  const [q, setQ] = useState(''),
    [filter, setFilter] = useState(''),
    [offset, setOffset] = useState(0),
    admin = useAdmin()
  const list = useRead<Assignment[]>(
    listPath('/classrooms/' + room.id + '/assignments', offset, q, filter ? { archived: filter } : {}),
  )
  return (
    <section className="card stack">
      <div className="spread">
        <h2>Assignments</h2>
        {!admin && !room.archived_at && (
          <Link className="button primary" to={prefix + '/classrooms/' + room.id + '/new'}>
            Create assignment
          </Link>
        )}
      </div>
      <Search
        value={q}
        change={(v) => {
          setQ(v)
          setOffset(0)
        }}
        label="Search assignments"
      />
      <label>
        Archive filter
        <select
          value={filter}
          onChange={(e) => {
            setFilter(e.target.value)
            setOffset(0)
          }}
        >
          <option value="">All</option>
          <option value="false">Open</option>
          <option value="true">Archived</option>
        </select>
      </label>
      <Load query={list}>
        {(rows) => (
          <>
            {rows.map((a) => (
              <Link
                className="staff-row"
                to={prefix + '/classrooms/' + room.id + '/assignments/' + a.id}
                key={a.id}
              >
                <strong>{a.title}</strong>
                <span>
                  v{a.number} <Badge value={a.status} />
                </span>
              </Link>
            ))}
            {!rows.length && <Empty text="No assignments found." />}
            <Pager count={rows.length} limit={20} offset={offset} move={setOffset} />
          </>
        )}
      </Load>
    </section>
  )
}
function RoomBody({ room }: { room: Classroom }) {
  const [tab, setTab] = useState('Assignments'),
    action = useAction(),
    admin = useAdmin()
  return (
    <>
      <Link className="back" to={prefix + '/classrooms'}>
        ← Classrooms
      </Link>
      <PageHeading
        title={room.name}
        text={[room.subject, room.semester, room.academic_year].join(' · ')}
        action={
          !admin && (
            <Link className="button secondary" to={prefix + '/analytics?classroom_id=' + room.id}>
              Classroom analytics
            </Link>
          )
        }
      />
      {room.archived_at && <Badge value="archived" />}
      <p>{room.description}</p>
      <div className="staff-tabs">
        {['Assignments', 'Roster', 'Access', 'Submissions', 'Settings'].map((t) => (
          <button key={t} aria-pressed={t === tab} onClick={() => setTab(t)}>
            {t}
          </button>
        ))}
      </div>
      {tab === 'Assignments' && <AssignmentList room={room} />} {tab === 'Roster' && <Roster room={room} />}{' '}
      {tab === 'Access' && <Access room={room} />}
      {tab === 'Submissions' && <SubmissionList classroom={room.id} />}
      {tab === 'Settings' && !room.archived_at && (
        <div className="stack">
          <RoomForm room={room} />
          <Button
            disabled={action.busy}
            onClick={() => {
              if (confirm('Archive this classroom and revoke its join code?'))
                void action.run(() => write('/classrooms/' + room.id + '/archive', 'POST'))
            }}
          >
            Archive classroom
          </Button>
        </div>
      )}
      {tab === 'Settings' && room.archived_at && <Empty text="Archived classrooms are read-only." />}
      {action.feedback}
    </>
  )
}
export function RoomPage() {
  const { roomId } = useParams(),
    room = useRead<Classroom>('/classrooms/' + roomId)
  return <Load query={room}>{(r) => <RoomBody key={r.id} room={r} />}</Load>
}
