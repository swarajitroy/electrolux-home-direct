import { screen } from '@testing-library/react';
import { Route, Routes } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { RequireAuth } from '../components/auth/RequireAuth';
import { setToken } from '../lib/api-client';
import { jsonResponse, renderApp } from './render';

afterEach(() => vi.restoreAllMocks());

function tree() {
  return (
    <Routes>
      <Route path="/login" element={<p>login screen</p>} />
      <Route path="/" element={<p>customer home</p>} />
      <Route path="/crew/jobs" element={<p>crew jobs</p>} />
      <Route path="/care" element={<RequireAuth roles={['care']}><p>care area</p></RequireAuth>} />
    </Routes>
  );
}

describe('RequireAuth', () => {
  it('redirects signed-out users to login', async () => {
    renderApp(tree(), '/care');
    expect(await screen.findByText('login screen')).toBeInTheDocument();
  });

  it('sends a signed-in user of another role to their own home', async () => {
    setToken('t');
    vi.spyOn(globalThis, 'fetch').mockImplementation(async () => jsonResponse({ id: 3, email: 'c@x', display_name: 'C', role: 'crew' }));
    renderApp(tree(), '/care');
    expect(await screen.findByText('crew jobs')).toBeInTheDocument();
  });

  it('renders children for an allowed role', async () => {
    setToken('t');
    vi.spyOn(globalThis, 'fetch').mockImplementation(async () => jsonResponse({ id: 2, email: 's@x', display_name: 'S', role: 'care' }));
    renderApp(tree(), '/care');
    expect(await screen.findByText('care area')).toBeInTheDocument();
  });
});
