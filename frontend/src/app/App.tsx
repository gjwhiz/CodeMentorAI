import { StaffHome, StaffSubmissionPage, SubmissionList as StaffSubmissions } from '../staff/oversight'
import { Accounts, UserPage } from '../staff/accounts'
import { Builder } from '../staff/builder'
import { Rooms, RoomPage } from '../staff/classrooms'
import { lazy, Suspense, useEffect } from 'react'
import { Link, Navigate, Outlet, Route, Routes } from 'react-router'
import { LayoutDashboard } from 'lucide-react'
import { session } from './runtime'
import { LoginPage, PasswordPage, useSession } from '../auth/screens'
import { PageHeading, Pending } from '../components/ui'
import { Shell } from '../layouts/Shell'
import { ClassroomPage, ClassroomsPage } from '../features/classrooms'
import { Dashboard } from '../features/dashboard'
import { AssignmentPage } from '../features/assignments'
import { HistoryPage, SubmissionPage } from '../features/submissions'

const AnalyticsPage = lazy(async () => ({default: (await import('../analytics/page')).AnalyticsPage}))

function Authenticated() {
  const auth = useSession()
  if (auth.kind === 'loading') return <Pending text="Restoring your session…" />
  if (auth.kind !== 'authenticated') return <Navigate to="/login" replace />
  if (auth.user.must_change_password) return <Navigate to="/change-password" replace />
  return <Shell key={auth.user.id} user={auth.user} />
}

function Students() {
  const auth = useSession()
  return auth.kind === 'authenticated' && auth.user.role === 'student' ? <Outlet /> : <Navigate to="/denied" replace />
}

function Staff({only}:{only?:'admin'|'teacher'}) {
  const auth=useSession()
  if(auth.kind!=='authenticated' || auth.user.role==='student' || (only && auth.user.role!==only)) return <Navigate to="/denied" replace/>
  return <Outlet/>
}

function Home() {
  const auth = useSession()
  if (auth.kind !== 'authenticated') return null
  if (auth.user.role === 'student') return <Dashboard user={auth.user} />
  return <StaffHome />
}

function Account() {
  const auth = useSession()
  if (auth.kind !== 'authenticated') return null
  return <><PageHeading title="Account settings" /><section className="card account-card">
    <p className="label">Signed in as</p><h2>{auth.user.full_name}</h2><p>{auth.user.email}</p>
    <p className="muted">{auth.user.role === 'admin' ? 'Administrator' : auth.user.role}</p>
    <Link className="button secondary" to="/change-password">Change password</Link>
  </section></>
}

function Missing({ denied = false }: { denied?: boolean }) {
  return <section className="center-screen"><div className="card form-card">
    <h1>{denied ? 'Access denied' : 'Page not found'}</h1><p className="muted">{denied ? 'This page is unavailable to your role.' : 'Check the address or return to the workspace.'}</p>
    <Link className="button primary" to="/"><LayoutDashboard size={17} /> Back to workspace</Link>
  </div></section>
}

export function App() {
  useEffect(() => {
    const detach = session.listen()
    if (session.getSnapshot().kind === 'loading') void session.restore()
    return detach
  }, [])
  return <Routes>
    <Route path="/login" element={<LoginPage />} />
    <Route path="/change-password" element={<PasswordPage />} />
    <Route element={<Authenticated />}>
      <Route index element={<Home />} />
      <Route path="/account" element={<Account />} />
      <Route path="/denied" element={<Missing denied />} />
      <Route element={<Staff/>}>
        <Route path="/manage/classrooms" element={<Rooms/>}/>
        <Route path="/manage/classrooms/:roomId" element={<RoomPage/>}/>
        <Route path="/manage/classrooms/:roomId/assignments/:assignmentId" element={<Builder/>}/>
        <Route path="/manage/submissions" element={<><PageHeading title="Submissions"/><StaffSubmissions/></>}/>
        <Route path="/manage/submissions/:submissionId" element={<StaffSubmissionPage/>}/>
      </Route>
      <Route element={<Staff only="teacher"/>}><Route path="/manage/classrooms/:roomId/new" element={<Builder create/>}/></Route>
      <Route element={<Staff only="teacher"/>}><Route path="/manage/analytics" element={<Suspense fallback={<Pending/>}><AnalyticsPage role="teacher"/></Suspense>}/></Route>
      <Route element={<Staff only="admin"/>}>
        <Route path="/manage/overview" element={<Suspense fallback={<Pending/>}><AnalyticsPage role="admin"/></Suspense>}/>
        <Route path="/manage/accounts" element={<Accounts/>}/><Route path="/manage/accounts/:userId" element={<UserPage/>}/>
      </Route>
      <Route element={<Students />}>
        <Route path="/progress" element={<Suspense fallback={<Pending/>}><AnalyticsPage role="student"/></Suspense>}/>
        <Route path="/classrooms" element={<ClassroomsPage />} />
        <Route path="/classrooms/:classroomId" element={<ClassroomPage />} />
        <Route path="/classrooms/:classroomId/assignments/:assignmentId" element={<AssignmentPage />} />
        <Route path="/submissions" element={<HistoryPage />} />
        <Route path="/submissions/:submissionId" element={<SubmissionPage />} />
      </Route>
    </Route>
    <Route path="*" element={<Missing />} />
  </Routes>
}
