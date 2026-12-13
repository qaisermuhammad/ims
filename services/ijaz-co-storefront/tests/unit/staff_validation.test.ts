import { describe, expect, it } from 'vitest';
import { staffErrorsFromDetails, validateStaffDraft } from '../../src/lib/staffValidation';

const valid = { name: 'Ahmed Khan', email: 'ahmed@example.com', phone: '03001234567', phoneCountry: 'PK', password: 'An-initial-password!', role: 'cashier' };

describe('staff account validation', () => {
  it('reports every missing field and accepts a valid country-specific number', () => {
    expect(validateStaffDraft({ ...valid, name: ' ', email: '', phone: '', password: '' })).toEqual({
      name: 'Enter the employee’s full name.', email: 'Enter the employee’s email address.',
      phone: 'Enter the employee’s phone number.', password: 'Enter an initial password.'
    });
    expect(validateStaffDraft(valid)).toEqual({});
    expect(validateStaffDraft({ ...valid, phoneCountry: 'US', phone: '2025550123' })).toEqual({});
  });
  it('rejects malformed email, wrong-country phone, short passwords and unassignable roles', () => {
    expect(Object.keys(validateStaffDraft({ ...valid, email: 'no-email', phoneCountry: 'US', password: 'short', role: 'owner' }))).toEqual(['email', 'phone', 'password', 'role']);
    expect(validateStaffDraft({ ...valid, password: '8letters' })).toEqual({});
  });
  it('preserves multiple server messages without treating unknown fields as form fields', () => {
    expect(staffErrorsFromDetails({ email: ['Already registered.'], password: ['Too common.', 'Entirely numeric.'], other: ['No'] })).toEqual({ email: 'Already registered.', password: 'Too common. Entirely numeric.' });
    expect(staffErrorsFromDetails(null)).toEqual({});
    expect(staffErrorsFromDetails({ email: { unexpected: 'value' } })).toEqual({});
  });
});
