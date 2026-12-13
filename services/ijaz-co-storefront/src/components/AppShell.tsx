'use client';

import Link from 'next/link';
import { usePathname, useRouter } from 'next/navigation';
import { useEffect, useState, type ReactNode } from 'react';
import {
  Avatar, Badge, Button, Divider, Spinner, Text, Toolbar
} from '@fluentui/react-components';
import {
  BoxRegular, HomeRegular, MoneyRegular, SignOutRegular,
  BuildingRetailRegular, PersonRegular, WeatherMoonRegular, WeatherSunnyRegular
} from '@fluentui/react-icons';
import type { User } from '@/api/types';
import { useAuth } from './AuthProvider';
import { useThemeMode } from './Providers';
import { RouteMotion } from './RouteMotion';
import { appRoutes, canOpenRoute, getVisibleRoutes } from './routeAccess';
import { BrandLogo } from './BrandLogo';

const routes = [
  { ...appRoutes[6], label: 'Dashboard', icon: <BuildingRetailRegular /> },
  { ...appRoutes[0], label: 'Storefront', icon: <HomeRegular /> },
  { ...appRoutes[1], label: 'POS', icon: <BuildingRetailRegular /> },
  { ...appRoutes[2], label: 'Inventory', icon: <BoxRegular /> },
  { ...appRoutes[3], label: 'Suppliers', icon: <BoxRegular /> },
  { ...appRoutes[4], label: 'Credit Accounts', icon: <MoneyRegular /> },
  { ...appRoutes[5], label: 'User Management', icon: <BuildingRetailRegular /> },
  { ...appRoutes[7], label: 'Account security', icon: <PersonRegular /> }
];

export function AppShell({ children }: { children: ReactNode }) {
  const [signOutError, setSignOutError] = useState('');
  const pathname = usePathname();
  const router = useRouter();
  const { user, ready, logout } = useAuth();
  const { darkMode, toggle } = useThemeMode();
  const isAuthPage = pathname === '/login' || pathname === '/create-account' || pathname === '/reset-password';
  const isStorefront = pathname === '/';
  const requiresAuthentication = pathname.startsWith('/admin') || pathname.startsWith('/account');
  const visiblePaths = getVisibleRoutes(user?.role);
  const visibleRoutes = routes.filter((route) => visiblePaths.includes(route.href));

  useEffect(() => {
    if (ready && !user && requiresAuthentication) router.replace('/login');
    if (ready && user && requiresAuthentication && !canOpenRoute(pathname, user.role)) router.replace('/');
  }, [ready, user, pathname, router, requiresAuthentication]);

  if (isAuthPage) return <RouteMotion>{children}</RouteMotion>;
  if (!ready && requiresAuthentication) return <div className="auth-loading"><Spinner label="Opening your trade desk" /></div>;
  if (!user && requiresAuthentication) return <div className="auth-loading"><Spinner label="Opening your trade desk" /></div>;
  if (user && requiresAuthentication && !canOpenRoute(pathname, user.role)) {
    return <div className="auth-loading"><Spinner label="Opening your workspace" /></div>;
  }

  const activeRoute = routes.find((route) => route.href === pathname || (route.href !== '/' && pathname.startsWith(`${route.href}/`)))?.href ?? '/';

  return <div className={`site-frame ${isStorefront ? 'site-frame--storefront' : 'site-frame--admin'}${pathname === '/admin/pos' ? ' site-frame--pos' : ''}`}>
    <header className="site-header">
      <Toolbar className="header-toolbar" aria-label="Ijaz & Co toolbar">
        <Link className="brand-lockup" href="/" aria-label="Ijaz & Co home">
          <BrandLogo />
        </Link>
        <div className="header-actions">
          <Button appearance="subtle" icon={darkMode ? <WeatherSunnyRegular /> : <WeatherMoonRegular />} onClick={toggle} aria-label={darkMode ? 'Switch to light mode' : 'Switch to dark mode'} title="Toggle dark mode" />
          {user ? <><Avatar name={user.name} size={32} color="colorful" /><span className="header-user">{user.name}</span>
            <Badge appearance="outline">{user.role === 'Owner' ? 'Super-user' : user.role}</Badge>
            <Button appearance="subtle" icon={<SignOutRegular />} aria-label="Sign out" title="Sign out" onClick={async () => { try { await logout(); router.push('/login'); } catch { setSignOutError('Sign out failed. Check your connection and try again.'); } }} /></>
            : <Button as="a" href="/login" appearance="subtle">Sign in</Button>}
        </div>
      </Toolbar>
    </header>

    {signOutError && <p role="alert">{signOutError}</p>}
    <nav className={`top-navigation${isStorefront ? '' : ' admin-mobile-navigation'}`} aria-label="Main navigation">
      <div className="workspace-nav workspace-nav--horizontal">
        {visibleRoutes.map((route) => <Link key={route.href} href={route.href} className="workspace-nav-link" aria-current={activeRoute === route.href ? 'page' : undefined}>{route.icon}<span>{route.label}</span></Link>)}
      </div>
    </nav>

    <div className="workspace">
      {!isStorefront && <aside className="workspace-sidebar">
        <Text className="sidebar-kicker">Workspace</Text>
        <nav className="workspace-nav" aria-label="Workspace navigation">
          {visibleRoutes.map((route) => <Link key={route.href} href={route.href} className="workspace-nav-link" aria-current={activeRoute === route.href ? 'page' : undefined}>{route.icon}<span>{route.label}</span></Link>)}
        </nav>
        {pathname === '/admin/pos' && <div className="terminal-card">
          <span className="terminal-indicator" />
          <div><Text weight="semibold">Store terminal</Text><Text size={200}>Sync check every 60 seconds</Text></div>
        </div>}
      </aside>}
      <div className="workspace-content">
        <RouteMotion>{children}</RouteMotion>
      </div>
    </div>

    <footer className="site-footer">
      <Divider className="footer-divider" />
      <Text size={200}>Ijaz &amp; Co · {isStorefront ? 'Retail and verified wholesale, together.' : 'Pakistan trade desk'}</Text>
      <Text size={200}>{isStorefront ? 'Prices shown in PKR · Wholesale rates for approved trade accounts' : 'PKR · Lahore Main branch'}</Text>
    </footer>
  </div>;
}
