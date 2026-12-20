import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import { AdminMatrixPage } from '../pages/AdminMatrixPage.jsx';
import { apiRequest } from '../api/client.js';

vi.mock('../api/client.js', () => ({
  apiRequest: vi.fn(),
}));

vi.mock('../context/AuthContext.jsx', () => ({
  useAuth: () => ({
    user: { id: 1, full_name: 'Admin', email: 'admin@example.com', phone: '+919876543210' },
  }),
}));

const mockMatrixResponse = {
  providers: {
    dry_run: true,
    whatsapp: { configured: false },
    email: { provider: 'brevo', configured: true },
    web_push: { configured: true },
  },
  triggers: [
    {
      id: 1,
      key: 'login',
      name: 'Login',
      description: 'User signs in',
      available_variables: ['user_name', 'login_time'],
      is_system: true,
      channels: {
        whatsapp: {
          id: 101,
          trigger: 1,
          channel: 'whatsapp',
          is_enabled: true,
          provider_template_name: 'user_login_alert',
          provider_template_id: '',
          body: 'Welcome back, {{1}}!',
          approval_status: 'PENDING',
        },
        email: {
          id: 102,
          trigger: 1,
          channel: 'email',
          is_enabled: true,
          title: 'Sign-in alert',
          body: 'You logged in successfully.',
          approval_status: 'APPROVED',
        },
        web_push: null,
      },
    },
  ],
};

describe('AdminMatrixPage', () => {
  it('renders matrix cells, toggles channel, and syncs WhatsApp template', async () => {
    const user = userEvent.setup();
    apiRequest
      .mockResolvedValueOnce(mockMatrixResponse)
      .mockResolvedValueOnce({ ...mockMatrixResponse.triggers[0].channels.whatsapp, is_enabled: false })
      .mockResolvedValueOnce({
        sync_ok: true,
        template: { ...mockMatrixResponse.triggers[0].channels.whatsapp, approval_status: 'APPROVED' },
      })
      .mockResolvedValueOnce(mockMatrixResponse);

    render(<AdminMatrixPage />);

    expect(await screen.findByText('Login')).toBeInTheDocument();
    expect(screen.getByText('Dry run active')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Create template' })).toBeInTheDocument();

    const switches = screen.getAllByRole('switch');
    await user.click(switches[0]);

    await waitFor(() => {
      expect(apiRequest).toHaveBeenCalledWith('/admin/templates/101/toggle/', {
        method: 'PATCH',
        body: { is_enabled: false },
      });
    });

    await user.click(screen.getByRole('button', { name: /Sync/i }));

    await waitFor(() => {
      expect(apiRequest).toHaveBeenCalledWith('/admin/templates/101/sync/', {
        method: 'POST',
        body: { push: true },
      });
    });
  });

  it('triggers inactivity check from header action', async () => {
    const user = userEvent.setup();
    apiRequest
      .mockResolvedValueOnce(mockMatrixResponse)
      .mockResolvedValueOnce({ inactive_1d: 2, inactive_7d: 1 });

    render(<AdminMatrixPage />);
    await screen.findByText('Login');

    await user.click(screen.getByRole('button', { name: /Run inactivity check/i }));
    expect(await screen.findByText(/2 user\(s\) for 1 day, 1 user\(s\) for 1 week/i)).toBeInTheDocument();
  });
});
