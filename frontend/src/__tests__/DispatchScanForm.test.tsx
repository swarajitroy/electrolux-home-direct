import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import { DispatchScanForm } from '../components/crew/DispatchScanForm';
import { ApiError } from '../lib/api-client';

function setup(scan = vi.fn().mockResolvedValue({ serial_number: 'SAMPLE-SN-4471' })) {
  const onRecorded = vi.fn();
  const onReport = vi.fn();
  render(<DispatchScanForm orderId="o1" lineLabel="Freestanding fridge freezer" onRecorded={onRecorded} onReportProblem={onReport} scan={scan} />);
  return { scan, onRecorded, onReport };
}

describe('DispatchScanForm', () => {
  it('asks for a serial number before checking', async () => {
    const user = userEvent.setup();
    const { scan } = setup();
    await user.click(screen.getByRole('button', { name: 'Scan serial number' }));
    expect(screen.getByRole('alert')).toHaveTextContent('Enter or scan the serial number');
    expect(scan).not.toHaveBeenCalled();
  });

  it('shows the check step, sends once and reports the scan recorded', async () => {
    const user = userEvent.setup();
    const { scan, onRecorded } = setup();
    await user.type(screen.getByLabelText('Serial number of the appliance'), 'SAMPLE-SN-4471');
    await user.click(screen.getByRole('button', { name: 'Scan serial number' }));
    expect(screen.getByRole('heading', { name: 'Check before you send: serial' })).toBeInTheDocument();
    expect(screen.getByText('Freestanding fridge freezer')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Send' }));
    expect(scan).toHaveBeenCalledWith('o1', 'SAMPLE-SN-4471');
    expect(onRecorded).toHaveBeenCalledTimes(1);
    expect(await screen.findByText('Scan recorded')).toBeInTheDocument();
  });

  it('Edit returns to the field with the serial kept', async () => {
    const user = userEvent.setup();
    setup();
    await user.type(screen.getByLabelText('Serial number of the appliance'), 'SAMPLE-SN-4471');
    await user.click(screen.getByRole('button', { name: 'Scan serial number' }));
    await user.click(screen.getByRole('button', { name: 'Edit' }));
    expect(screen.getByLabelText('Serial number of the appliance')).toHaveValue('SAMPLE-SN-4471');
  });

  it('shows the SERIAL_MISMATCH state with Scan again and Report a problem', async () => {
    const user = userEvent.setup();
    const scan = vi.fn().mockRejectedValue(new ApiError(409, 'SERIAL_MISMATCH'));
    const { onReport } = setup(scan);
    await user.type(screen.getByLabelText('Serial number of the appliance'), 'SAMPLE-SN-9999');
    await user.click(screen.getByRole('button', { name: 'Scan serial number' }));
    await user.click(screen.getByRole('button', { name: 'Send' }));
    expect(await screen.findByText('Serial number does not match')).toBeInTheDocument();
    expect(screen.getByText('Reference: SERIAL_MISMATCH')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Report a problem' }));
    expect(onReport).toHaveBeenCalled();
    await user.click(screen.getByRole('button', { name: 'Scan again' }));
    expect(screen.getByLabelText('Serial number of the appliance')).toHaveValue('');
  });

  it('uses 55px-class controls: the form sits in the crew scope with standard buttons', () => {
    setup();
    expect(screen.getByRole('button', { name: 'Scan serial number' })).toHaveClass('btn');
    expect(screen.getByLabelText('Serial number of the appliance')).toHaveClass('cw-input');
  });
});
