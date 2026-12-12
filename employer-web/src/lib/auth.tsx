import { useQuery, useQueryClient } from '@tanstack/react-query'
import { createContext, useContext, type ReactNode } from 'react'
import { api, ApiError, tokenStore, type Employer } from './api'

/** Below this trust score an employer cannot post jobs (backend: complaints.POST_MIN_TRUST). */
export const POST_MIN_TRUST = 60

type AuthState = {
  employer: Employer | null
  loading: boolean
  signIn: (token: string, employer: Employer) => void
  signOut: (to?: string) => void
}

const AuthContext = createContext<AuthState | null>(null)

// The last known account, so a reload shows the app at once while /me is checked in the background.
const ME_KEY = 'kaamline_employer'
const cachedMe = (): Employer | undefined => {
  try { return JSON.parse(localStorage.getItem(ME_KEY) ?? 'null') ?? undefined } catch { return undefined }
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const qc = useQueryClient()
  const hasToken = !!tokenStore.get()
  const { data, isLoading } = useQuery({
    queryKey: ['me'],
    queryFn: async () => {
      try {
        const me = await api<Employer>('/me')
        localStorage.setItem(ME_KEY, JSON.stringify(me))
        return me
      } catch (e) {
        if (e instanceof ApiError && e.status === 401) { tokenStore.clear(); localStorage.removeItem(ME_KEY) }
        throw e
      }
    },
    enabled: hasToken,
    retry: false,
    staleTime: 60_000,
    initialData: hasToken ? cachedMe : undefined,
    initialDataUpdatedAt: 0,   // treat the cached copy as old, so it is checked right away
  })

  const value: AuthState = {
    employer: hasToken ? (data ?? null) : null,
    loading: hasToken && isLoading,
    signIn: (token, employer) => {
      tokenStore.set(token)
      localStorage.setItem(ME_KEY, JSON.stringify(employer))
      qc.setQueryData(['me'], employer)
    },
    signOut: (to = '/login') => {
      tokenStore.clear()
      localStorage.removeItem(ME_KEY)
      qc.clear()
      window.location.assign(to)
    },
  }
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export function useAuth() {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('useAuth outside AuthProvider')
  return ctx
}
