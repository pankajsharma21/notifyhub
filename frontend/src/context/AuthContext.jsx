import { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { apiRequest, clearTokens, getAccessToken, getRefreshToken, setTokens } from '../api/client.js';

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);
  const [lastTriggerNotice, setLastTriggerNotice] = useState(null);

  const loadUser = useCallback(async () => {
    if (!getAccessToken()) {
      setUser(null);
      setLoading(false);
      return;
    }
    try {
      const data = await apiRequest('/auth/me/');
      setUser(data);
    } catch {
      clearTokens();
      setUser(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadUser();
  }, [loadUser]);

  const showTriggerNotice = useCallback((label, logs) => {
    if (!logs || logs.length === 0) return;
    setLastTriggerNotice({ label, logs, at: Date.now() });
  }, []);

  const clearTriggerNotice = useCallback(() => {
    setLastTriggerNotice(null);
  }, []);

  const login = useCallback(
    async (email, password) => {
      const data = await apiRequest('/auth/login/', {
        method: 'POST',
        body: { email, password },
        skipAuth: true,
      });
      setTokens(data.tokens);
      setUser(data.user);
      showTriggerNotice('Login trigger fired', data.triggered_notifications);
      return data;
    },
    [showTriggerNotice],
  );

  const register = useCallback(async (payload) => {
    const data = await apiRequest('/auth/register/', {
      method: 'POST',
      body: payload,
      skipAuth: true,
    });
    setTokens(data.tokens);
    setUser(data.user);
    return data;
  }, []);

  const logout = useCallback(async () => {
    try {
      if (getAccessToken()) {
        const res = await apiRequest('/auth/logout/', {
          method: 'POST',
          body: { refresh: getRefreshToken() },
        });
        showTriggerNotice('Logout trigger fired', res?.triggered_notifications);
      }
    } catch {
      // Clear local session even if the backend call fails.
    } finally {
      clearTokens();
      setUser(null);
    }
  }, [showTriggerNotice]);

  return (
    <AuthContext.Provider
      value={{
        user,
        setUser,
        loading,
        login,
        register,
        logout,
        refreshUser: loadUser,
        lastTriggerNotice,
        showTriggerNotice,
        clearTriggerNotice,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error('useAuth must be used within AuthProvider');
  }
  return ctx;
}
