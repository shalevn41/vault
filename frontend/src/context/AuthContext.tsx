import { createContext, useContext, useEffect, useState, type ReactNode } from 'react'
import { AUTH_EXPIRED_EVENT, apiJson, clearTokens, getAccessToken, setTokens } from '../lib/api'

export interface User {
  id: number
  email: string
  full_name: string
  role: 'super_admin' | 'org_admin' | 'editor' | 'viewer'
  status: string
  org_id: number | null
  last_login: string | null
}

interface LoginResponse {
  access_token: string
  refresh_token: string
  token_type: string
  user: User
}

interface AuthContextValue {
  user: User | null
  loading: boolean
  login: (email: string, password: string) => Promise<void>
  logout: () => void
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined)

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    async function restoreSession() {
      if (!getAccessToken()) {
        setLoading(false)
        return
      }
      try {
        const me = await apiJson<User>('/auth/me')
        setUser(me)
      } catch {
        clearTokens()
        setUser(null)
      } finally {
        setLoading(false)
      }
    }
    restoreSession()

    function handleAuthExpired() {
      setUser(null)
    }
    window.addEventListener(AUTH_EXPIRED_EVENT, handleAuthExpired)
    return () => window.removeEventListener(AUTH_EXPIRED_EVENT, handleAuthExpired)
  }, [])

  async function login(email: string, password: string) {
    const data = await apiJson<LoginResponse>('/auth/login', {
      method: 'POST',
      body: JSON.stringify({ email, password }),
    })
    setTokens(data.access_token, data.refresh_token)
    setUser(data.user)
  }

  function logout() {
    clearTokens()
    setUser(null)
  }

  return <AuthContext.Provider value={{ user, loading, login, logout }}>{children}</AuthContext.Provider>
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('useAuth must be used within AuthProvider')
  return ctx
}
