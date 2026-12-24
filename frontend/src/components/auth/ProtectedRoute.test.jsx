import { render, screen } from '@testing-library/react';
import { MemoryRouter, Route, Routes, useLocation } from 'react-router-dom';
import { describe, expect, it, vi } from 'vitest';
import ProtectedRoute from './ProtectedRoute';
import { useAuth } from '../../context/AuthContext';

vi.mock('../../context/AuthContext', () => ({ useAuth: vi.fn() }));

function LocationProbe() {
  const location = useLocation();
  return (
    <div>
      <span data-testid="pathname">{location.pathname}</span>
      <span data-testid="from">{location.state?.from?.pathname || ''}</span>
      <span data-testid="expired">{String(location.state?.expired || false)}</span>
    </div>
  );
}

function renderProtected({ auth, route = '/reports', requireStaff = false } = {}) {
  useAuth.mockReturnValue({
    loading: false,
    isAuthenticated: false,
    isStaff: false,
    sessionExpired: false,
    ...auth,
  });
  return render(
    <MemoryRouter initialEntries={[route]}>
      <Routes>
        <Route path="/login" element={<LocationProbe />} />
        <Route
          path={route.split('?')[0]}
          element={
            <ProtectedRoute requireStaff={requireStaff}>
              <div>Protected Content</div>
            </ProtectedRoute>
          }
        />
      </Routes>
    </MemoryRouter>
  );
}

describe('ProtectedRoute', () => {
  it('shows a loading state while checking authentication', () => {
    renderProtected({ auth: { loading: true } });
    expect(screen.getByText('Checking authentication...')).toBeInTheDocument();
    expect(screen.queryByText('Protected Content')).not.toBeInTheDocument();
  });

  it('redirects anonymous users to /login and preserves the requested route', () => {
    renderProtected({ auth: { isAuthenticated: false, sessionExpired: true }, route: '/reports?foo=bar' });
    expect(screen.getByTestId('pathname')).toHaveTextContent('/login');
    expect(screen.getByTestId('from')).toHaveTextContent('/reports');
    expect(screen.getByTestId('expired')).toHaveTextContent('true');
    expect(screen.queryByText('Protected Content')).not.toBeInTheDocument();
  });

  it('allows authenticated users', () => {
    renderProtected({ auth: { isAuthenticated: true, isStaff: false } });
    expect(screen.getByText('Protected Content')).toBeInTheDocument();
  });

  it('enforces staff-only UI access for non-staff users', () => {
    renderProtected({ auth: { isAuthenticated: true, isStaff: false }, requireStaff: true });
    expect(screen.getByText('Staff access required')).toBeInTheDocument();
    expect(screen.queryByText('Protected Content')).not.toBeInTheDocument();
  });

  it('allows staff users for staff-only routes', () => {
    renderProtected({ auth: { isAuthenticated: true, isStaff: true }, requireStaff: true });
    expect(screen.getByText('Protected Content')).toBeInTheDocument();
  });
});
