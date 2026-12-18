import { render } from '@testing-library/react';
import type { ReactElement } from 'react';
import { MemoryRouter } from 'react-router-dom';
import { AuthProvider } from '../lib/auth-context';
import { ConfigProvider } from '../lib/config-context';

/** The one render helper: router + config + auth, as the app wraps pages. */
export function renderApp(ui: ReactElement, route = '/') {
  return render(
    <MemoryRouter initialEntries={[route]}>
      <ConfigProvider>
        <AuthProvider>{ui}</AuthProvider>
      </ConfigProvider>
    </MemoryRouter>,
  );
}

export function jsonResponse(body: unknown, status = 200): Response {
  return new Response(status === 204 ? null : JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } });
}
