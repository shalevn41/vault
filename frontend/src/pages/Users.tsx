import { useCallback, useEffect, useState, type FormEvent } from 'react'
import { EmptyState, Layout, PageHeader } from '../components/Layout'
import { Field, inputClass, Modal, primaryButtonClass, secondaryButtonClass } from '../components/Modal'
import { apiJson, ApiError } from '../lib/api'
import { ROLE_LABELS, type Role } from '../lib/nav'
import { useAuth } from '../context/AuthContext'

interface OrgUser {
  id: number
  email: string
  full_name: string
  role: Role
  status: 'active' | 'disabled'
  last_login: string | null
}

export function Users() {
  const { user: me } = useAuth()
  const [users, setUsers] = useState<OrgUser[] | null>(null)
  const [showCreate, setShowCreate] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const load = useCallback(async () => {
    try {
      setUsers(await apiJson<OrgUser[]>('/users'))
    } catch {
      setError('לא הצלחנו לטעון את רשימת המשתמשים')
    }
  }, [])

  useEffect(() => {
    load()
  }, [load])

  async function setStatus(target: OrgUser, status: 'active' | 'disabled') {
    setError(null)
    try {
      if (status === 'disabled') {
        await apiJson(`/users/${target.id}`, { method: 'DELETE' })
      } else {
        await apiJson(`/users/${target.id}`, { method: 'PATCH', body: JSON.stringify({ status }) })
      }
      await load()
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'הפעולה נכשלה')
    }
  }

  return (
    <Layout>
      <PageHeader
        title="משתמשים"
        action={
          <button className={primaryButtonClass} onClick={() => setShowCreate(true)}>
            משתמש חדש
          </button>
        }
      />

      <div className="flex flex-1 flex-col overflow-y-auto px-8 py-6">
        {error && <p className="mb-4 text-sm text-error">{error}</p>}

        {users === null ? (
          <p className="text-muted">טוען...</p>
        ) : users.length === 0 ? (
          <EmptyState message="אין עדיין משתמשים בארגון" />
        ) : (
          <table className="w-full text-right text-sm">
            <thead>
              <tr className="border-b border-border text-xs text-muted">
                <th className="py-3 font-normal">שם</th>
                <th className="py-3 font-normal">אימייל</th>
                <th className="py-3 font-normal">תפקיד</th>
                <th className="py-3 font-normal">סטטוס</th>
                <th className="py-3 font-normal"></th>
              </tr>
            </thead>
            <tbody>
              {users.map((u) => {
                // Mirrors the server rule: an org_admin may not change another
                // org_admin's role or status — only a super_admin can.
                const locked = u.role === 'org_admin'
                return (
                  <tr key={u.id} className="border-b border-border/50">
                    <td className="py-3 text-text">
                      {u.full_name}
                      {u.id === me?.id && <span className="me-2 text-xs text-muted"> (אתה)</span>}
                    </td>
                    <td className="py-3 text-muted">{u.email}</td>
                    <td className="py-3 text-muted">{ROLE_LABELS[u.role]}</td>
                    <td className="py-3">
                      <span
                        className={`rounded-full border px-2.5 py-0.5 text-xs ${
                          u.status === 'active' ? 'border-accent/40 text-accent' : 'border-border text-muted'
                        }`}
                      >
                        {u.status === 'active' ? 'פעיל' : 'מושבת'}
                      </span>
                    </td>
                    <td className="py-3">
                      <div className="flex justify-end">
                        {locked ? (
                          <span className="text-xs text-muted" title="רק מנהל-על רשאי לשנות מנהל ארגון">
                            מנוהל ע״י מנהל-על
                          </span>
                        ) : u.status === 'active' ? (
                          <button
                            className="text-xs text-muted transition-colors duration-150 hover:text-error"
                            onClick={() => setStatus(u, 'disabled')}
                          >
                            השבתה
                          </button>
                        ) : (
                          <button
                            className="text-xs text-muted transition-colors duration-150 hover:text-text"
                            onClick={() => setStatus(u, 'active')}
                          >
                            הפעלה
                          </button>
                        )}
                      </div>
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        )}
      </div>

      {showCreate && (
        <CreateUserModal
          onClose={() => setShowCreate(false)}
          onCreated={() => {
            setShowCreate(false)
            load()
          }}
        />
      )}
    </Layout>
  )
}

function CreateUserModal({ onClose, onCreated }: { onClose: () => void; onCreated: () => void }) {
  const [email, setEmail] = useState('')
  const [fullName, setFullName] = useState('')
  const [password, setPassword] = useState('')
  const [role, setRole] = useState<'editor' | 'viewer'>('viewer')
  const [error, setError] = useState<string | null>(null)
  const [saving, setSaving] = useState(false)

  async function submit(e: FormEvent) {
    e.preventDefault()
    setSaving(true)
    setError(null)
    try {
      await apiJson('/users', {
        method: 'POST',
        body: JSON.stringify({ email, full_name: fullName, password, role }),
      })
      onCreated()
    } catch (err) {
      if (err instanceof ApiError && err.status === 409) setError('האימייל כבר בשימוש')
      else setError('היצירה נכשלה')
    } finally {
      setSaving(false)
    }
  }

  return (
    <Modal title="משתמש חדש" onClose={onClose}>
      <form onSubmit={submit} className="flex flex-col gap-4">
        <Field label="שם מלא">
          <input className={inputClass} required autoFocus value={fullName} onChange={(e) => setFullName(e.target.value)} />
        </Field>
        <Field label="אימייל">
          <input className={inputClass} type="email" required value={email} onChange={(e) => setEmail(e.target.value)} />
        </Field>
        <Field label="סיסמה">
          <input className={inputClass} type="password" required minLength={8} value={password} onChange={(e) => setPassword(e.target.value)} />
        </Field>
        <Field label="תפקיד">
          <select className={inputClass} value={role} onChange={(e) => setRole(e.target.value as 'editor' | 'viewer')}>
            <option value="viewer">צופה — צ'אט בלבד</option>
            <option value="editor">עורך — ניהול מסמכים</option>
          </select>
        </Field>

        {error && <p className="text-sm text-error">{error}</p>}

        <div className="mt-2 flex justify-start gap-2">
          <button type="submit" className={primaryButtonClass} disabled={saving}>
            {saving ? 'יוצר...' : 'יצירה'}
          </button>
          <button type="button" className={secondaryButtonClass} onClick={onClose}>
            ביטול
          </button>
        </div>
      </form>
    </Modal>
  )
}
