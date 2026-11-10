import { Navigate, Outlet, useLocation } from 'react-router'
import { Spinner } from '../../components/Spinner'
import { useAuth } from './authContext'

export function ProtectedRoute() {
  const { session, loading, needsMfa } = useAuth()
  const location = useLocation()
  if (loading) return <Spinner label="Loading" />
  if (!session) return <Navigate to="/login" replace state={{ from: location.pathname }} />
  if (needsMfa) return <Navigate to="/mfa" replace state={{ from: location.pathname }} />
  return <Outlet />
}

export function PublicOnlyRoute() {
  const { session, loading } = useAuth()
  if (loading) return <Spinner label="Loading" />
  if (session) return <Navigate to="/" replace />
  return <Outlet />
}
