'use client';

import Link from 'next/link';
import { BrandLogo } from '@/components/BrandLogo';
import { useRouter } from 'next/navigation';
import { useState, type FormEvent } from 'react';
import { Button, Card, Field, Input, MessageBar, Text } from '@fluentui/react-components';
import { ArrowRightRegular, PersonAddRegular } from '@fluentui/react-icons';
import { useAuth } from '@/components/AuthProvider';
import { CountryPhoneInput, parseNationalPhone } from '@/components/CountryPhoneInput';
import type { CountryCode } from 'libphonenumber-js';

export default function CreateAccountPage() {
  const router = useRouter();
  const { createAccount } = useAuth();
  const [form, setForm] = useState({
    name: '', email: '', phone: '', phoneCountry: 'PK' as CountryCode, password: '', confirm: ''
  });
  const [error, setError] = useState('');
  const [success, setSuccess] = useState(false);
  const [busy, setBusy] = useState(false);
  const update = (key: keyof typeof form, value: string) => setForm((current) => ({ ...current, [key]: value }));

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError('');
    if (form.password.length < 8) { setError('Use at least 8 characters for your password.'); return; }
    if (form.password !== form.confirm) { setError('Your passwords do not match.'); return; }
    setBusy(true);
    try {
      const phone = parseNationalPhone(form.phone, form.phoneCountry);
      if (!phone) {
        setError('Enter a valid phone number for the selected country.');
        return;
      }
      await createAccount({
        name: form.name,
        email: form.email,
        phone,
        phoneCountry: form.phoneCountry,
        password: form.password
      });
      setSuccess(true);
      router.replace('/account/security');
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'We could not create your account.');
    } finally {
      setBusy(false);
    }
  }

  return <main className="auth-layout signup-layout">
    <section className="auth-brand-panel">
      <Link href="/" className="brand-lockup brand-lockup--light"><BrandLogo light /></Link>
      <div className="auth-brand-copy">
        <Text className="eyebrow"><span className="eyebrow-dot" /> A BETTER WAY TO TRADE</Text>
        <h1>Your everyday essentials. One account.</h1>
        <p>From your first order to your next restock, stay connected to Ijaz &amp; Co.</p>
      </div>
      <Text className="auth-brand-foot" size={200}>Retail &amp; wholesale · PKR</Text>
    </section>
    <Card className="auth-card auth-card--wide signup-card">
      <div className="signup-heading">
        <span className="signup-icon"><PersonAddRegular /></span>
        <div><span className="signup-kicker">WELCOME TO IJAZ &amp; CO</span>
          <h2>Create your account</h2>
        </div>
      </div>
      <Text className="signup-intro">Enter your details to get started.</Text>
      {error && <MessageBar intent="error">{error}</MessageBar>}
      {success && <MessageBar intent="success">Account created. Taking you to contact verification…</MessageBar>}
      <form className="auth-form auth-form--grid signup-form" onSubmit={submit}>
        <Field className="auth-grid-wide" label="Full name" required>
          <Input autoComplete="name" placeholder="Enter your full name" value={form.name} onChange={(event) => update('name', event.target.value)} required />
        </Field>
        <Field className="auth-grid-wide" label="Email address" required>
          <Input type="email" autoComplete="email" placeholder="Enter your email here" value={form.email} onChange={(event) => update('email', event.target.value)} required maxLength={254} />
        </Field>
        <Field className="auth-grid-wide" label="Phone number" required>
          <CountryPhoneInput
            country={form.phoneCountry}
            phone={form.phone}
            onCountryChange={(phoneCountry) => setForm((current) => ({ ...current, phoneCountry }))}
            onPhoneChange={(phone) => update('phone', phone)}
          />
        </Field>
        <Field label="Password" required>
          <Input type="password" autoComplete="new-password" aria-describedby="signup-password-hint" placeholder="Create a password" value={form.password} onChange={(event) => update('password', event.target.value)} required minLength={8} maxLength={128} />
        </Field>
        <Field label="Confirm password" required>
          <Input type="password" autoComplete="new-password" aria-describedby="signup-password-hint" placeholder="Repeat your password" value={form.confirm} onChange={(event) => update('confirm', event.target.value)} required minLength={8} maxLength={128} />
        </Field>
        <p id="signup-password-hint" className="auth-grid-wide signup-password-hint">Use at least 8 characters.</p>
        <Button className="auth-grid-wide" type="submit" appearance="primary" icon={<ArrowRightRegular />} iconPosition="after" disabled={busy || success}>
          {busy ? 'Creating account…' : 'Create account'}
        </Button>
      </form>
      <p className="signup-signin">Already have an account? <Link href="/login">Sign in</Link></p>
    </Card>
  </main>;
}
