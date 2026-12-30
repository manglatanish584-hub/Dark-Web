import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import { AuthProvider, useAuth } from './AuthContext';
import {
  getCsrfCookie,
  getCurrentUser,
  loginUser,
  logoutUser,
  setAuthFailureHandler,
} from '../services/api';

vi.mock('../services/api', () => ({
  getCsrfCookie: vi.fn(),
  getCurrentUser: vi.fn(),
  loginUser: vi.fn(),
  logoutUser: vi.fn(),
  setAuthFailureHandler: vi.fn(),
}));

function AuthProbe() {
  const auth = useAuth();
  return (
    <div>
      <span data-testid="loading">{String(auth.loading)}</span>
      <span data-testid="authenticated">{String(auth.isAuthenticated)}</span>
      <span data-testid="staff">{String(auth.isStaff)}</span>
      <span data-testid="expired">{String(auth.sessionExpired)}</span>
      <span data-testid="username">{auth.user?.username || ''}</span>
      <button onClick={() => auth.login('test_user', 'test-password')}>Login</button>
      <button onClick={() => auth.logout()}>Logout</button>
    </div>
  );
}

const renderAuth = () => render(<AuthProvider><AuthProbe /></AuthProvider>);

describe('AuthContext', () => {
  it('checks the session and CSRF cookie once on startup', async () => {
    getCsrfCookie.mockResolvedValue({ data: { detail: 'CSRF cookie set.' } });
    getCurrentUser.mockResolvedValue({ data: { authenticated: false, user: null } });

    renderAuth();
    expect(screen.getByTestId('loading')).toHaveTextContent('true');
    await waitFor(() => expect(screen.getByTestId('loading')).toHaveTextContent('false'));
    expect(getCsrfCookie).toHaveBeenCalledTimes(1);
    expect(getCurrentUser).toHaveBeenCalledTimes(1);
    expect(screen.getByTestId('authenticated')).toHaveTextContent('false');
  });

  it('handles an authenticated staff user on startup', async () => {
    getCsrfCookie.mockResolvedValue({});
    getCurrentUser.mockResolvedValue({
      data: {
        authenticated: true,
        user: { id: 1, username: 'staff_user', is_staff: true, is_superuser: false },
      },
    });

    renderAuth();
    await waitFor(() => expect(screen.getByTestId('authenticated')).toHaveTextContent('true'));
    expect(screen.getByTestId('staff')).toHaveTextContent('true');
    expect(screen.getByTestId('username')).toHaveTextContent('staff_user');
  });

  it('handles an authenticated non-staff user without granting staff status', async () => {
    getCsrfCookie.mockResolvedValue({});
    getCurrentUser.mockResolvedValue({
      data: {
        authenticated: true,
        user: { id: 2, username: 'analyst_user', is_staff: false, is_superuser: false },
      },
    });

    renderAuth();
    await waitFor(() => expect(screen.getByTestId('authenticated')).toHaveTextContent('true'));
    expect(screen.getByTestId('staff')).toHaveTextContent('false');
    expect(screen.getByTestId('username')).toHaveTextContent('analyst_user');
  });

  it('handles login and logout', async () => {
    getCsrfCookie.mockResolvedValue({});
    getCurrentUser.mockResolvedValue({ data: { authenticated: false, user: null } });
    loginUser.mockResolvedValue({
      data: { authenticated: true, user: { id: 3, username: 'analyst_user', is_staff: false } },
    });
    logoutUser.mockResolvedValue({ data: { authenticated: false, user: null } });

    renderAuth();
    await waitFor(() => expect(screen.getByTestId('loading')).toHaveTextContent('false'));

    fireEvent.click(screen.getByRole('button', { name: 'Login' }));
    await waitFor(() => expect(screen.getByTestId('authenticated')).toHaveTextContent('true'));
    expect(loginUser).toHaveBeenCalledWith('test_user', 'test-password');
    expect(screen.getByTestId('username')).toHaveTextContent('analyst_user');

    fireEvent.click(screen.getByRole('button', { name: 'Logout' }));
    await waitFor(() => expect(screen.getByTestId('authenticated')).toHaveTextContent('false'));
    expect(logoutUser).toHaveBeenCalledTimes(1);
    expect(screen.getByTestId('expired')).toHaveTextContent('false');
  });

  it('detects an expired session when an auth failure handler fires', async () => {
    getCsrfCookie.mockResolvedValue({});
    getCurrentUser
      .mockResolvedValueOnce({
        data: { authenticated: true, user: { id: 4, username: 'staff_user', is_staff: true } },
      })
      .mockResolvedValueOnce({ data: { authenticated: false, user: null } });

    renderAuth();
    await waitFor(() => expect(screen.getByTestId('authenticated')).toHaveTextContent('true'));

    const handler = setAuthFailureHandler.mock.calls[0][0];
    expect(typeof handler).toBe('function');
    await handler();

    await waitFor(() => expect(screen.getByTestId('authenticated')).toHaveTextContent('false'));
    expect(screen.getByTestId('expired')).toHaveTextContent('true');
    expect(getCurrentUser).toHaveBeenCalledTimes(2);
  });

  it('clears local user state even if logout API fails', async () => {
    getCsrfCookie.mockResolvedValue({});
    getCurrentUser.mockResolvedValue({
      data: { authenticated: true, user: { id: 5, username: 'staff_user', is_staff: true } },
    });
    logoutUser.mockRejectedValue(new Error('network error'));

    renderAuth();
    await waitFor(() => expect(screen.getByTestId('authenticated')).toHaveTextContent('true'));
    fireEvent.click(screen.getByRole('button', { name: 'Logout' }));
    await waitFor(() => expect(screen.getByTestId('authenticated')).toHaveTextContent('false'));
  });
});
