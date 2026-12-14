import { useState } from 'react'
import { ChartNoAxesCombined, BookOpen, ChevronLeft, ChevronRight, History, LayoutDashboard, LogOut, Menu, Moon, Settings, Sun, Terminal, Users, X } from 'lucide-react'
import { Link, NavLink, Outlet, useLocation } from 'react-router'
import { session } from '../app/runtime'
import type { User } from '../api/contracts'
import { Problem } from '../components/ui'

const roleLabels = { student: 'Student', teacher: 'Teacher', admin: 'Administrator' }

export function Shell({ user }: { user: User }) {
  const [collapsed, setCollapsed] = useState(false)
  const [openAt, setOpenAt] = useState<string | null>(null)
  const [error, setError] = useState<unknown>(null)
  const [dark, setDark] = useState(document.documentElement.dataset.theme === 'dark')
  const { key } = useLocation()
  const mobileOpen = openAt === key
  function toggleTheme() {
    const next = !dark
    document.documentElement.dataset.theme = next ? 'dark' : 'light'
    localStorage.setItem('codementor-theme', next ? 'dark' : 'light')
    setDark(next)
  }
  const links = user.role === 'student'
    ? [{ to: '/', text: 'Overview', Icon: LayoutDashboard }, { to: '/classrooms', text: 'Classrooms', Icon: BookOpen }, { to: '/submissions', text: 'Submissions', Icon: History }]
    : [{ to: '/', text: 'Overview', Icon: LayoutDashboard }, { to: '/manage/classrooms', text: 'Classrooms', Icon: BookOpen },
      { to: '/manage/submissions', text: 'Submissions', Icon: History },
      ...(user.role === 'admin' ? [{ to: '/manage/accounts', text: 'Accounts', Icon: Users }] : [])]
  const analytics = { student: ['/progress', 'My progress'], teacher: ['/manage/analytics', 'Classroom analytics'],
    admin: ['/manage/overview', 'Academic overview'] }[user.role]
  links.push({ to: analytics[0], text: analytics[1], Icon: ChartNoAxesCombined })
  return <div onKeyDown={(event) => { if (event.key === "Escape" && mobileOpen) setOpenAt(null) }} className={`shell ${collapsed ? 'collapsed' : ''} ${mobileOpen ? 'mobile-open' : ''}`}>
    <a href="#main" className="skip-link">Skip to content</a>
    {mobileOpen && <button className="scrim" aria-label="Dismiss navigation overlay" tabIndex={-1} onClick={() => setOpenAt(null)} />}
    <aside className="sidebar" aria-label="Workspace sidebar">
      <Link to="/" className="brand" title="CodeMentor AI"><span className="brand-icon"><Terminal size={21} aria-hidden /></span><span>CodeMentor AI</span></Link>
      <button className="icon mobile-close" aria-label="Close navigation menu" onClick={() => setOpenAt(null)}><X size={20} /></button>
      <nav className="nav" aria-label="Workspace">
        {links.map(({ to, text, Icon }) => <NavLink end={to === '/'} key={to} to={to} title={text} aria-label={text}><Icon size={18} aria-hidden /><span>{text}</span></NavLink>)}
      </nav>
      <nav className="nav sidebar-bottom" aria-label="Account"><NavLink to="/account" aria-label="Account settings" title="Account settings"><Settings size={18} aria-hidden /><span>Account settings</span></NavLink></nav>
      <button className="button quiet collapse-control" aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'} onClick={() => setCollapsed(!collapsed)}>{collapsed ? <ChevronRight size={17} /> : <ChevronLeft size={17} />}<span>Collapse</span></button>
    </aside>
    <div className="shell-body">
      <header className="header">
        <button className="icon mobile-toggle" aria-label={mobileOpen ? 'Close navigation' : 'Open navigation'} aria-expanded={mobileOpen} onClick={() => setOpenAt(mobileOpen ? null : key)}>{mobileOpen ? <X size={22} /> : <Menu size={22} />}</button>
        <span className="header-title">{roleLabels[user.role]} workspace</span>
        <div className="header-account">
          <button className="icon" aria-label={dark ? 'Switch to light theme' : 'Switch to dark theme'} onClick={toggleTheme}>{dark ? <Sun size={19} /> : <Moon size={19} />}</button>
          <Link to="/account" className="identity"><span className="avatar" aria-hidden>{user.full_name.trim().split(/\s+/).slice(0, 2).map(part => part[0]).join('')}</span><span>{user.full_name}<small>{roleLabels[user.role]}</small></span></Link>
          <button className="icon" title="Sign out" aria-label="Sign out" onClick={() => void session.logout().catch(setError)}><LogOut size={18} /></button>
        </div>
      </header>
      <main id="main" className="main" tabIndex={-1}><Problem error={error} /><Outlet /></main>
    </div>
  </div>
}
