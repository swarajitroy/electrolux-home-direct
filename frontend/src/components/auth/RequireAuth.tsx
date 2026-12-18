import type { ReactNode } from 'react';
import { Navigate, Outlet, useLocation } from 'react-router-dom';
import { useAuth } from '../../lib/auth-context';
import { homeForRole, ROUTES } from '../../routes';
import type { Role } from '../../types';

interface RequireAuthProps {
  roles?: Role[];
  children?: ReactNode;
}

/** Signed-out users go to /login (remembering where they were); a signed-in user of the wrong role goes to their home. */
export function RequireAuth({ roles, children }: RequireAuthProps) {
  const { user, loading } = useAuth();
  const location = useLocation();
  if (loading) return <p role="status" className="container-page py-8">Checking your session…</p>;
  if (!user) return <Navigate to={ROUTES.login} replace state={{ from: location.pathname }} />;
  if (roles && !roles.includes(user.role)) return <Navigate to={homeForRole(user.role)} replace />;
  return <>{children ?? <Outlet />}</>;
}
