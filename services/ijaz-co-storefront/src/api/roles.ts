import type { User } from './types';

export function mapRole(roles: string[]): User['role'] {
  const role = roles.find((item) => [
    'owner', 'cashier', 'staff', 'inventory', 'procurement', 'accountant', 'customer'
  ].includes(item));
  switch (role) {
    case 'owner': return 'Owner';
    case 'cashier':
    case 'staff': return 'Cashier';
    case 'inventory': return 'Inventory';
    case 'procurement': return 'Procurement';
    case 'accountant': return 'Accountant';
    default: return 'Customer';
  }
}
