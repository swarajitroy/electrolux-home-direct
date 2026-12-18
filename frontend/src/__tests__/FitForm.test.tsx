import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import { FitForm } from '../components/shopper/FitForm';
import { EMPTY_FIT_FORM, validateFit } from '../components/shopper/fitValidation';
import type { FitFormValues } from '../types';

const FILLED: FitFormValues = { ...EMPTY_FIT_FORM, width: '600', height: '850', depth: '600', hinge: 'left', clearance: '50', doorway: '760' };

describe('validateFit', () => {
  it('reports the doorway and door swing problems with links and inline text', () => {
    const e = validateFit({ ...FILLED, hinge: '', doorway: '' });
    expect(e.list.map((x) => x.fieldId)).toEqual(['hinge-l', 'doorway']);
    expect(e.byField['hinge-l']).toBe('Error: Door swing: choose the side the door hinges on.');
    expect(e.byField.doorway).toBe('Error: Narrowest doorway width: enter the width in millimetres.');
  });
  it('accepts complete measurements', () => {
    expect(validateFit(FILLED).list).toHaveLength(0);
  });
});

describe('FitForm', () => {
  it('shows the error summary with a count and per-field messages', () => {
    const errors = validateFit({ ...FILLED, hinge: '', doorway: '' });
    render(<FitForm values={{ ...FILLED, hinge: '', doorway: '' }} errors={errors} busy={false} onChange={vi.fn()} onSubmit={vi.fn()} onPhotos={vi.fn()} />);
    const alert = screen.getByRole('alert');
    expect(alert).toHaveTextContent('There is a problem');
    expect(alert).toHaveTextContent('2 things need fixing.');
    expect(screen.getByRole('link', { name: /Narrowest doorway width, in millimetres: enter a number/ })).toHaveAttribute('href', '#doorway');
    expect(screen.getByText('Error: Door swing: choose the side the door hinges on.')).toBeInTheDocument();
    expect(screen.getByLabelText('Narrowest doorway width, in millimetres')).toHaveAttribute('aria-invalid', 'true');
  });

  it('labels the controls, updates values and submits', async () => {
    const onChange = vi.fn();
    const onSubmit = vi.fn();
    render(<FitForm values={FILLED} errors={{ list: [], byField: {} }} busy={false} onChange={onChange} onSubmit={onSubmit} onPhotos={vi.fn()} />);
    const user = userEvent.setup();
    await user.click(screen.getByRole('radio', { name: /Hinges on the right/ }));
    expect(onChange).toHaveBeenCalledWith({ hinge: 'right' });
    await user.click(screen.getByRole('radio', { name: 'One or more flights of stairs' }));
    expect(onChange).toHaveBeenCalledWith({ stairs: 'stairs' });
    expect(screen.getByText('Review your measurements')).toBeInTheDocument();
    expect(screen.getByText('600 by 850 by 600 mm')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Check fit' }));
    expect(onSubmit).toHaveBeenCalledTimes(1);
  });
});
