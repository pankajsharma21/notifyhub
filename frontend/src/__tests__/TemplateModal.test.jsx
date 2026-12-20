import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import { TemplateModal } from '../components/TemplateModal.jsx';
import { apiRequest } from '../api/client.js';

vi.mock('../api/client.js', () => ({
  apiRequest: vi.fn(),
}));

const sampleTrigger = {
  id: 1,
  key: 'login',
  name: 'Login',
  available_variables: ['user_name', 'login_time', 'app_name'],
};

describe('TemplateModal', () => {
  it('prunes unused WhatsApp variable mappings on submit and previews content', async () => {
    const user = userEvent.setup();
    const onSaved = vi.fn();
    apiRequest.mockResolvedValueOnce({ sync_ok: true, template: { id: 10, channel: 'whatsapp' } });

    render(
      <TemplateModal
        trigger={sampleTrigger}
        channel="whatsapp"
        existing={{
          id: 10,
          provider_template_name: 'user_login_alert',
          category: 'UTILITY',
          language: 'en_US',
          title: '',
          body: 'Hi {{1}}!',
          is_enabled: true,
          variable_mappings: { 1: 'user_name', 2: 'login_time' },
        }}
        onClose={vi.fn()}
        onSaved={onSaved}
      />,
    );

    expect(screen.getByText('Hi Pankaj!')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Save template' }));

    await waitFor(() => {
      const payload = apiRequest.mock.calls[0][1].body;
      expect(payload.variable_mappings).toEqual({ 1: 'user_name' });
      expect(onSaved).toHaveBeenCalled();
    });
  });

  it('defaults Web Push templates to browser-only flags', async () => {
    const user = userEvent.setup();
    apiRequest.mockResolvedValueOnce({ sync_ok: true, template: { id: 11, channel: 'web_push' } });

    render(
      <TemplateModal
        trigger={sampleTrigger}
        channel="web_push"
        existing={null}
        onClose={vi.fn()}
        onSaved={vi.fn()}
      />,
    );

    await user.type(screen.getByPlaceholderText('Welcome back!'), 'Welcome back');
    await user.type(screen.getByPlaceholderText('Hi {{user_name}}, ...'), 'Signed in');
    await user.click(screen.getByRole('button', { name: 'Save template' }));

    await waitFor(() => {
      const payload = apiRequest.mock.calls[0][1].body;
      expect(payload.web_enabled).toBe(true);
      expect(payload.ios_enabled).toBe(false);
      expect(payload.android_enabled).toBe(false);
    });
  });
});
