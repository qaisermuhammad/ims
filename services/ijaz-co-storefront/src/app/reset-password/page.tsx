'use client';

import Link from 'next/link';
import { BrandLogo } from '@/components/BrandLogo';
import { useState, type FormEvent } from 'react';
import { useRouter } from 'next/navigation';
import { Button, Card, Field, Input, MessageBar, Text } from '@fluentui/react-components';
import { ArrowLeftRegular, LockClosedRegular } from '@fluentui/react-icons';
import { api } from '@/api';
import { CountryPhoneInput, parseNationalPhone } from '@/components/CountryPhoneInput';
import type { CountryCode } from 'libphonenumber-js';

export default function ResetPasswordPage() {
  const router = useRouter();
  const [method, setMethod] = useState<'email' | 'phone'>('email');
  const [email, setEmail] = useState('');
  const [phone, setPhone] = useState('');
  const [phoneCountry, setPhoneCountry] = useState<CountryCode>('PK');
  const [code, setCode] = useState('');
  const [password, setPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [requested, setRequested] = useState(false);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [busy, setBusy] = useState(false);

  function getIdentity() {
    if (method === 'email') return { email: email.trim() };
    const internationalPhone = parseNationalPhone(phone, phoneCountry);
    if (!internationalPhone) throw new Error('Enter a valid phone number for the selected country.');
    return { phone: internationalPhone, phoneCountry };
  }

  async function requestCode(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError('');
    setNotice('');
    try {
      await api.requestPasswordReset(getIdentity());
      setRequested(true);
      setNotice('If this contact matches an eligible account, a reset code has been sent.');
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'The reset code could not be requested.');
    } finally {
      setBusy(false);
    }
  }

  async function resetPassword(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (password !== confirmPassword) {
      setError('The passwords do not match.');
      return;
    }
    setBusy(true);
    setError('');
    setNotice('');
    try {
      await api.confirmPasswordReset({ ...getIdentity(), code, newPassword: password });
      router.replace('/login?passwordReset=1');
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'The password could not be reset.');
    } finally {
      setBusy(false);
    }
  }

  return <main className="auth-layout auth-layout--compact">
    <section className="auth-brand-panel">
      <Link href="/" className="brand-lockup brand-lockup--light"><BrandLogo light /></Link>
      <div className="auth-brand-copy">
        <Text className="eyebrow"><span className="eyebrow-dot" /> ACCOUNT SECURITY</Text>
        <h1>Get back to business.</h1>
        <p>We’ll send a one-time reset code to your email or registered phone.</p>
      </div>
    </section>
    <Card className="auth-card">
      <LockClosedRegular className="auth-icon" />
      <Text as="h2" size={700} weight="semibold">Reset your password</Text>
      <Text className="muted-copy">Reset codes expire after ten minutes.</Text>
      {error && <MessageBar intent="error">{error}</MessageBar>}
      {notice && <MessageBar intent="success">{notice}</MessageBar>}
      <div className="reset-method-switch" role="group" aria-label="Password reset delivery method">
        <Button type="button" appearance={method === 'email' ? 'primary' : 'secondary'} onClick={() => { setMethod('email'); setRequested(false); setNotice(''); }}>
          Reset by email
        </Button>
        <Button type="button" appearance={method === 'phone' ? 'primary' : 'secondary'} onClick={() => { setMethod('phone'); setRequested(false); setNotice(''); }}>
          Reset by phone
        </Button>
      </div>
      {!requested ? <form className="auth-form" onSubmit={requestCode}>
        {method === 'email'
          ? <Field label="Verified email address" required>
              <Input type="email" autoComplete="email" value={email} onChange={(event) => setEmail(event.target.value)} maxLength={254} required />
            </Field>
          : <Field label="Registered phone number" required>
              <CountryPhoneInput
                country={phoneCountry}
                phone={phone}
                onCountryChange={setPhoneCountry}
                onPhoneChange={setPhone}
              />
            </Field>}
        <Button type="submit" appearance="primary" disabled={busy}>{busy ? 'Requesting…' : 'Send reset code'}</Button>
      </form> : <form className="auth-form" onSubmit={resetPassword}>
        {method === 'email'
          ? <Field label="Email address" required><Input type="email" value={email} onChange={(event) => setEmail(event.target.value)} required /></Field>
          : <Field label="Registered phone number" required>
              <CountryPhoneInput
                country={phoneCountry}
                phone={phone}
                onCountryChange={setPhoneCountry}
                onPhoneChange={setPhone}
              />
            </Field>}
        <Field label="Six-digit reset code" required><Input value={code} onChange={(event) => setCode(event.target.value)} inputMode="numeric" autoComplete="one-time-code" minLength={6} maxLength={6} required /></Field>
        <Field label="New password" required validationState="none" validationMessage="Use at least 8 characters.">
          <Input type="password" autoComplete="new-password" value={password} onChange={(event) => setPassword(event.target.value)} minLength={8} maxLength={128} required />
        </Field>
        <Field label="Confirm new password" required>
          <Input type="password" autoComplete="new-password" value={confirmPassword} onChange={(event) => setConfirmPassword(event.target.value)} minLength={8} maxLength={128} required />
        </Field>
        <Button type="submit" appearance="primary" disabled={busy}>{busy ? 'Resetting…' : 'Set new password'}</Button>
      </form>}
      {requested && <Button appearance="subtle" disabled={busy} onClick={() => { setRequested(false); setNotice(''); setCode(''); }}>Request another code</Button>}
      <Link className="auth-back-link" href="/login"><ArrowLeftRegular /> Back to sign in</Link>
    </Card>
  </main>;
}
