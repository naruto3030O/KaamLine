const BASE = import.meta.env.VITE_API_URL ?? 'http://localhost:8000'
const TOKEN_KEY = 'kaamline_employer_token'

export const tokenStore = {
  get: () => localStorage.getItem(TOKEN_KEY),
  set: (t: string) => localStorage.setItem(TOKEN_KEY, t),
  clear: () => localStorage.removeItem(TOKEN_KEY),
}

export class ApiError extends Error {
  code: string
  status: number
  constructor(code: string, message: string, status: number) {
    super(message)
    this.code = code
    this.status = status
  }
}

export type Employer = {
  id: number
  business_name: string
  contact_name: string
  email: string
  phone: string
  udyam_or_gst: string | null
  role: 'employer' | 'admin'
  verification: 'pending' | 'verified' | 'suspended'
  trust_score: number
}

// Requests that are taking longer than SLOW_MS. The free API host sleeps when idle and needs up to a minute to wake.
const SLOW_MS = 4000
let pending = 0
const slowListeners = new Set<(slow: boolean) => void>()
let slowTimer: ReturnType<typeof setTimeout> | undefined
const setSlow = (v: boolean) => slowListeners.forEach((l) => l(v))
export function onSlowRequest(listener: (slow: boolean) => void) {
  slowListeners.add(listener)
  return () => { slowListeners.delete(listener) }
}

export async function api<T>(path: string, init: RequestInit & { json?: unknown; prefix?: 'employer' | 'admin' } = {}): Promise<T> {
  if (pending++ === 0) slowTimer = setTimeout(() => setSlow(true), SLOW_MS)
  try {
    return await request<T>(path, init)
  } finally {
    if (--pending === 0) { clearTimeout(slowTimer); setSlow(false) }
  }
}

async function request<T>(path: string, init: RequestInit & { json?: unknown; prefix?: 'employer' | 'admin' }): Promise<T> {
  const headers = new Headers(init.headers)
  const token = tokenStore.get()
  if (token) headers.set('Authorization', `Bearer ${token}`)
  if (init.json !== undefined) headers.set('Content-Type', 'application/json')
  let res: Response
  try {
    res = await fetch(`${BASE}/api/${init.prefix ?? 'employer'}${path}`, {
      ...init,
      headers,
      body: init.json !== undefined ? JSON.stringify(init.json) : init.body,
    })
  } catch {
    throw new ApiError('NETWORK', 'Cannot reach the server. Check your connection and try again.', 0)
  }
  const data = await res.json().catch(() => null)
  if (!res.ok) {
    const e = data?.error
    throw new ApiError(e?.code ?? 'UNKNOWN', e?.message ?? 'Something went wrong. Please try again.', res.status)
  }
  return data as T
}
