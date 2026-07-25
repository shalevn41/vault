import { useCallback, useEffect, useState, type FormEvent } from 'react'
import { EmptyState, Layout, PageHeader } from '../components/Layout'
import { Field, inputClass, Modal, primaryButtonClass, secondaryButtonClass } from '../components/Modal'
import { apiJson, ApiError } from '../lib/api'
import { ROLE_LABELS, type Role } from '../lib/nav'

interface Org {
  id: number
  name: string
  slug: string
  status: 'active' | 'suspended'
  created_at: string
}

interface OrgUser {
  id: number
  email: string
  full_name: string
  role: Role
  status: 'active' | 'disabled'
}

export function Orgs() {
  const [orgs, setOrgs] = useState<Org[] | null>(null)
  const [expanded, setExpanded] = useState<number | null>(null)
  const [showCreate, setShowCreate] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const load = useCallback(async () => {
    try {
      setOrgs(await apiJson<Org[]>('/orgs'))
    } catch {
      setError('לא הצלחנו לטעון את רשימת הארגונים')
    }
  }, [])

  useEffect(() => {
    load()
  }, [load])

  async function toggleSuspend(org: Org) {
    const next = org.status === 'active' ? 'suspended' : 'active'
    if (next === 'suspended' && !confirm(`להשעות את "${org.name}"? כל המשתמשים שלו יאבדו גישה מיידית.`)) return
    setError(null)
    try {
      await apiJson(`/orgs/${org.id}`, { method: 'PATCH', body: JSON.stringify({ status: next }) })
      await load()
    } catch {
      setError('שינוי הסטטוס נכשל')
    }
  }

  return (
    <Layout>
      <PageHeader
        title="ארגונים"
        action={
          <button className={primaryButtonClass} onClick={() => setShowCreate(true)}>
            ארגון חדש
          </button>
        }
      />

      <div className="flex flex-1 flex-col overflow-y-auto px-8 py-6">
        {error && <p className="mb-4 text-sm text-error">{error}</p>}

        {orgs === null ? (
          <p className="text-muted">טוען...</p>
        ) : orgs.length === 0 ? (
          <EmptyState message="עדיין אין ארגונים — צור את הארגון הראשון" />
        ) : (
          <div className="flex flex-col gap-3">
            {orgs.map((org) => (
              <div key={org.id} className="rounded-2xl border border-border bg-surface">
                <div className="flex items-center justify-between px-5 py-4">
                  <div>
                    <p className="text-text">{org.name}</p>
                    <p className="text-xs text-muted">{org.slug}</p>
                  </div>
                  <div className="flex items-center gap-4">
                    <span
                      className={`rounded-full border px-2.5 py-0.5 text-xs ${
                        org.status === 'active' ? 'border-accent/40 text-accent' : 'border-error/40 text-error'
                      }`}
                    >
                      {org.status === 'active' ? 'פעיל' : 'מושעה'}
                    </span>
                    <button
                      className="text-xs text-muted transition-colors duration-150 hover:text-text"
                      onClick={() => toggleSuspend(org)}
                    >
                      {org.status === 'active' ? 'השעיה' : 'הפעלה'}
                    </button>
                    <button
                      className="text-xs text-muted transition-colors duration-150 hover:text-text"
                      onClick={() => setExpanded(expanded === org.id ? null : org.id)}
                    >
                      {expanded === org.id ? 'סגירה' : 'משתמשים'}
                    </button>
                  </div>
                </div>

                {expanded === org.id && <OrgUsersPanel orgId={org.id} />}
              </div>
            ))}
          </div>
        )}
      </div>

      {showCreate && (
        <CreateOrgModal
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

function OrgUsersPanel({ orgId }: { orgId: number }) {
  const [users, setUsers] = useState<OrgUser[] | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [showCreate, setShowCreate] = useState(false)

  const load = useCallback(async () => {
    try {
      setUsers(await apiJson<OrgUser[]>(`/orgs/${orgId}/users`))
    } catch {
      setError('טעינת המשתמשים נכשלה')
    }
  }, [orgId])

  useEffect(() => {
    load()
  }, [load])

  async function changeRole(u: OrgUser, role: Role) {
    setError(null)
    try {
      await apiJson(`/orgs/${orgId}/users/${u.id}`, { method: 'PATCH', body: JSON.stringify({ role }) })
      await load()
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'העדכון נכשל')
    }
  }

  async function toggleStatus(u: OrgUser) {
    setError(null)
    try {
      const status = u.status === 'active' ? 'disabled' : 'active'
      await apiJson(`/orgs/${orgId}/users/${u.id}`, { method: 'PATCH', body: JSON.stringify({ status }) })
      await load()
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'העדכון נכשל')
    }
  }

  async function remove(u: OrgUser) {
    if (!confirm(`למחוק את ${u.email}?`)) return
    setError(null)
    try {
      await apiJson(`/orgs/${orgId}/users/${u.id}`, { method: 'DELETE' })
      await load()
    } catch (err) {
      // 409 = the user has history; the server tells us to deactivate instead.
      setError(
        err instanceof ApiError && err.status === 409
          ? 'למשתמש יש היסטוריית פעילות ולכן אי אפשר למחוק אותו — יש להשבית אותו במקום'
          : 'המחיקה נכשלה',
      )
    }
  }

  return (
    <div className="border-t border-border px-5 py-4">
      <div className="mb-3 flex items-center justify-between">
        <span className="text-xs text-muted">משתמשי הארגון</span>
        <button className="text-xs text-accent transition-opacity duration-150 hover:opacity-80" onClick={() => setShowCreate(true)}>
          + הוספת משתמש
        </button>
      </div>

      {error && <p className="mb-3 text-sm text-error">{error}</p>}

      {users === null ? (
        <p className="text-sm text-muted">טוען...</p>
      ) : users.length === 0 ? (
        <p className="text-sm text-muted">אין משתמשים בארגון הזה</p>
      ) : (
        <table className="w-full text-right text-sm">
          <tbody>
            {users.map((u) => (
              <tr key={u.id} className="border-b border-border/40 last:border-0">
                <td className="py-2 text-text">{u.full_name}</td>
                <td className="py-2 text-muted">{u.email}</td>
                <td className="py-2">
                  <select
                    className="rounded-lg border border-border bg-bg px-2 py-1 text-xs text-text outline-none focus:border-accent"
                    value={u.role}
                    onChange={(e) => changeRole(u, e.target.value as Role)}
                  >
                    <option value="org_admin">{ROLE_LABELS.org_admin}</option>
                    <option value="editor">{ROLE_LABELS.editor}</option>
                    <option value="viewer">{ROLE_LABELS.viewer}</option>
                  </select>
                </td>
                <td className="py-2">
                  <span className={`text-xs ${u.status === 'active' ? 'text-accent' : 'text-muted'}`}>
                    {u.status === 'active' ? 'פעיל' : 'מושבת'}
                  </span>
                </td>
                <td className="py-2">
                  <div className="flex justify-end gap-3">
                    <button className="text-xs text-muted hover:text-text" onClick={() => toggleStatus(u)}>
                      {u.status === 'active' ? 'השבתה' : 'הפעלה'}
                    </button>
                    <button className="text-xs text-muted hover:text-error" onClick={() => remove(u)}>
                      מחיקה
                    </button>
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}

      {showCreate && (
        <CreateOrgUserModal
          orgId={orgId}
          onClose={() => setShowCreate(false)}
          onCreated={() => {
            setShowCreate(false)
            load()
          }}
        />
      )}
    </div>
  )
}

function CreateOrgModal({ onClose, onCreated }: { onClose: () => void; onCreated: () => void }) {
  const [name, setName] = useState('')
  const [slug, setSlug] = useState('')
  const [adminName, setAdminName] = useState('')
  const [adminEmail, setAdminEmail] = useState('')
  const [adminPassword, setAdminPassword] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [saving, setSaving] = useState(false)

  async function submit(e: FormEvent) {
    e.preventDefault()
    setSaving(true)
    setError(null)
    try {
      await apiJson('/orgs', {
        method: 'POST',
        body: JSON.stringify({
          name,
          slug,
          admin_full_name: adminName,
          admin_email: adminEmail,
          admin_password: adminPassword,
        }),
      })
      onCreated()
    } catch (err) {
      if (err instanceof ApiError && err.status === 409) setError('ה-slug או האימייל כבר בשימוש')
      else setError('היצירה נכשלה')
    } finally {
      setSaving(false)
    }
  }

  return (
    <Modal title="ארגון חדש" onClose={onClose}>
      <form onSubmit={submit} className="flex flex-col gap-4">
        <Field label="שם הארגון">
          <input className={inputClass} required autoFocus value={name} onChange={(e) => setName(e.target.value)} />
        </Field>
        <Field label="מזהה (slug באנגלית)">
          <input className={inputClass} required dir="ltr" value={slug} onChange={(e) => setSlug(e.target.value)} />
        </Field>

        <p className="mt-2 text-xs text-muted">מנהל הארגון הראשון</p>

        <Field label="שם מלא">
          <input className={inputClass} required value={adminName} onChange={(e) => setAdminName(e.target.value)} />
        </Field>
        <Field label="אימייל">
          <input className={inputClass} type="email" required value={adminEmail} onChange={(e) => setAdminEmail(e.target.value)} />
        </Field>
        <Field label="סיסמה">
          <input
            className={inputClass}
            type="password"
            required
            minLength={8}
            value={adminPassword}
            onChange={(e) => setAdminPassword(e.target.value)}
          />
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

function CreateOrgUserModal({ orgId, onClose, onCreated }: { orgId: number; onClose: () => void; onCreated: () => void }) {
  const [email, setEmail] = useState('')
  const [fullName, setFullName] = useState('')
  const [password, setPassword] = useState('')
  const [role, setRole] = useState<Role>('viewer')
  const [error, setError] = useState<string | null>(null)
  const [saving, setSaving] = useState(false)

  async function submit(e: FormEvent) {
    e.preventDefault()
    setSaving(true)
    setError(null)
    try {
      await apiJson(`/orgs/${orgId}/users`, {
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
    <Modal title="משתמש חדש בארגון" onClose={onClose}>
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
          <select className={inputClass} value={role} onChange={(e) => setRole(e.target.value as Role)}>
            <option value="org_admin">{ROLE_LABELS.org_admin}</option>
            <option value="editor">{ROLE_LABELS.editor}</option>
            <option value="viewer">{ROLE_LABELS.viewer}</option>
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
