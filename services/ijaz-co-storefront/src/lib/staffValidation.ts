import { parseNationalPhone } from './phoneNumbers';
import { staffRoles } from './staffRoles';

export type StaffField = 'name' | 'email' | 'phone' | 'password' | 'role';
export type StaffErrors = Partial<Record<StaffField, string>>;
export const staffFieldLabels: Record<StaffField, string> = {
  name: 'Full name', email: 'Email address', phone: 'Phone number', password: 'Initial password', role: 'Role'
};

export function validateStaffDraft(draft: { name: string; email: string; phone: string; phoneCountry: string; password: string; role: string }): StaffErrors {
  const errors: StaffErrors = {};
  if (!draft.name.trim()) errors.name = 'Enter the employee’s full name.';
  else if (draft.name.trim().length > 160) errors.name = 'Use 160 characters or fewer.';
  if (!draft.email.trim()) errors.email = 'Enter the employee’s email address.';
  else if (draft.email.trim().length > 254 || !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(draft.email.trim())) errors.email = 'Enter a valid email address, for example name@example.com.';
  if (!draft.phone.trim()) errors.phone = 'Enter the employee’s phone number.';
  else if (!parseNationalPhone(draft.phone, draft.phoneCountry)) errors.phone = 'Enter a valid phone number for the selected country.';
  if (!draft.password) errors.password = 'Enter an initial password.';
  else if (draft.password.length < 8) errors.password = 'Use at least 8 characters.';
  else if (draft.password.length > 128) errors.password = 'Use 128 characters or fewer.';
  if (!staffRoles.some((role) => role === draft.role)) errors.role = 'Select a staff role.';
  return errors;
}

export function staffErrorsFromDetails(details: unknown): StaffErrors {
  if (!details || typeof details !== 'object' || Array.isArray(details)) return {};
  const errors: StaffErrors = {};
  for (const field of Object.keys(staffFieldLabels) as StaffField[]) {
    const value = (details as Record<string, unknown>)[field];
    if (typeof value === 'string') errors[field] = value;
    else if (Array.isArray(value)) {
      const messages = value.filter((item): item is string => typeof item === 'string');
      if (messages.length) errors[field] = messages.join(' ');
    }
  }
  return errors;
}
