'use client';

import { useEffect, useState, type ReactNode } from 'react';
import { FluentProvider } from '@fluentui/react-components';
import { lightTheme, darkTheme } from '@/lib/theme';
import { AuthProvider } from './AuthProvider';
import { ServiceWorker } from './ServiceWorker';

export function Providers({ children }: { children: ReactNode }) {
  const [darkMode, setDarkMode] = useState(false);
  useEffect(() => {
    const preference = window.localStorage.getItem('app-theme');
    const mediaQuery = window.matchMedia('(prefers-color-scheme: dark)');
    setDarkMode(preference === 'dark' || (preference !== 'light' && mediaQuery.matches));
    const handleSystemTheme = (event: MediaQueryListEvent) => {
      if (!window.localStorage.getItem('app-theme') || window.localStorage.getItem('app-theme') === 'system') setDarkMode(event.matches);
    };
    mediaQuery.addEventListener('change', handleSystemTheme);
    return () => mediaQuery.removeEventListener('change', handleSystemTheme);
  }, []);
  const theme = darkMode ? darkTheme : lightTheme;

  return <FluentProvider theme={theme} className={darkMode ? 'app-provider dark-mode' : 'app-provider'} dir="ltr">
    <AuthProvider>
      <ThemeContext.Provider value={{ darkMode, toggle: () => setDarkMode((current) => {
        const next = !current;
        window.localStorage.setItem('app-theme', next ? 'dark' : 'light');
        return next;
      }) }}><ServiceWorker />{children}</ThemeContext.Provider>
    </AuthProvider>
  </FluentProvider>;
}

import { createContext, useContext } from 'react';
const ThemeContext = createContext<{ darkMode: boolean; toggle: () => void }>({ darkMode: false, toggle: () => undefined });
export const useThemeMode = () => useContext(ThemeContext);
