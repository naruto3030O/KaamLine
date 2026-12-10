import { useQuery, useQueryClient } from '@tanstack/react-query'
import { createContext, useContext, type ReactNode } from 'react'
import { api, ApiError, tokenStore, type Employer } from './api'

type AuthState = {
  employer: Employer | null
  loading: boolean
  signIn: (token: string, employer: Employer) => void
  signOut: (to?: string) => void
}

const AuthContext = createContext<AuthState | null>(null)

export function AuthProvider({ children }: { children: ReactNode }) {
  const qc = useQueryClient()
  const hasToken = !!tokenStore.get()
  const { data, isLoading } = useQuery({
    queryKey: ['me'],
    queryFn: async () => {
      try {
        return await api<Employer>('/me')
      } catch (e) {
        if (e instanceof ApiError && e.status === 401) tokenStore.clear()
        throw e
      }
    },
    enabled: hasToken,
    retry: false,
    staleTime: 60_000,
  })

  const value: AuthState = {
    employer: hasToken ? (data ?? null) : null,
    loading: hasToken && isLoading,
    signIn: (token, employer) => {
      tokenStore.set(token)
      qc.setQueryData(['me'], employer)
    },
    signOut: (to = '/login') => {
      tokenStore.clear()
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
