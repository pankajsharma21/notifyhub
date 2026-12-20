import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import { DeliveryLogsPage } from '../pages/DeliveryLogsPage.jsx';
import { apiRequest } from '../api/client.js';

vi.mock('../api/client.js', () => ({
  apiRequest: vi.fn(),
}));

describe('DeliveryLogsPage', () => {
  it('loads logs and applies channel, status, and type filters', async () => {
    const user = userEvent.setup();
    apiRequest.mockResolvedValue([
      {
        id: 1,
        trigger_key: 'login',
        channel: 'email',
        recipient: 'alice@example.com',
        rendered_title: 'New sign-in',
        rendered_body: 'You logged in successfully.',
        provider_message_id: 'msg-001',
        status: 'SENT',
        is_test: true,
        error_message: '',
        created_at: '2026-12-20T15:00:00Z',
      },
    ]);

    render(<DeliveryLogsPage />);
    expect(await screen.findByText('New sign-in')).toBeInTheDocument();
    expect(screen.getByText('Ref: msg-001')).toBeInTheDocument();

    const selects = screen.getAllByRole('combobox');
    await user.selectOptions(selects[0], 'email');
    await user.selectOptions(selects[1], 'SENT');
    await user.selectOptions(selects[2], 'true');

    await waitFor(() => {
      expect(apiRequest).toHaveBeenLastCalledWith(
        '/admin/logs/?channel=email&status=SENT&is_test=true',
      );
    });
  });
});
