import { useQueries, useQuery } from '@tanstack/react-query'
import { ArrowRight, BookOpen, CalendarDays, ClipboardList, Timer } from 'lucide-react'
import { Link } from 'react-router'
import type { Assignment, Submission, User } from '../api/contracts'
import { get } from '../app/runtime'
import { AssignmentCard, assignmentPath, Empty, LabelledDate, PageHeading, Pending, Problem } from '../components/ui'
import { ClassroomCard, useClassrooms } from './classrooms'
import { SubmissionList } from './submissions'

export function Dashboard({ user }: { user: User }) {
  const classrooms = useClassrooms(0, 100)
  const recent = useQuery({ queryKey: ['submissions', 'recent'],
    queryFn: ({ signal }) => get<Submission[]>('/submissions?limit=5', signal) })
  const active = (classrooms.data ?? []).filter(item => !item.archived_at).slice(0, 12)
  const queries = useQueries({ queries: active.map(room => ({
    queryKey: ['dashboard-assignments', room.id],
    queryFn: ({ signal }: { signal: AbortSignal }) => get<Assignment[]>(`/classrooms/${room.id}/assignments?archived=false&limit=20`, signal),
  })) })
  const available = queries.flatMap(item => item.error ? [] : item.data ?? [])
  const deadlines = available.filter(item => item.deadline && new Date(item.deadline).getTime() > Date.now())
    .sort((a, b) => String(a.deadline).localeCompare(String(b.deadline))).slice(0, 3)
  const names = new Map(available.map(item => [item.id, item.title]))
  const queueCount = recent.data?.filter(item => item.status === 'queued' || item.status === 'running').length
  return <>
    <PageHeading title={`Welcome, ${user.full_name.trim().split(/\s+/)[0]}`} text="Pick up an assignment, check a submission, or join a new classroom."
      action={<Link to="/classrooms" className="button primary"><BookOpen size={18} /> My classrooms</Link>} />
    <div className="grid metrics">
      <div className="card metric"><BookOpen aria-hidden size={20} /><div><span>Classrooms loaded</span><strong>{classrooms.data?.length ?? '—'}</strong></div></div>
      <div className="card metric"><ClipboardList aria-hidden size={20} /><div><span>Available assignments shown</span><strong>{classrooms.isPending || queries.some(item => item.isPending) ? '—' : available.length}</strong></div></div>
      <div className="card metric"><Timer aria-hidden size={20} /><div><span>In progress among recent</span><strong>{queueCount ?? '—'}</strong></div></div>
    </div>
    <div className="dashboard-grid">
      <section className="section"><div className="spread"><h2>Available assignments</h2><Link className="text-link" to="/classrooms">Browse classrooms <ArrowRight size={16} /></Link></div>
        {classrooms.isPending || queries.some(item => item.isPending) ? <Pending /> : <>
          <Problem error={classrooms.error ?? queries.find(item => item.error)?.error} />
          {available.length ? <div className="grid assignment-grid">{available.slice(0, 4).map(item => <AssignmentCard key={item.id} item={item} />)}</div>
            : !classrooms.error && <Empty text="No published assignments available in your open classrooms." />}
        </>}
      </section>
      <section className="section"><h2>Upcoming deadlines</h2><div className="card schedule">
        {deadlines.length ? deadlines.map(item => <Link className="schedule-row" key={item.id} to={assignmentPath(item)}>
          <CalendarDays size={19} aria-hidden /><span>{item.title}<small><LabelledDate value={item.deadline} /></small></span>
        </Link>) : <Empty text="No upcoming deadlines among loaded assignments." />}
      </div></section>
    </div>
    <section className="section"><div className="spread"><h2>Recent submissions</h2><Link className="text-link" to="/submissions">View history <ArrowRight size={16} /></Link></div>
      {recent.isPending && <Pending />}
      <Problem error={recent.error} retry={() => void recent.refetch()} />
      {recent.data && <SubmissionList items={recent.data} names={names} />}
    </section>
    {classrooms.data?.length ? <section className="section"><h2>Your classrooms</h2><div className="grid cards">{classrooms.data.slice(0, 4).map(item => <ClassroomCard classroom={item} key={item.id} />)}</div></section> : null}
  </>
}
