import type { StaffRole, AssignableRole, ManagedUserRole } from '@/api/types';

export const staffRoles: StaffRole[] = ['cashier', 'inventory', 'procurement', 'accountant'];
export const assignableRoles: AssignableRole[] = [...staffRoles, 'customer'];
export const roleAccess: Record<AssignableRole, string> = {
  cashier: 'Counter sales (POS), customer selection and stock availability. No manual stock adjustments, supplier accounts or credit administration.',
  inventory: 'Products, stock levels and audited inventory adjustments. No POS sales or financial administration.',
  procurement: 'Supplier accounts and incoming deliveries that add stock. No supplier payments or customer credit administration.',
  accountant: 'Customer credit accounts and supplier payments. No stock adjustments, incoming deliveries or POS sales.',
  customer: 'Storefront, own orders and contact verification. No administration pages.'
};
export const groups: ManagedUserRole[] = ['owner', ...staffRoles, 'customer', null];
export const roleLabel = (role: ManagedUserRole) => role === 'owner' ? 'Super-admin' : role ? role[0].toUpperCase() + role.slice(1) : 'Unassigned';
