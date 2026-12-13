import type { User } from '@/api/types';

export const appRoutes = [
  { href: '/', roles: [] as User['role'][] },
  { href: '/admin/pos', roles: ['Owner', 'Cashier'] as User['role'][] },
  { href: '/admin/inventory', roles: ['Owner', 'Inventory'] as User['role'][] },
  { href: '/admin/suppliers', roles: ['Owner', 'Procurement', 'Accountant'] as User['role'][] },
  { href: '/admin/credit', roles: ['Owner', 'Accountant'] as User['role'][] },
  { href: '/admin/users', roles: ['Owner'] as User['role'][] },
  { href: '/admin/dashboard', roles: ['Owner'] as User['role'][] },
  { href: '/account/security', roles: ['Owner', 'Cashier', 'Inventory', 'Procurement', 'Accountant', 'Customer'] as User['role'][] }
] as const;

export function getVisibleRoutes(role: User['role'] | undefined): string[] {
  return appRoutes
    .filter((route) => route.href === '/' || Boolean(role && route.roles.includes(role)))
    .map((route) => route.href);
}

export function canOpenRoute(pathname: string, role: User['role'] | undefined): boolean {
  if (!pathname.startsWith('/admin') && !pathname.startsWith('/account')) return true;
  const route = appRoutes.find((entry) => (
    pathname === entry.href || pathname.startsWith(`${entry.href}/`)
  ));
  return Boolean(route && role && route.roles.includes(role));
}
