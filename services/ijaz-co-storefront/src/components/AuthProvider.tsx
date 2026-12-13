'use client';

import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from 'react';
import { api, clearSessionToken, endBrowserSession } from '@/api';
import type { ContactUpdateRequest, CreateAccountRequest, LoginRequest, User } from '@/api/types';

interface AuthContextValue {
  user: User | null;
  ready: boolean;
  login: (input: LoginRequest) => Promise<void>;
  createAccount: (input: CreateAccountRequest) => Promise<void>;
  updateContacts: (input: ContactUpdateRequest) => Promise<void>;
  requestContactVerification: (channel: 'email' | 'phone') => Promise<void>;
  confirmContactVerification: (channel: 'email' | 'phone', code: string) => Promise<void>;
  logout: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);
export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [ready, setReady] = useState(false);

  useEffect(() => {
    api.getCurrentUser().then((signedInUser) => {
      setUser(signedInUser);
      setReady(true);
    }).catch(() => setReady(true));
  }, []);

  useEffect(() => {
    const expired = () => { clearSessionToken(); setUser(null); };
    window.addEventListener('session-expired', expired);
    return () => window.removeEventListener('session-expired', expired);
  }, []);

  const login = useCallback(async (input: LoginRequest) => {
    const signedInUser = await api.login(input);
    setUser(signedInUser);
  }, []);

  const createAccount = useCallback(async (input: CreateAccountRequest) => {
    const newUser = await api.createAccount(input);
    setUser(newUser);
  }, []);

  const updateContacts = useCallback(async (input: ContactUpdateRequest) => {
    setUser(await api.updateContacts(input));
  }, []);

  const requestContactVerification = useCallback(
    (channel: 'email' | 'phone') => api.requestContactVerification(channel),
    []
  );

  const confirmContactVerification = useCallback(async (
    channel: 'email' | 'phone',
    code: string
  ) => {
    setUser(await api.confirmContactVerification(channel, code));
  }, []);

  const logout = useCallback(async () => {
    await endBrowserSession();
    clearSessionToken();
    setUser(null);
  }, []);

  const value = useMemo(() => ({
    user, ready, login, createAccount, updateContacts,
    requestContactVerification, confirmContactVerification, logout
  }), [
    user, ready, login, createAccount, updateContacts,
    requestContactVerification, confirmContactVerification, logout
  ]);
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const value = useContext(AuthContext);
  if (!value) throw new Error('useAuth must be used within AuthProvider.');
  return value;
}
