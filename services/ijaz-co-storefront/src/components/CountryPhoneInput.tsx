'use client';

import countries from '@/lib/phoneCountries.json';
import type { CountryCode } from 'libphonenumber-js';
import { formatNationalPhone, getPhoneCountry } from '@/lib/phoneNumbers';

export { parseNationalPhone } from '@/lib/phoneNumbers';

export function CountryPhoneInput({
  id,
  invalid,
  country,
  phone,
  onCountryChange,
  onPhoneChange
}: {
  id?: string;
  invalid?: boolean;
  country?: CountryCode;
  phone: string;
  onCountryChange: (country: CountryCode) => void;
  onPhoneChange: (phone: string) => void;
}) {
  const selectedCountry = getPhoneCountry(country);
  const example = selectedCountry === 'PK'
    ? '0300 1234567'
    : `Enter a ${countries.find((item) => item.code === selectedCountry)?.name ?? selectedCountry} number`;

  return <div className="country-phone-input">
    <select
      aria-label="Phone country"
      value={selectedCountry}
      onChange={(event) => onCountryChange(event.target.value as CountryCode)}
      required
    >
      {countries.map((item) => <option key={item.code} value={item.code}>
        {item.name} (+{item.callingCode})
      </option>)}
    </select>
    <input
      id={id}
      aria-invalid={invalid || undefined}
      aria-label="Phone number"
      autoComplete="tel-national"
      inputMode="tel"
      type="tel"
      value={phone}
      onChange={(event) => onPhoneChange(event.target.value)}
      onBlur={() => onPhoneChange(formatNationalPhone(phone, selectedCountry))}
      placeholder={example}
      required
    />
    <small>{selectedCountry === 'PK'
      ? 'For Pakistan, enter your local number starting with 0.'
      : 'Enter your number in the selected country’s local format.'}</small>
  </div>;
}
