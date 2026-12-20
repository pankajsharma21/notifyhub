import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import { AddTriggerModal } from '../components/AddTriggerModal.jsx';
import { apiRequest } from '../api/client.js';

vi.mock('../api/client.js', () => ({
  apiRequest: vi.fn(),
}));

describe('AddTriggerModal', () => {
  it('auto-generates event key from name until manually edited', async () => {
    const user = userEvent.setup();
    const onCreated = vi.fn();
    apiRequest.mockResolvedValueOnce({ id: 9, name: 'Booking Cancelled', key: 'custom_cancel' });

    render(<AddTriggerModal onClose={vi.fn()} onCreated={onCreated} />);

    const nameInput = screen.getByPlaceholderText('Subscription renewed');
    const keyInput = screen.getByPlaceholderText('subscription_renewed');

    await user.type(nameInput, 'Booking Cancelled');
    expect(keyInput).toHaveValue('booking_cancelled');

    await user.clear(keyInput);
    await user.type(keyInput, 'custom_cancel');
    await user.type(nameInput, ' Alert');
    expect(keyInput).toHaveValue('custom_cancel');

    await user.click(screen.getByRole('button', { name: 'Add trigger' }));

    await waitFor(() => {
      expect(apiRequest).toHaveBeenCalledWith('/admin/triggers/', {
        method: 'POST',
        body: {
          name: 'Booking Cancelled Alert',
          key: 'custom_cancel',
          description: '',
          available_variables: ['user_name', 'user_email', 'app_name'],
        },
      });
      expect(onCreated).toHaveBeenCalled();
    });
  });

  it('surfaces backend error messages without closing modal', async () => {
    const user = userEvent.setup();
    apiRequest.mockRejectedValueOnce(new Error('key: trigger with this key already exists.'));

    render(<AddTriggerModal onClose={vi.fn()} onCreated={vi.fn()} />);
    await user.type(screen.getByPlaceholderText('Subscription renewed'), 'Login');
    await user.click(screen.getByRole('button', { name: 'Add trigger' }));

    expect(await screen.findByText(/already exists/i)).toBeInTheDocument();
  });
});
