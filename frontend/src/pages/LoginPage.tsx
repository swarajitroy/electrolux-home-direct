import { useState, type FormEvent } from 'react';
import { Navigate, useLocation } from 'react-router-dom';
import { ErrorSummary, type FieldError } from '../components/ui/ErrorSummary';
import { Button } from '../components/ui/Button';
import { ApiError } from '../lib/api-client';
import { useAuth } from '../lib/auth-context';
import { homeForRole } from '../routes';

/** Seed personas, single source: backend/app/seeds/personas.py (see .handoff/TASK-1.md). */
export const SEED_HINTS = [
  { role: 'Customer', email: 'daniel@homedirect.test' },
  { role: 'Care agent', email: 'sara.care@homedirect.test' },
  { role: 'Crew', email: 'crew.lead@homedirect.test' },
] as const;
export const SEED_PASSWORD = 'HomeDirect!2026';

interface LocationState {
  from?: string;
}

export default function LoginPage() {
  const { user, login } = useAuth();
  const location = useLocation();
  const from = (location.state as LocationState | null)?.from;
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [errors, setErrors] = useState<FieldError[]>([]);
  const [serverError, setServerError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  if (user) {
    const target = user.role === 'customer' && from ? from : homeForRole(user.role);
    return <Navigate to={target} replace />;
  }

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    const found: FieldError[] = [];
    if (!email.trim()) found.push({ fieldId: 'email', message: 'Enter your email address' });
    if (!password) found.push({ fieldId: 'password', message: 'Enter your password' });
    setErrors(found);
    setServerError(null);
    if (found.length > 0) return;
    setBusy(true);
    try {
      await login(email.trim(), password);
    } catch (err) {
      if (err instanceof ApiError && err.status === 429) setServerError('Too many attempts. Wait a moment and try again.');
      else if (err instanceof ApiError && err.status === 401) setServerError('The email or password is not right. Check them and try again.');
      else setServerError('We could not sign you in just now. Nothing has changed. Try again.');
    } finally {
      setBusy(false);
    }
  }

  const err = (id: string) => errors.find((x) => x.fieldId === id);

  return (
    <div>
      <h1>Sign in</h1>
      <ErrorSummary errors={errors} />
      {serverError && (
        <div className="notice notice-error" role="alert">
          <span className="icon-dot" aria-hidden="true">!</span>
          <div><p className="notice-title">We could not sign you in</p><p>{serverError}</p></div>
        </div>
      )}
      <form onSubmit={(e) => void onSubmit(e)} noValidate>
        <div className={`field ${err('email') ? 'err' : ''}`}>
          <label htmlFor="email">Email address</label>
          <input id="email" type="email" autoComplete="username" value={email} onChange={(e) => setEmail(e.target.value)} aria-required="true" aria-invalid={err('email') ? true : undefined} />
          {err('email') && <p className="errmsg">Error: {err('email')?.message}</p>}
        </div>
        <div className={`field ${err('password') ? 'err' : ''}`}>
          <label htmlFor="password">Password</label>
          <input id="password" type="password" autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} aria-required="true" aria-invalid={err('password') ? true : undefined} />
          {err('password') && <p className="errmsg">Error: {err('password')?.message}</p>}
        </div>
        <div className="actions">
          <Button type="submit" variant="primary" disabled={busy}>{busy ? 'Signing in' : 'Sign in'}</Button>
        </div>
      </form>
      <section aria-labelledby="hints-h" className="panel">
        <h2 id="hints-h" className="panel-head">Demo accounts</h2>
        <div className="panel-body">
          <p>Sample sign-ins for this build. The password for each is <code>{SEED_PASSWORD}</code>.</p>
          <ul>
            {SEED_HINTS.map((h) => (
              <li key={h.email}>{h.role}: <code>{h.email}</code></li>
            ))}
          </ul>
        </div>
      </section>
    </div>
  );
}
