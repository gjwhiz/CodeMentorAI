import { useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router'
import type { User } from '../api/contracts'
import { NEW_PASSWORD_REQUIREMENT } from '../auth/passwordPolicy'
import { Badge, Empty, PageHeading, Pager } from '../components/ui'
import { Button, Field, Load, Search, listPath, prefix, useAction, useRead, values, write } from './shared'
function AccountForm({ user }: { user?: User }) {
  const action = useAction(),
    navigate = useNavigate()
  return (
    <form
      className="card stack"
      onSubmit={(e) => {
        const form = e.currentTarget,
          d = values(e)
        if (user && user.role !== d.role && !confirm('Change this account role and revoke its sessions?'))
          return
        void action.run(async () => {
          const result = await write<User>(
            user ? '/admin/users/' + user.id : '/admin/users',
            user ? 'PATCH' : 'POST',
            d,
          )
          if (!user) {
            form.reset()
            navigate(prefix + '/accounts/' + result.id)
          }
        })
      }}
    >
      <h2>{user ? 'Edit account' : 'Create account'}</h2>
      <Field name="full_name" label="Full name" value={user?.full_name} max={120} required />
      <Field name="email" label="Email address" type="email" value={user?.email} max={254} required />
      <Field name="role" label="Role" options={['student', 'teacher', 'admin']} value={user?.role} />
      {!user && (
        <>
          <Field name="temporary_password" label="Temporary password" type="password" required />
          <p className="muted small">{NEW_PASSWORD_REQUIREMENT}</p>
        </>
      )}
      {action.feedback}
      <Button submit disabled={action.busy}>
        {user ? 'Save account' : 'Create account'}
      </Button>
    </form>
  )
}
export function Accounts() {
  const [offset, setOffset] = useState(0),
    [q, setQ] = useState(''),
    [create, setCreate] = useState(false),
    users = useRead<User[]>(listPath('/admin/users', offset, q))
  return (
    <>
      <PageHeading
        title="Accounts"
        action={<Button onClick={() => setCreate(!create)}>{create ? 'Close form' : 'New account'}</Button>}
      />
      <div className="stack">
        {create && <AccountForm />}
        <Search
          label="Search names or emails"
          value={q}
          change={(v) => {
            setQ(v)
            setOffset(0)
          }}
        />
        <Load query={users}>
          {(rows) => (
            <div className="card stack">
              {rows.map((u) => (
                <Link key={u.id} className="staff-row" to={prefix + '/accounts/' + u.id}>
                  <div>
                    <strong>{u.full_name}</strong>
                    <p>{u.email}</p>
                  </div>
                  <span>
                    {u.role} · {u.is_active ? 'Active' : 'Inactive'}
                  </span>
                </Link>
              ))}
              {!rows.length && <Empty text="No matching accounts." />}
              <Pager limit={20} count={rows.length} offset={offset} move={setOffset} />
            </div>
          )}
        </Load>
      </div>
    </>
  )
}
function AccountDetail({ u }: { u: User }) {
  const action = useAction(),
    base = '/admin/users/' + u.id
  return (
    <>
      <Link className="back" to={prefix + '/accounts'}>
        ← Accounts
      </Link>
      <PageHeading title={u.full_name} text={u.email} />
      <div className="stack">
        <section className="card stack">
          <div className="spread">
            <h2>Account status</h2>
            <Badge value={u.is_active ? 'active' : 'inactive'} />
          </div>
          <p>
            Account UUID <code>{u.id}</code>
          </p>
          <p>{u.must_change_password ? 'Password change required' : 'Password change complete'}</p>
          <Button
            disabled={action.busy}
            onClick={() => {
              if (confirm((u.is_active ? 'Deactivate' : 'Reactivate') + ' ' + u.full_name + '?'))
                void action.run(() => write(base, 'PATCH', { is_active: !u.is_active }))
            }}
          >
            {u.is_active ? 'Deactivate account' : 'Reactivate account'}
          </Button>
        </section>
        <AccountForm user={u} />
        <form
          className="card stack"
          onSubmit={(e) => {
            const form = e.currentTarget,
              d = values(e)
            if (confirm('Reset this password and revoke every session for this account?'))
              void action.run(async () => {
                await write(base + '/reset-password', 'POST', d)
                form.reset()
              }, 'Password reset. Deliver the temporary password privately.')
          }}
        >
          <h2>Password reset</h2>
          <Field
            name="temporary_password"
            type="password"
            label="New temporary password"
            required
          />
          <p className="muted small">{NEW_PASSWORD_REQUIREMENT}</p>
          <Button submit disabled={action.busy}>
            Reset password
          </Button>
        </form>
        {action.feedback}
      </div>
    </>
  )
}
export function UserPage() {
  const { userId } = useParams(),
    user = useRead<User>('/admin/users/' + userId)
  return <Load query={user}>{(u) => <AccountDetail key={u.id} u={u} />}</Load>
}
