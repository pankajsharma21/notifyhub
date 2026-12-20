import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import { StatusBadge } from '../components/StatusBadge.jsx';

describe('StatusBadge', () => {
  it('renders readable labels for delivery and approval statuses', () => {
    const { rerender } = render(<StatusBadge status="APPROVED" />);
    expect(screen.getByText('Approved')).toBeInTheDocument();

    rerender(<StatusBadge status="SIMULATED" />);
    expect(screen.getByText('Simulated')).toBeInTheDocument();

    rerender(<StatusBadge status="SKIPPED_DISABLED" />);
    expect(screen.getByText('Skipped (Off)')).toBeInTheDocument();

    rerender(<StatusBadge status="FAILED" />);
    expect(screen.getByText('Failed')).toBeInTheDocument();
  });

  it('falls back to raw status when unknown', () => {
    render(<StatusBadge status="CUSTOM_STATE" />);
    expect(screen.getByText('CUSTOM_STATE')).toBeInTheDocument();
  });
});
