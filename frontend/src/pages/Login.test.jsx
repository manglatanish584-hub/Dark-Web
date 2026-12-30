import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter, Route, Routes, useLocation } from 'react-router-dom';
import { describe, expect, it, vi } from 'vitest';
import Login from './Login';
import { useAuth } from '../context/AuthContext';

vi.mock('../context/AuthContext', () => ({ useAuth: vi.fn() }));

function LocationProbe() {
  const location = useLocation();
  return <div data-testid="location">{location.pathname}</div>;
}

function renderLogin({ initialEntries = ['/login'], initialState = null } = {}) {
  return render(
    <MemoryRouter initialEntries={[{ pathname: initialEntries[0] || '/login', state: initialState }]}>
      <Routes>
        <Route path="/login" element={<Login />} />
        <Route path="/reports" element={<LocationProbe />} />
        <Route path="/" element={<LocationProbe />} />
      </Routes>
    </MemoryRouter>
  );
}

describe('Login', () => {
  const mockAuth = (overrides = {}) => {
    useAuth.mockReturnValue({ login: vi.fn(), isAuthenticated: false, loading: false, ...overrides });
  };

  it('renders the login form without hardcoded credentials', () => {
    mockAuth();
    renderLogin();
    expect(screen.getByRole('heading', { name: 'Sign in' })).toBeInTheDocument();
    expect(screen.getByLabelText('Username')).toHaveValue('');
    expect(screen.getByLabelText('Password')).toHaveAttribute('type', 'password');
    expect(screen.getByRole('button', { name: 'Sign in' })).toBeEnabled();
  });

  it('validates empty fields before calling login', async () => {
    const login = vi.fn();
    mockAuth({ login });
    renderLogin();
    fireEvent.click(screen.getByRole('button', { name: 'Sign in' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('Enter both your username and password.');
    expect(login).not.toHaveBeenCalled();
  });

  it('shows the invalid credentials error and clears the password', async () => {
    const login = vi.fn().mockRejectedValue({
      response: { data: { detail: 'Invalid username or password.' } },
    });
    mockAuth({ login });
    renderLogin();
    fireEvent.change(screen.getByLabelText('Username'), { target: { value: 'test_user' } });
    fireEvent.change(screen.getByLabelText('Password'), { target: { value: 'wrong-password' } });
    fireEvent.click(screen.getByRole('button', { name: 'Sign in' }));

    expect(await screen.findByRole('alert')).toHaveTextContent('Invalid username or password.');
    expect(screen.getByLabelText('Password')).toHaveValue('');
    expect(login).toHaveBeenCalledWith('test_user', 'wrong-password');
  });

  it('displays a loading state while the login request is pending', async () => {
    let resolveLogin;
    const login = vi.fn(() => new Promise((resolve) => { resolveLogin = resolve; }));
    mockAuth({ login });
    renderLogin();
    fireEvent.change(screen.getByLabelText('Username'), { target: { value: 'test_user' } });
    fireEvent.change(screen.getByLabelText('Password'), { target: { value: 'test-password' } });
    fireEvent.click(screen.getByRole('button', { name: 'Sign in' }));

    expect(await screen.findByRole('button', { name: 'Signing in...' })).toBeDisabled();
    resolveLogin({ username: 'test_user', is_staff: true });
    await waitFor(() => expect(screen.getByTestId('location')).toHaveTextContent('/'));
  });

  it('handles successful login and restores the requested route', async () => {
    const login = vi.fn().mockResolvedValue({ username: 'test_user', is_staff: true });
    mockAuth({ login });
    renderLogin({ initialState: { from: { pathname: '/reports' } } });
    fireEvent.change(screen.getByLabelText('Username'), { target: { value: '  test_user  ' } });
    fireEvent.change(screen.getByLabelText('Password'), { target: { value: 'test-password' } });
    fireEvent.click(screen.getByRole('button', { name: 'Sign in' }));

    expect(login).toHaveBeenCalledWith('test_user', 'test-password');
    expect(await screen.findByTestId('location')).toHaveTextContent('/reports');
  });

  it('toggles password visibility', () => {
    mockAuth();
    renderLogin();
    const password = screen.getByLabelText('Password');
    fireEvent.click(screen.getByRole('button', { name: 'Show password' }));
    expect(password).toHaveAttribute('type', 'text');
    fireEvent.click(screen.getByRole('button', { name: 'Hide password' }));
    expect(password).toHaveAttribute('type', 'password');
  });

  it('shows the expired session notice', () => {
    mockAuth();
    renderLogin({ initialState: { expired: true, from: { pathname: '/reports' } } });
    expect(screen.getByRole('alert')).toHaveTextContent('Your session expired. Please sign in again.');
  });
});
