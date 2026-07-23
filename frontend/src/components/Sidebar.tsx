import { NavLink } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'

interface NavItem {
  label: string
  path: string
  roles: Array<'super_admin' | 'org_admin' | 'editor' | 'viewer'>
}

// עוד פריטים (מסמכים / משתמשים / ארגונים / אנליטיקס) יצטרפו לרשימה הזו
// כשהמסכים המתאימים ייבנו — כל אחד עם ה-roles שמורשים לראות אותו.
const NAV_ITEMS: NavItem[] = [{ label: 'צ\'אט', path: '/chat', roles: ['viewer', 'editor', 'org_admin'] }]

const ROLE_LABELS: Record<string, string> = {
  super_admin: 'מנהל-על',
  org_admin: 'מנהל ארגון',
  editor: 'עורך',
  viewer: 'צופה',
}

export function Sidebar() {
  const { user, logout } = useAuth()
  if (!user) return null

  const items = NAV_ITEMS.filter((item) => item.roles.includes(user.role))

  return (
    <aside className="flex h-screen w-60 shrink-0 flex-col border-s border-border bg-surface">
      <div className="px-6 py-6">
        <span className="font-heebo text-2xl font-black tracking-tight text-text">VAULT</span>
      </div>

      <nav className="flex flex-1 flex-col gap-1 px-3">
        {items.map((item) => (
          <NavLink
            key={item.path}
            to={item.path}
            className={({ isActive }) =>
              `rounded-lg px-3 py-2 text-sm font-medium transition-colors duration-150 ${
                isActive ? 'bg-accent text-bg' : 'text-muted hover:bg-border hover:text-text'
              }`
            }
          >
            {item.label}
          </NavLink>
        ))}
      </nav>

      <div className="border-t border-border px-4 py-4">
        <p className="truncate text-sm text-text">{user.full_name}</p>
        <p className="text-xs text-muted">{ROLE_LABELS[user.role] ?? user.role}</p>
        <button
          onClick={logout}
          className="mt-3 w-full rounded-lg border border-border py-1.5 text-xs text-muted transition-colors duration-150 hover:text-text"
        >
          התנתקות
        </button>
      </div>
    </aside>
  )
}
