// fetch wrapper: adds the JWT, refreshes once on 401, throws ApiError{status, code, message, fields}.

export const API_BASE_URL: string = import.meta.env.VITE_API_BASE_URL ?? 'http://localhost:8000'

const ACCESS_KEY = 'panipala.access'
const REFRESH_KEY = 'panipala.refresh'
export const LOGOUT_EVENT = 'panipala:logout'

export class ApiError extends Error {
  status: number
  code: string
  fields: Record<string, unknown>

  constructor(status: number, code: string, message: string, fields: Record<string, unknown> = {}) {
    super(message)
    this.status = status
    this.code = code
    this.fields = fields
  }
}

export const tokens = {
  access: () => localStorage.getItem(ACCESS_KEY),
  refresh: () => localStorage.getItem(REFRESH_KEY),
  set(access: string, refresh: string) {
    localStorage.setItem(ACCESS_KEY, access)
    localStorage.setItem(REFRESH_KEY, refresh)
  },
  clear() {
    localStorage.removeItem(ACCESS_KEY)
    localStorage.removeItem(REFRESH_KEY)
  },
}

const url = (path: string) => `${API_BASE_URL}/api/${path.replace(/^\//, '')}`

type RefreshOutcome = 'ok' | 'rejected' | 'offline'

let refreshing: Promise<RefreshOutcome> | null = null

/** One refresh at a time; concurrent 401s wait for the same attempt. */
function refreshTokens(): Promise<RefreshOutcome> {
  const refresh = tokens.refresh()
  if (!refresh) return Promise.resolve('rejected')
  refreshing ??= (async (): Promise<RefreshOutcome> => {
    try {
      const res = await fetch(url('auth/refresh/'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ refresh }),
      })
      if (!res.ok) return 'rejected'
      const data = (await res.json()) as { access: string; refresh?: string }
      tokens.set(data.access, data.refresh ?? refresh)
      return 'ok'
    } catch {
      return 'offline' // no connection: keep the session (offline use, Phase 11)
    } finally {
      refreshing = null
    }
  })()
  return refreshing
}

function forceLogout() {
  tokens.clear()
  window.dispatchEvent(new Event(LOGOUT_EVENT))
}

export interface FetchOptions {
  method?: string
  body?: unknown
}

async function send(path: string, init: FetchOptions): Promise<Response> {
  const headers: Record<string, string> = { 'Content-Type': 'application/json' }
  const access = tokens.access()
  if (access) headers.Authorization = `Bearer ${access}`
  try {
    return await fetch(url(path), {
      method: init.method ?? 'GET',
      headers,
      body: init.body === undefined ? undefined : JSON.stringify(init.body),
    })
  } catch {
    throw new ApiError(0, 'network_error', 'Network error')
  }
}

export async function apiFetch<T>(path: string, init: FetchOptions = {}): Promise<T> {
  let res = await send(path, init)
  const isAuthCall = path.replace(/^\//, '').startsWith('auth/')
  if (res.status === 401 && !isAuthCall && tokens.refresh()) {
    const outcome = await refreshTokens()
    if (outcome === 'ok') res = await send(path, init)
    else if (outcome === 'offline') throw new ApiError(0, 'network_error', 'Network error')
    else forceLogout()
  }
  const data = res.status === 204 ? null : await res.json().catch(() => null)
  if (!res.ok) {
    const err = data?.error ?? {}
    if (res.status === 401 && !isAuthCall && tokens.access()) forceLogout()
    throw new ApiError(res.status, err.code ?? 'generic', err.message ?? res.statusText, err.fields ?? {})
  }
  return data as T
}
