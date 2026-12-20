import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { describe, expect, it, vi } from 'vitest';
import { LoginPage } from '../pages/LoginPage.jsx';

const mockLogin = vi.fn();

vi.mock('../context/AuthContext.jsx', () => ({
  useAuth: () => ({
    user: null,
    loading: false,
    login: mockLogin,
    lastTriggerNotice: {
      label: 'Logout trigger fired',
      logs: [{ id: 1, channel: 'email', status: 'SIMULATED' }],
    },
    clearTriggerNotice: vi.fn(),
  }),
}));

describe('LoginPage', () => {
  it('shows post-logout trigger summary and handles login errors', async () => {
    const user = userEvent.setup();
    mockLogin.mockRejectedValueOnce(new Error('Invalid email or password.'));

    render(
      <MemoryRouter>
        <LoginPage />
      </MemoryRouter>,
    );

    expect(screen.getByText('Logout trigger fired')).toBeInTheDocument();
    expect(screen.getByText('Simulated')).toBeInTheDocument();

    await user.type(screen.getByPlaceholderText('admin@example.com'), 'admin@example.com');
    await user.type(screen.getByPlaceholderText('Enter password'), 'wrong');
    await user.click(screen.getByRole('button', { name: 'Sign in' }));

    expect(await screen.findByText('Invalid email or password.')).toBeInTheDocument();
  });
});
