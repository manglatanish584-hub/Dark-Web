import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
} from 'react';
import {
  getCsrfCookie,
  getCurrentUser,
  loginUser,
  logoutUser,
  setAuthFailureHandler,
} from '../services/api';

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);
  const [sessionExpired, setSessionExpired] = useState(false);
  const userRef = useRef(null);
  userRef.current = user;

  const loadSession = useCallback(async () => {
    try {
      const response = await getCurrentUser();
      const nextUser = response.data?.authenticated ? response.data.user : null;
      if (userRef.current && !nextUser) {
        setSessionExpired(true);
      }
      setUser(nextUser);
      return nextUser;
    } catch {
      if (userRef.current) setSessionExpired(true);
      setUser(null);
      return null;
    }
  }, []);

  // Check session once on startup, and ensure the CSRF cookie exists.
  useEffect(() => {
    let cancelled = false;
    Promise.all([getCsrfCookie().catch(() => {}), loadSession()]).finally(() => {
      if (!cancelled) setLoading(false);
    });
    return () => {
      cancelled = true;
    };
  }, [loadSession]);

  // Verify expired sessions only when a protected API call returns 401/403.
  useEffect(() => {
    setAuthFailureHandler(async () => {
      if (userRef.current) {
        await loadSession();
      }
    });
    return () => setAuthFailureHandler(null);
  }, [loadSession]);

  const login = useCallback(async (username, password) => {
    const response = await loginUser(username, password);
    const nextUser = response.data?.user || null;
    setUser(nextUser);
    setSessionExpired(false);
    return nextUser;
  }, []);

  const logout = useCallback(async () => {
    // Always clear local auth state even if the session is already gone.
    await logoutUser().catch(() => {});
    setUser(null);
    setSessionExpired(false);
  }, []);

  const value = useMemo(
    () => ({
      user,
      loading,
      sessionExpired,
      isAuthenticated: Boolean(user),
      isStaff: Boolean(user?.is_staff),
      login,
      logout,
      clearSessionExpired: () => setSessionExpired(false),
    }),
    [user, loading, sessionExpired, login, logout]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used within AuthProvider');
  return ctx;
}
