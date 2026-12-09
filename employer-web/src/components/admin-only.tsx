import type { ReactNode } from 'react'
import { Navigate } from 'react-router-dom'
import { useAuth } from '@/lib/auth'

export function AdminOnly({ children }: { children: ReactNode }) {
  const { employer } = useAuth()
  if (employer && employer.role !== 'admin') return <Navigate to="/dashboard" replace />
  return <>{children}</>
}
