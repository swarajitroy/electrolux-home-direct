import { screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { Route, Routes } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';
import LoginPage from '../pages/LoginPage';
import { jsonResponse, renderApp } from './render';

afterEach(() => vi.restoreAllMocks());

const tree = (
  <Routes>
    <Route path="/login" element={<LoginPage />} />
    <Route path="/" element={<p>customer home</p>} />
    <Route path="/crew/jobs" element={<p>crew jobs</p>} />
    <Route path="/care" element={<p>care home</p>} />
  </Routes>
);

function mockLogin(role: string) {
  vi.spyOn(globalThis, 'fetch').mockImplementation(async (url) =>
    String(url).endsWith('/config/public')
      ? jsonResponse({}, 500)
      : jsonResponse({ access_token: 't', token_type: 'Bearer', expires_at: 'x', user: { id: 1, email: 'e', display_name: 'D', role } }),
  );
}

describe('LoginPage', () => {
  it('shows the seed credential hints', () => {
    renderApp(tree, '/login');
    for (const e of ['daniel@homedirect.test', 'sara.care@homedirect.test', 'crew.lead@homedirect.test']) {
      expect(screen.getByText(e)).toBeInTheDocument();
    }
    expect(screen.getAllByText('HomeDirect!2026').length).toBeGreaterThan(0);
  });

  it('shows an error summary for empty fields', async () => {
    renderApp(tree, '/login');
    await userEvent.click(screen.getByRole('button', { name: /sign in/i }));
    expect(await screen.findByText('There is a problem')).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Enter your email address' })).toHaveAttribute('href', '#email');
  });

  it.each([
    ['customer', 'customer home'],
    ['crew', 'crew jobs'],
    ['care', 'care home'],
  ])('redirects %s by role', async (role, text) => {
    mockLogin(role);
    renderApp(tree, '/login');
    await userEvent.type(screen.getByLabelText('Email address'), 'x@homedirect.test');
    await userEvent.type(screen.getByLabelText('Password'), 'pw');
    await userEvent.click(screen.getByRole('button', { name: /sign in/i }));
    expect(await screen.findByText(text)).toBeInTheDocument();
  });

  it('shows a message for bad credentials', async () => {
    vi.spyOn(globalThis, 'fetch').mockImplementation(async () => jsonResponse({ detail: 'INVALID_CREDENTIALS' }, 401));
    renderApp(tree, '/login');
    await userEvent.type(screen.getByLabelText('Email address'), 'x@homedirect.test');
    await userEvent.type(screen.getByLabelText('Password'), 'bad');
    await userEvent.click(screen.getByRole('button', { name: /sign in/i }));
    expect(await screen.findByText(/not right/i)).toBeInTheDocument();
  });
});
