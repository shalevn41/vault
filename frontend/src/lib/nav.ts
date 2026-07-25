export type Role = 'super_admin' | 'org_admin' | 'editor' | 'viewer'

export interface NavItem {
  label: string
  path: string
  roles: Role[]
}

/** Single source of truth for navigation AND route guards — the sidebar, the
 *  route guards and the post-login landing page all derive from this list. */
export const NAV_ITEMS: NavItem[] = [
  { label: "צ'אט", path: '/chat', roles: ['viewer', 'editor', 'org_admin'] },
  { label: 'מסמכים', path: '/documents', roles: ['editor'] },
  { label: 'אנליטיקס', path: '/analytics', roles: ['editor', 'org_admin'] },
  { label: 'משתמשים', path: '/users', roles: ['org_admin'] },
  { label: 'ארגונים', path: '/orgs', roles: ['super_admin'] },
]

export function navItemsForRole(role: Role): NavItem[] {
  return NAV_ITEMS.filter((item) => item.roles.includes(role))
}

/** Where a user lands after login. super_admin has no org_id, so it must never
 *  default to /chat — that endpoint would reject it with 403. */
export function defaultPathForRole(role: Role): string {
  return navItemsForRole(role)[0]?.path ?? '/login'
}

export const ROLE_LABELS: Record<Role, string> = {
  super_admin: 'מנהל-על',
  org_admin: 'מנהל ארגון',
  editor: 'עורך',
  viewer: 'צופה',
}
