import { getCountries, parsePhoneNumberFromString } from 'libphonenumber-js/max';
import type { CountryCode } from 'libphonenumber-js';

const countryCodes = new Set<string>(getCountries());

export function isPhoneCountry(value: string | undefined): value is CountryCode {
  return Boolean(value && countryCodes.has(value));
}

export function getPhoneCountry(value: string | undefined): CountryCode {
  return isPhoneCountry(value) ? value : 'PK';
}

export function parseNationalPhone(value: string, country: string | undefined): string | null {
  if (!isPhoneCountry(country)) return null;
  const parsed = parsePhoneNumberFromString(value, country);
  return parsed?.isValid() && parsed.country === country ? parsed.number : null;
}

export function formatNationalPhone(value: string, country: string | undefined): string {
  if (!isPhoneCountry(country)) return value;
  const parsed = parsePhoneNumberFromString(value, country);
  return parsed?.isValid() && parsed.country === country ? parsed.formatNational() : value;
}
