import { lazy, Suspense, useState } from 'react'
import { Link, useNavigate, useParams, useSearchParams } from 'react-router'
import type { Assignment, Classroom, Language } from '../api/contracts'
import { Badge, Empty, PageHeading, Pager, Pending } from '../components/ui'
import { Button, Field, Load, prefix, useAction, useAdmin, useRead, values, write } from './shared'
import type { Reference, TestCase, Validation, Version } from './types'
import { SubmissionList } from './oversight'
const Editor = lazy(() => import('../features/Editor'))
const notes = [
  ['learning_objectives', 'Learning objectives'],
  ['input_format', 'Input format'],
  ['output_format', 'Output format'],
  ['constraints', 'Constraints'],
] as const

function localDeadline(date: string | null | undefined) {
  if (!date) return ''
  const d = new Date(date)
  return new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 16)
}
function Metadata({ v, base, editable }: { v?: Version; base: string; editable: boolean }) {
  const action = useAction(),
    navigate = useNavigate()
  return (
    <form
      className="card stack"
      onSubmit={(e) => {
        const d = values(e)
        void action.run(async () => {
          const result = await write<Version>(base, v ? 'PATCH' : 'POST', {
            ...d,
            deadline:
              d.deadline === localDeadline(v?.deadline)
                ? (v?.deadline ?? null)
                : d.deadline
                  ? new Date(d.deadline).toISOString()
                  : null,
            starter_code: d.starter_code || null,
            tags: d.tags
              .split(',')
              .map((s) => s.trim())
              .filter(Boolean),
          })
          if (!v) navigate(prefix + '/classrooms/' + result.classroom_id + '/assignments/' + result.id)
        })
      }}
    >
      <h2>Problem information</h2>
      <fieldset className="stack" disabled={!editable || action.busy}>
        <Field name="title" label="Title" value={v?.title} max={160} required />
        <Field
          name="description"
          label="Problem description"
          value={v?.description}
          type="textarea"
          max={12000}
          required
        />
        <div className="grid cards">
          <Field name="language" label="Language" options={['python', 'c']} value={v?.language} />
          <Field
            name="difficulty"
            label="Difficulty"
            options={['beginner', 'intermediate', 'advanced']}
            value={v?.difficulty}
          />
        </div>
        {notes.map(([name, label]) => (
          <Field key={name} name={name} label={label} type="textarea" value={v?.[name]} max={4000} />
        ))}
        <Field
          name="deadline"
          label="Deadline (local time)"
          type="datetime-local"
          value={localDeadline(v?.deadline)}
        />
        <Field
          name="tags"
          label="Concept tags (comma-separated lowercase slugs, up to 12)"
          value={v?.tags.join(', ')}
        />
        <Field name="starter_code" label="Starter code" type="textarea" max={20000} value={v?.starter_code} />
        {editable && <Button submit>{v ? 'Save problem' : 'Create draft'}</Button>}
      </fieldset>
      {action.feedback}
    </form>
  )
}
function CaseForm({
  item,
  base,
  position,
  edit,
}: {
  item?: TestCase
  base: string
  position: number
  edit: boolean
}) {
  const action = useAction()
  return (
    <form
      className="card stack"
      onSubmit={(e) => {
        const form = e.currentTarget,
          data = values(e)
        void action.run(async () => {
          await write(base + '/tests' + (item ? '/' + item.id : ''), item ? 'PUT' : 'POST', {
            ...data,
            position: Number(data.position),
          })
          if (!item) form.reset()
        }, 'Test case saved.')
      }}
    >
      <h2>{item ? 'Test ' + item.position : 'Add test case'}</h2>
      <fieldset disabled={!edit || action.busy} className="stack">
        <div className="grid cards">
          <Field name="position" label="Position" type="number" value={position} min={1} max={20} required />
          <Field
            name="visibility"
            label="Visibility"
            value={item?.visibility}
            options={['public', 'hidden']}
          />
        </div>
        <Field name="input" label="Test input" type="textarea" value={item?.input} max={8000} />
        <Field
          name="expected_output"
          label="Expected output"
          type="textarea"
          value={item?.expected_output}
          max={8000}
        />
        {edit && (
          <div className="actions">
            <Button submit>{item ? 'Save test' : 'Add test'}</Button>
            {item && (
              <Button
                onClick={() => {
                  if (confirm('Remove this test case?'))
                    void action.run(() => write(base + '/tests/' + item.id, 'DELETE'))
                }}
              >
                Remove test
              </Button>
            )}
          </div>
        )}
      </fieldset>
      {action.feedback}
    </form>
  )
}
function RefForm({
  item,
  base,
  edit,
  language,
}: {
  item?: Reference
  base: string
  edit: boolean
  language: Language
}) {
  const action = useAction(),
    [source, setSource] = useState(item?.source_code ?? '')
  function save() {
    if (!edit || !source.trim() || source.length > 20000) return
    void action.run(async () => {
      await write(base + '/references' + (item ? '/' + item.id : ''), item ? 'PUT' : 'POST', {
        source_code: source,
      })
      if (!item) setSource('')
    }, 'Reference saved.')
  }
  return (
    <section className="card stack">
      <div className="spread">
        <h2>{item ? 'Reference solution' : 'New reference solution'}</h2>
        {item && <Badge value={item.validation_status} />}
      </div>
      <Suspense fallback={<Pending />}>
        <Editor
          source={source}
          update={setSource}
          language={language}
          readonly={!edit || action.busy}
          submit={save}
          fontSize={14}
        />
      </Suspense>
      {edit && (
        <div className="actions">
          <Button disabled={!source.trim() || source.length > 20000 || action.busy} onClick={save}>
            {item ? 'Save reference' : 'Add reference'}
          </Button>
          {item && (
            <Button
              disabled={action.busy}
              onClick={() => {
                if (confirm('Remove this reference solution?'))
                  void action.run(() => write(base + '/references/' + item.id, 'DELETE'))
              }}
            >
              Remove reference
            </Button>
          )}
          <small>{source.length} / 20,000</small>
        </div>
      )}
      {action.feedback}
    </section>
  )
}
function Publication({ v, base, edit }: { v: Version; base: string; edit: boolean }) {
  const action = useAction(),
    [report, setReport] = useState<Validation | null>(null)
  const requirements = [
    ['Public test', v.test_cases.some((t) => t.visibility === 'public')],
    ['Hidden test', v.test_cases.some((t) => t.visibility === 'hidden')],
    ['Current passing reference', v.references.some((r) => r.validation_status === 'passed')],
  ] as const
  return (
    <section className="card stack">
      <h2>Publication checklist</h2>
      {requirements.map(([label, ok]) => (
        <p key={label}>
          {ok ? '✓' : '○'} {label}
        </p>
      ))}
      {edit && (
        <div className="actions">
          <Button
            disabled={action.busy || !v.references.length || !v.test_cases.length}
            onClick={() =>
              void action.run(async () => {
                setReport(null)
                setReport(await write(base + '/validate', 'POST'))
              }, 'Validation finished.')
            }
          >
            Validate references
          </Button>
          <Button
            disabled={action.busy || requirements.some(([, ok]) => !ok)}
            onClick={() => {
              if (confirm('Publish this immutable version to enrolled students?'))
                void action.run(() => write(base + '/publish', 'POST'), 'Published.')
            }}
          >
            Publish version
          </Button>
        </div>
      )}
      {report &&
        report.configuration_generation === v.configuration_generation &&
        report.references.map((r) => (
          <div key={r.reference_id}>
            <strong>
              Reference {v.references.findIndex((ref) => ref.id === r.reference_id) + 1} ·{' '}
              {r.validation_status}
            </strong>
            {r.cases.map((c) => (
              <p key={c.position}>
                Test {c.position} · {c.status}
              </p>
            ))}
          </div>
        ))}
      {action.feedback}
    </section>
  )
}
function VersionBody({ v, room, latest }: { v: Version; room: Classroom; latest: Version }) {
  const admin = useAdmin(),
    action = useAction(),
    [tab, setTab] = useState('Problem'),
    [offset, setOffset] = useState(0)
  const [, select] = useSearchParams(),
    root = '/classrooms/' + room.id + '/assignments/' + v.id,
    base = root + '/versions/' + v.version_id
  const versions = useRead<Assignment[]>(root + '/versions?limit=20&offset=' + offset)
  const manage = !admin && !room.archived_at && !v.archived_at,
    edit = manage && !v.published_at
  const free = Array.from({ length: 20 }, (_, i) => i + 1).find(
    (p) => !v.test_cases.some((t) => t.position === p),
  )
  return (
    <>
      <Link className="back" to={prefix + '/classrooms/' + room.id}>
        ← {room.name}
      </Link>
      <PageHeading
        title={v.title}
        text={
          'Version ' +
          v.number +
          ' · ' +
          v.language +
          ' · ' +
          (v.published_at ? 'Immutable published snapshot' : 'Unpublished draft')
        }
      />
      <div className="spread">
        <Badge value={v.status} />
        <div className="actions">
          {!admin && (
            <Link
              className="button secondary"
              to={prefix + '/analytics?classroom_id=' + room.id + '&assignment_id=' + v.id}
            >
              Assignment analytics
            </Link>
          )}
          {manage && v.published_at && latest.published_at && (
            <Button
              disabled={action.busy}
              onClick={() =>
                void action.run(async () => {
                  const draft = await write<Version>(base + '/fork', 'POST')
                  select({ version: draft.version_id })
                }, 'Draft created.')
              }
            >
              Create new draft
            </Button>
          )}
          {manage && (
            <Button
              disabled={action.busy}
              onClick={() => {
                if (confirm('Archive this assignment and close new submissions?'))
                  void action.run(() => write(root + '/archive', 'POST'))
              }}
            >
              Archive assignment
            </Button>
          )}
        </div>
      </div>
      {action.feedback}
      <div className="staff-tabs">
        {['Problem', 'Tests', 'References', 'Publication', 'Versions', 'Submissions'].map((t) => (
          <button aria-pressed={tab === t} key={t} onClick={() => setTab(t)}>
            {t}
          </button>
        ))}
      </div>
      {tab === 'Problem' && <Metadata v={v} base={base} editable={edit} />}
      {tab === 'Tests' && (
        <div className="stack">
          {v.test_cases.map((t) => (
            <CaseForm key={t.id} item={t} base={base} position={t.position} edit={edit} />
          ))}
          {edit && free && <CaseForm key={'new' + free} base={base} position={free} edit />}
          {!edit && !v.test_cases.length && <Empty text="No test cases." />}
        </div>
      )}
      {tab === 'References' && (
        <div className="stack">
          {v.references.map((r) => (
            <RefForm key={r.id} item={r} base={base} edit={edit} language={v.language} />
          ))}
          {edit && v.references.length < 3 && <RefForm base={base} edit language={v.language} />}
          {!edit && !v.references.length && <Empty text="No reference solutions." />}
        </div>
      )}
      {tab === 'Publication' && <Publication v={v} base={base} edit={edit} />}
      {tab === 'Versions' && (
        <section className="card stack">
          <h2>Version history</h2>
          <Load query={versions}>
            {(rows) => (
              <>
                {rows.map((a) => (
                  <button
                    className="staff-row"
                    key={a.version_id}
                    onClick={() => select({ version: a.version_id })}
                  >
                    Version {a.number} · {a.title}
                    <Badge value={a.published_at ? 'published' : 'draft'} />
                  </button>
                ))}
                <Pager count={rows.length} limit={20} offset={offset} move={setOffset} />
              </>
            )}
          </Load>
        </section>
      )}
      {tab === 'Submissions' && <SubmissionList classroom={room.id} assignment={v.id} />}
    </>
  )
}
export function Builder({ create = false }: { create?: boolean }) {
  const { roomId, assignmentId } = useParams(),
    [params] = useSearchParams(),
    version = params.get('version')
  const root = '/classrooms/' + roomId + '/assignments',
    room = useRead<Classroom>('/classrooms/' + roomId)
  const latest = useRead<Version>(create ? '' : root + '/' + assignmentId)
  const selected = useRead<Version>(
    !create && version ? root + '/' + assignmentId + '/versions/' + encodeURIComponent(version) : '',
  )
  return (
    <Load query={room}>
      {(r) =>
        create ? (
          <>
            <PageHeading title="Create assignment" />
            <Metadata base={root} editable={!r.archived_at} />
          </>
        ) : (
          <Load query={latest}>
            {(l) =>
              version ? (
                <Load query={selected}>
                  {(v) => <VersionBody key={v.version_id} v={v} latest={l} room={r} />}
                </Load>
              ) : (
                <VersionBody key={l.version_id} v={l} latest={l} room={r} />
              )
            }
          </Load>
        )
      }
    </Load>
  )
}
