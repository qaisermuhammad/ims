'use client';

import { useEffect, useState, type FormEvent } from 'react';
import { Badge, Button, Card, Field, Input, MessageBar, Text } from '@fluentui/react-components';
import { CheckmarkCircleRegular, ShieldErrorRegular } from '@fluentui/react-icons';
import { api } from '@/api';
import { useAuth } from '@/components/AuthProvider';
import { CountryPhoneInput, parseNationalPhone } from '@/components/CountryPhoneInput';
import { formatNationalPhone, getPhoneCountry } from '@/lib/phoneNumbers';
import type { CountryCode } from 'libphonenumber-js';

export default function AccountSecurityPage() {
  const { user, updateContacts, requestContactVerification, confirmContactVerification } = useAuth();
  const [form, setForm] = useState({
    name: '', email: '', phone: '', phoneCountry: 'PK' as CountryCode
  });
  const [currentPassword, setCurrentPassword] = useState('');
  const [emailCode, setEmailCode] = useState('');
  const [phoneCode, setPhoneCode] = useState('');
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [busy, setBusy] = useState('');

  useEffect(() => {
    if (!user) return;
    setForm({
      name: user.name,
      email: user.email,
      phone: formatNationalPhone(user.phone, user.phoneCountry),
      phoneCountry: getPhoneCountry(user.phoneCountry)
    });
  }, [user]);

  async function saveContacts(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const phone = parseNationalPhone(form.phone, form.phoneCountry);
    if (!phone) {
      setError('Enter a valid phone number for the selected country.');
      return;
    }
    setBusy('save');
    setError('');
    setNotice('');
    try {
      await updateContacts({ ...form, phone, currentPassword });
      setCurrentPassword('');
      setNotice('Contact details saved. Verify any email or phone number marked Not verified.');
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Contact details could not be saved.');
    } finally {
      setBusy('');
    }
  }

  async function sendCode(channel: 'email' | 'phone') {
    setBusy(`send-${channel}`);
    setError('');
    setNotice('');
    try {
      await requestContactVerification(channel);
      setNotice(`Verification code sent to your ${channel}.`);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Verification code could not be sent.');
    } finally {
      setBusy('');
    }
  }

  async function verify(channel: 'email' | 'phone') {
    const code = channel === 'email' ? emailCode : phoneCode;
    if (!/^\d{6}$/.test(code)) {
      setError('Enter the six-digit verification code.');
      return;
    }
    setBusy(`verify-${channel}`);
    setError('');
    setNotice('');
    try {
      await confirmContactVerification(channel, code);
      setNotice(`Your ${channel} is verified.`);
      if (channel === 'email') setEmailCode('');
      else setPhoneCode('');
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'The code could not be verified.');
    } finally {
      setBusy('');
    }
  }

  if (!user) return null;

  return <main className="page-main admin-main">
    <div className="page-title-row">
      <div>
        <Text className="breadcrumb">Account <span>/</span> Security</Text>
        <div className="title-with-icon"><CheckmarkCircleRegular /><Text as="h1" size={700} weight="semibold">Account security</Text></div>
        <Text className="section-hint">Keep your email and phone current so you can verify your identity and reset your password.</Text>
      </div>
      <Badge appearance="outline">{user.role === 'Owner' ? 'Super-user' : user.role}</Badge>
    </div>
    {error && <MessageBar intent="error">{error}</MessageBar>}
    {notice && <MessageBar intent="success">{notice}</MessageBar>}

    <Card className="adjustment-card">
      <Text as="h2" size={500} weight="semibold">Your contact information</Text><Field label="User ID" hint="Assigned automatically for your role. Your internal account identity stays unchanged."><Input readOnly value={user.userCode || "Pending assignment"} /></Field>
      <form className="adjustment-form" onSubmit={saveContacts}>
        <Field label="Full name" required>
          <Input value={form.name} onChange={(event) => setForm((current) => ({ ...current, name: event.target.value }))} autoComplete="name" maxLength={160} required />
        </Field>
        <Field label="Email address" required>
          <Input type="email" value={form.email} onChange={(event) => setForm((current) => ({ ...current, email: event.target.value }))} autoComplete="email" maxLength={254} required />
        </Field>
        <Field className="adjustment-form-wide" label="Phone number" required>
          <CountryPhoneInput
            country={form.phoneCountry}
            phone={form.phone}
            onCountryChange={(phoneCountry) => setForm((current) => ({ ...current, phoneCountry }))}
            onPhoneChange={(phone) => setForm((current) => ({ ...current, phone }))}
          />
        </Field>
        <Field label="Current password" validationState="none" validationMessage="Required when changing email or phone."><Input type="password" autoComplete="current-password" value={currentPassword} onChange={(event) => setCurrentPassword(event.target.value)} maxLength={128} /></Field>
        <Button type="submit" appearance="primary" disabled={busy !== ''}>
          {busy === 'save' ? 'Saving…' : 'Save contact details'}
        </Button>
      </form>
    </Card>

    <div className="verification-grid">
      <Card className="adjustment-card">
        <div className="verification-heading">
          <Text as="h2" size={500} weight="semibold">Email</Text>
          <Badge appearance="tint" color={user.emailVerified ? 'success' : 'danger'} icon={user.emailVerified ? <CheckmarkCircleRegular /> : <ShieldErrorRegular />}>
            {user.emailVerified ? 'Verified' : 'Not verified'}
          </Badge>
        </div>
        <Text>{user.email || 'Add an email address above.'}</Text>
        {!user.emailVerified && <>
          <Button appearance="secondary" disabled={busy !== '' || !user.email} onClick={() => void sendCode('email')}>
            {busy === 'send-email' ? 'Sending…' : 'Send email code'}
          </Button>
          <form className="verification-code-form" onSubmit={(event) => { event.preventDefault(); void verify('email'); }}>
            <Field label="Six-digit email code" required>
              <Input value={emailCode} onChange={(event) => setEmailCode(event.target.value)} inputMode="numeric" autoComplete="one-time-code" minLength={6} maxLength={6} required />
            </Field>
            <Button type="submit" appearance="primary" disabled={busy !== ''}>{busy === 'verify-email' ? 'Checking…' : 'Verify email'}</Button>
          </form>
        </>}
      </Card>
      <Card className="adjustment-card">
        <div className="verification-heading">
          <Text as="h2" size={500} weight="semibold">Phone</Text>
          <Badge appearance="tint" color={user.phoneVerified ? 'success' : 'danger'} icon={user.phoneVerified ? <CheckmarkCircleRegular /> : <ShieldErrorRegular />}>
            {user.phoneVerified ? 'Verified' : 'Not verified'}
          </Badge>
        </div>
        <Text>{user.phone}</Text>
        {!user.phoneVerified && <>
          <Button appearance="secondary" disabled={busy !== '' || !user.phone} onClick={() => void sendCode('phone')}>
            {busy === 'send-phone' ? 'Sending…' : 'Send text-message code'}
          </Button>
          <form className="verification-code-form" onSubmit={(event) => { event.preventDefault(); void verify('phone'); }}>
            <Field label="Six-digit phone code" required>
              <Input value={phoneCode} onChange={(event) => setPhoneCode(event.target.value)} inputMode="numeric" autoComplete="one-time-code" minLength={6} maxLength={6} required />
            </Field>
            <Button type="submit" appearance="primary" disabled={busy !== ''}>{busy === 'verify-phone' ? 'Checking…' : 'Verify phone'}</Button>
          </form>
        </>}
      </Card>
    </div>
  </main>;
}
