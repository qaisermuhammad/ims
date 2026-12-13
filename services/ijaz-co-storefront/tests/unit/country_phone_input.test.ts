import { describe, expect, it } from 'vitest';
import { formatNationalPhone, getPhoneCountry, parseNationalPhone } from '../../src/lib/phoneNumbers';

describe('country-aware phone input', () => {
  it('uses the Pakistan fallback safely when the stored country is missing', () => {
    expect(getPhoneCountry(undefined)).toBe('PK');
    expect(parseNationalPhone('0300 1234567', undefined)).toBeNull();
  });

  it('normalizes valid local Pakistani numbers', () => {
    expect(parseNationalPhone('0300 1234567', 'PK')).toBe('+923001234567');
  });

  it('displays Pakistani phone numbers with their leading zero', () => {
    expect(formatNationalPhone('3001234567', 'PK')).toBe('0300 1234567');
    expect(formatNationalPhone('+923001234567', 'PK')).toBe('0300 1234567');
    expect(formatNationalPhone('0300 1234567', 'PK')).toBe('0300 1234567');
    expect(formatNationalPhone('030', 'PK')).toBe('030');
  });
});
