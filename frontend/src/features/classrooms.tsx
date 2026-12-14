import { useState, type FormEvent } from 'react'
import { useMutation, useQuery } from '@tanstack/react-query'
import { ArrowRight, BookOpen, Plus } from 'lucide-react'
import { Link, useNavigate, useParams } from 'react-router'
import type { Assignment, Classroom } from '../api/contracts'
import { get, post, queryClient } from '../app/runtime'
import { AssignmentCard, Badge, Empty, PageHeading, Pager, Pending, Problem } from '../components/ui'

const limit = 24
export function useClassrooms(offset = 0, size = limit) {
  return useQuery({ queryKey: ['classrooms', offset, size],
    queryFn: ({ signal }) => get<Classroom[]>(`/classrooms?limit=${size}&offset=${offset}`, signal) })
}

export function ClassroomCard({ classroom }: { classroom: Classroom }) {
  return <Link className="card linked" to={`/classrooms/${classroom.id}`}>
    <div className="spread"><span className="decor-icon"><BookOpen size={19} aria-hidden /></span><ArrowRight size={17} aria-hidden /></div>
    <h3>{classroom.name}</h3><p className="muted small">{classroom.subject} · {classroom.semester} {classroom.academic_year}</p>
    {classroom.archived_at && <Badge value="archived" />}
  </Link>
}

export function ClassroomsPage() {
  const [offset, move] = useState(0)
  const classrooms = useClassrooms(offset)
  const navigate = useNavigate()
  const join = useMutation({
    mutationFn: (code: string) => post<Classroom>('/classrooms/join', { code }),
    onSuccess: (classroom) => {
      void queryClient.invalidateQueries({ queryKey: ['classrooms'] })
      navigate(`/classrooms/${classroom.id}`)
    },
  })
  function joinClassroom(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!join.isPending) join.mutate(String(new FormData(event.currentTarget).get('code')).trim())
  }
  return <>
    <PageHeading title="Classrooms" text="Open a classroom to find your published assignments." />
    <section className="card join-card"><div><h2>Join a classroom</h2><p className="small muted">Enter the join code shared by your teacher.</p></div>
      <form onSubmit={joinClassroom} className="inline-form"><label><span className="sr-only">Join code</span><input name="code" placeholder="Classroom join code" autoComplete="off" spellCheck={false} maxLength={64} required /></label>
        <button className="button primary" disabled={join.isPending}><Plus size={17} /> {join.isPending ? 'Joining…' : 'Join classroom'}</button></form>
      <Problem error={join.error} />
    </section>
    {classrooms.isPending && <Pending />}
    <Problem error={classrooms.error} retry={() => void classrooms.refetch()} />
    {classrooms.data && <>
      {classrooms.data.length ? <div className="grid cards">{classrooms.data.map(classroom => <ClassroomCard key={classroom.id} classroom={classroom} />)}</div>
        : <Empty text={offset ? 'No classrooms on this page.' : 'You have not joined a classroom yet.'} />}
      <Pager offset={offset} count={classrooms.data.length} limit={limit} move={move} />
    </>}
  </>
}

export function ClassroomPage() {
  const { classroomId } = useParams()
  const [filters, setFilters] = useState({ q: '', archived: '' })
  const [offset, move] = useState(0)
  const classroom = useQuery({ queryKey: ['classroom', classroomId],
    queryFn: ({ signal }) => get<Classroom>(`/classrooms/${classroomId}`, signal) })
  const assignments = useQuery({
    queryKey: ['assignments', classroomId, filters, offset], enabled: !!classroom.data,
    queryFn: ({ signal }) => {
      const params = new URLSearchParams({ limit: String(limit), offset: String(offset) })
      if (filters.q) params.set('q', filters.q)
      if (filters.archived) params.set('archived', filters.archived)
      return get<Assignment[]>(`/classrooms/${classroomId}/assignments?${params}`, signal)
    },
  })
  if (classroom.isPending) return <Pending />
  if (!classroom.data || classroom.error) return <Problem error={classroom.error} retry={() => void classroom.refetch()} />
  const data = classroom.data
  return <>
    <Link className="back" to="/classrooms">← Classrooms</Link>
    <PageHeading title={data.name} text={`${data.subject} · ${data.semester} ${data.academic_year}`} action={data.archived_at && <Badge value="archived" />} />
    {data.description && <p className="description">{data.description}</p>}
    {data.archived_at && <p className="notice">This classroom is archived. You can still read assignments, but submissions are closed.</p>}
    <section className="section">
      <h2>Assignments</h2>
      <form className="inline-form filters" onSubmit={(event) => {
        event.preventDefault(); const form = new FormData(event.currentTarget)
        setFilters({ q: String(form.get('q')).trim(), archived: String(form.get('archived')) }); move(0)
      }}>
        <label><span className="sr-only">Search assignments</span><input placeholder="Search assignments" name="q" maxLength={120} /></label>
        <label><span className="sr-only">Archive status</span><select name="archived"><option value="">All statuses</option><option value="false">Open</option><option value="true">Archived</option></select></label>
        <button className="button secondary">Apply filters</button>
      </form>
      {assignments.isPending && <Pending />}
      <Problem error={assignments.error} retry={() => void assignments.refetch()} />
      {assignments.data && !assignments.error && <>
        {assignments.data.length ? <div className="grid cards">{assignments.data.map(item => <AssignmentCard key={item.id} item={item} />)}</div>
          : <Empty text={filters.q || filters.archived ? 'No assignments match these filters.' : 'No published assignments yet.'} />}
        <Pager offset={offset} count={assignments.data.length} limit={limit} move={move} />
      </>}
    </section>
  </>
}
