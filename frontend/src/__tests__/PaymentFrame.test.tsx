import { act, render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import { PaymentFrame, tokenFromMessage } from '../components/shopper/PaymentFrame';
import { PaymentKeys } from '../components/shopper/paymentKeys';

function post(origin: string, data: unknown) {
  act(() => {
    window.dispatchEvent(new MessageEvent('message', { origin, data }));
  });
}

describe('PaymentFrame', () => {
  it('embeds the provider-hosted fields and passes the parent origin', () => {
    render(<PaymentFrame onToken={vi.fn()} />);
    const frame = screen.getByTitle('Payment provider card fields');
    expect(frame.getAttribute('src')).toContain('/sandbox/psp/hosted-fields?origin=');
    expect(screen.getByText(/never reads, stores or shows them/)).toBeInTheDocument();
  });

  it('accepts a token only from the expected origin', () => {
    const onToken = vi.fn();
    render(<PaymentFrame onToken={onToken} expectedOrigin="https://psp.example" />);
    post('https://evil.example', { type: 'psp.token', token: 'tok_bad' });
    expect(onToken).not.toHaveBeenCalled();
    post('https://psp.example', { type: 'psp.token', token: 'tok_test_approve' });
    expect(onToken).toHaveBeenCalledWith('tok_test_approve');
  });

  it('ignores messages of the wrong shape', () => {
    expect(tokenFromMessage({ origin: 'o', data: 'psp.token' }, 'o')).toBeNull();
    expect(tokenFromMessage({ origin: 'o', data: { type: 'other', token: 't' } }, 'o')).toBeNull();
    expect(tokenFromMessage({ origin: 'o', data: { type: 'psp.token', token: 5 } }, 'o')).toBeNull();
    expect(tokenFromMessage({ origin: 'o', data: { type: 'psp.token', token: '' } }, 'o')).toBeNull();
    expect(tokenFromMessage({ origin: 'o', data: null }, 'o')).toBeNull();
  });
});

describe('PaymentKeys', () => {
  it('reuses a key until it is rotated', () => {
    const keys = new PaymentKeys();
    const first = keys.get('authorize');
    expect(keys.get('authorize')).toBe(first);
    expect(keys.get('order')).not.toBe(first);
    keys.rotate('authorize');
    expect(keys.get('authorize')).not.toBe(first);
  });
});
