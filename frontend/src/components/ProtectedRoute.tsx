import type { ReactNode } from 'react'

type ProtectedRouteProps = {
  children: ReactNode
}

export function ProtectedRoute({ children }: ProtectedRouteProps) {
  // Authentication is intentionally bypassed for local module-one development.
  // The original route and session implementation remain intact.
  return children
}
