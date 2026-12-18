import { render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { describe, expect, it } from 'vitest';
import { ErrorSummary } from '../components/ui/ErrorSummary';
import { Notice, type NoticeVariant } from '../components/ui/Notice';
import { STEPS, StepIndicator } from '../components/ui/StepIndicator';

describe('Notice', () => {
  it.each<[NoticeVariant, string]>([
    ['info', 'status'],
    ['success', 'status'],
    ['pending', 'status'],
    ['error', 'alert'],
  ])('%s has an icon, a title and role %s', (variant, role) => {
    render(<Notice variant={variant} title="Title text">Body</Notice>);
    const el = screen.getByRole(role);
    expect(el).toHaveTextContent('Title text');
    expect(el.querySelector('[aria-hidden="true"]')?.textContent).not.toBe('');
  });
});

describe('ErrorSummary', () => {
  it('renders nothing without errors', () => {
    const { container } = render(<ErrorSummary errors={[]} />);
    expect(container).toBeEmptyDOMElement();
  });

  it('lists anchor links and takes focus', () => {
    render(<ErrorSummary errors={[{ fieldId: 'postcode', message: 'Enter a postcode' }]} />);
    expect(screen.getByRole('heading', { name: 'There is a problem' })).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Enter a postcode' })).toHaveAttribute('href', '#postcode');
    expect(screen.getByRole('alert')).toHaveFocus();
  });
});

describe('StepIndicator', () => {
  it('lists five steps and marks the current one', () => {
    render(<MemoryRouter><StepIndicator current={2} /></MemoryRouter>);
    expect(screen.getByRole('navigation', { name: 'Order steps' })).toBeInTheDocument();
    const items = screen.getAllByRole('listitem');
    expect(items).toHaveLength(5);
    expect(STEPS).toEqual(['Postcode and products', 'Delivery window', 'Fit and add-ons', 'Pay', 'Confirmation']);
    expect(items[1]).toHaveAttribute('aria-current', 'step');
    expect(items[0]).not.toHaveAttribute('aria-current');
    expect(screen.getByText('Step 2 of 5: Delivery window')).toBeInTheDocument();
  });
});
