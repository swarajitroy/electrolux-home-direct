import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import { EvidenceForm } from '../components/crew/EvidenceForm';

function upload() {
  let n = 0;
  return vi.fn().mockImplementation(async () => ({ reference: `ev-${++n}`, media_type: 'image/png', size_bytes: 1, sha256: 'x' }));
}

describe('EvidenceForm', () => {
  it('lists the four haul-away options and no capture control', () => {
    render(<EvidenceForm onReview={() => undefined} upload={upload()} />);
    for (const name of ['Collected', 'Declined', 'Could not collect', 'Not requested']) {
      expect(screen.getByRole('radio', { name: new RegExp(name) })).toBeInTheDocument();
    }
    expect(screen.queryByRole('button', { name: /capture|payment/i })).toBeNull();
  });

  it('uploads chosen photos and counts them', async () => {
    const user = userEvent.setup();
    const up = upload();
    render(<EvidenceForm onReview={() => undefined} upload={up} />);
    const file = new File(['x'], 'a.png', { type: 'image/png' });
    await user.upload(screen.getByLabelText('Photo file'), [file, file]);
    await waitFor(() => expect(screen.getByText(/Photos: 2 of 3 required photos taken/)).toBeInTheDocument());
    expect(up).toHaveBeenCalledTimes(2);
  });

  it('keeps a failed photo and lets the crew try again', async () => {
    const user = userEvent.setup();
    const up = vi.fn().mockRejectedValueOnce(new Error('x')).mockResolvedValue({ reference: 'ev-9', media_type: 'image/png', size_bytes: 1, sha256: 'x' });
    render(<EvidenceForm onReview={() => undefined} upload={up} />);
    await user.upload(screen.getByLabelText('Photo file'), new File(['x'], 'a.png', { type: 'image/png' }));
    expect(await screen.findByText('A photo did not upload')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Try again with photo 1' }));
    await waitFor(() => expect(screen.getByText(/Photos: 1 of 3/)).toBeInTheDocument());
  });

  it('requires a reason for Could not collect', async () => {
    const user = userEvent.setup();
    const onReview = vi.fn();
    render(<EvidenceForm onReview={onReview} upload={upload()} />);
    await user.click(screen.getByRole('radio', { name: /Could not collect/ }));
    await user.click(screen.getByRole('button', { name: 'Review evidence' }));
    expect(screen.getByRole('alert')).toHaveTextContent('say why the old appliance could not be collected');
    expect(onReview).not.toHaveBeenCalled();
    await user.type(screen.getByLabelText(/Say why the old appliance could not be collected/), 'Blocked stairwell');
    await user.click(screen.getByRole('button', { name: 'Review evidence' }));
    expect(onReview).toHaveBeenCalledWith(expect.objectContaining({ haulAwayStatus: 'exceptioned', haulAwayReason: 'Blocked stairwell' }));
  });

  it('passes the uploaded references to review', async () => {
    const user = userEvent.setup();
    const onReview = vi.fn();
    render(<EvidenceForm onReview={onReview} upload={upload()} />);
    await user.upload(screen.getByLabelText('Photo file'), new File(['x'], 'a.png', { type: 'image/png' }));
    await waitFor(() => expect(screen.getByText(/Photos: 1 of 3/)).toBeInTheDocument());
    await user.click(screen.getByRole('button', { name: 'Review evidence' }));
    expect(onReview).toHaveBeenCalledWith({ photoReferences: ['ev-1'], signatureReference: null, haulAwayStatus: 'collected', haulAwayReason: '' });
  });
});
