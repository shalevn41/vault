// Relative by default: in dev the Vite proxy forwards /api to the backend, and
// in docker-compose nginx does the same — same-origin, no CORS involved.
// When the frontend and backend are separate public deployments (e.g. Railway,
// each on its own domain), VITE_API_BASE_URL is baked in at build time instead.
const BASE_URL = import.meta.env.VITE_API_BASE_URL || '/api/v1'

const ACCESS_TOKEN_KEY = 'vault_access_token'
const REFRESH_TOKEN_KEY = 'vault_refresh_token'

export const AUTH_EXPIRED_EVENT = 'vault:auth-expired'

export function getAccessToken(): string | null {
  return localStorage.getItem(ACCESS_TOKEN_KEY)
}

export function getRefreshToken(): string | null {
  return localStorage.getItem(REFRESH_TOKEN_KEY)
}

export function setTokens(access: string, refresh: string): void {
  localStorage.setItem(ACCESS_TOKEN_KEY, access)
  localStorage.setItem(REFRESH_TOKEN_KEY, refresh)
}

export function clearTokens(): void {
  localStorage.removeItem(ACCESS_TOKEN_KEY)
  localStorage.removeItem(REFRESH_TOKEN_KEY)
}

export class ApiError extends Error {
  status: number
  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

async function refreshAccessToken(): Promise<string | null> {
  const refreshToken = getRefreshToken()
  if (!refreshToken) return null
  const res = await fetch(`${BASE_URL}/auth/refresh`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ refresh_token: refreshToken }),
  })
  if (!res.ok) return null
  const data = await res.json()
  localStorage.setItem(ACCESS_TOKEN_KEY, data.access_token)
  return data.access_token as string
}

async function parseErrorMessage(res: Response): Promise<string> {
  try {
    const data = await res.json()
    return data.detail ?? res.statusText
  } catch {
    return res.statusText
  }
}

export async function apiFetch(path: string, options: RequestInit = {}, retried = false): Promise<Response> {
  const token = getAccessToken()
  const headers = new Headers(options.headers)
  if (token) headers.set('Authorization', `Bearer ${token}`)

  const res = await fetch(`${BASE_URL}${path}`, { ...options, headers })

  if (res.status === 401 && !retried && getRefreshToken()) {
    const newToken = await refreshAccessToken()
    if (newToken) {
      return apiFetch(path, options, true)
    }
    clearTokens()
    window.dispatchEvent(new Event(AUTH_EXPIRED_EVENT))
  }

  return res
}

export async function apiJson<T>(path: string, options: RequestInit = {}): Promise<T> {
  const headers = new Headers(options.headers)
  if (options.body && !(options.body instanceof FormData)) {
    headers.set('Content-Type', 'application/json')
  }
  const res = await apiFetch(path, { ...options, headers })
  if (!res.ok) {
    throw new ApiError(res.status, await parseErrorMessage(res))
  }
  if (res.status === 204) return undefined as T
  return res.json() as Promise<T>
}
