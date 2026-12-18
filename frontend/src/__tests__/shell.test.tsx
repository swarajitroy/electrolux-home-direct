import { screen } from '@testing-library/react';
import { Route, Routes } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { ShopperLayout } from '../components/layout/ShopperLayout';
import { jsonResponse, renderApp } from './render';

afterEach(() => vi.restoreAllMocks());

const config = {
  market: 'XX', currency: 'XXX', locale: 'en', statutory_period_days: 14,
  support: { hours: 'Mon-Fri', phone: '+00 000', email: 'a@b', channels: ['phone', 'email'] },
  capture_event: { event: 'delivered', wording: 'w' },
};

describe('ShopperLayout', () => {
  it('renders landmarks, nav, help band without unavailable channels and no wireframe banner', async () => {
    vi.spyOn(globalThis, 'fetch').mockImplementation(async () => jsonResponse(config));
    renderApp(<Routes><Route element={<ShopperLayout />}><Route path="/" element={<h1>Page</h1>} /></Route></Routes>);
    expect(screen.getByRole('link', { name: 'Skip to main content' })).toBeInTheDocument();
    expect(screen.getByRole('main')).toBeInTheDocument();
    expect(screen.getByRole('navigation', { name: 'Main' })).toBeInTheDocument();
    expect(screen.getByRole('contentinfo')).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Sign in' })).toBeInTheDocument();
    expect(screen.queryByText(/Wireframe for review/)).toBeNull();
    expect(await screen.findByRole('link', { name: 'Call us' })).toBeInTheDocument();
    expect(screen.queryByRole('link', { name: 'Chat with us' })).toBeNull();
    expect(screen.getByRole('heading', { name: 'Talk to a person' })).toBeInTheDocument();
  });
});
