import { describe, expect, it } from 'vitest';
import { canOpenRoute, getVisibleRoutes } from '../../src/components/routeAccess';
import { mapRole } from '../../src/api/roles';

describe('role-based navigation', () => {
  it('only treats the API owner role as super-user', () => {
    expect(mapRole(['owner'])).toBe('Owner');
    expect(mapRole(['admin'])).toBe('Customer');
    expect(mapRole(['cashier'])).toBe('Cashier');
  });

  it('shows customers the storefront and their own security settings', () => {
    expect(getVisibleRoutes('Customer')).toEqual(['/', '/account/security']);
    expect(canOpenRoute('/admin/pos', 'Customer')).toBe(false);
    expect(canOpenRoute('/account/security', 'Customer')).toBe(true);
  });

  it('shows each employee only their assigned workspace tabs', () => {
    expect(getVisibleRoutes('Cashier')).toEqual(['/', '/admin/pos', '/account/security']);
    expect(getVisibleRoutes('Inventory')).toEqual(['/', '/admin/inventory', '/account/security']);
    expect(getVisibleRoutes('Procurement')).toEqual(['/', '/admin/suppliers', '/account/security']);
    expect(getVisibleRoutes('Accountant')).toEqual([
      '/',
      '/admin/suppliers',
      '/admin/credit',
      '/account/security'
    ]);
  });

  it('gives the owner every tab and rejects unlisted protected routes', () => {
    expect(getVisibleRoutes('Owner')).toEqual([
      '/',
      '/admin/pos',
      '/admin/inventory',
      '/admin/suppliers',
      '/admin/credit',
      '/admin/users',
      '/admin/dashboard',
      '/account/security'
    ]);
    expect(canOpenRoute('/admin/users', 'Owner')).toBe(true);
    expect(canOpenRoute('/admin/not-a-feature', 'Owner')).toBe(false);
    expect(canOpenRoute('/account/security', 'Owner')).toBe(true);
    expect(canOpenRoute('/account/security', undefined)).toBe(false);
    expect(canOpenRoute('/admin/credit/private', 'Accountant')).toBe(true);
    expect(canOpenRoute('/admin/credit', 'Cashier')).toBe(false);
  });
});
