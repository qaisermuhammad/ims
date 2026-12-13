'use client';

import Link from 'next/link';
import { useRef, useState, type FormEvent } from 'react';
import { AddRegular, PeopleRegular, ShieldPersonRegular, CheckmarkCircleRegular } from '@fluentui/react-icons';
import { Badge, Button, Card, Field, Input, Text } from '@fluentui/react-components';
import type { CountryCode } from 'libphonenumber-js';
import { api, ApiRequestError } from '@/api';
import type { StaffRole, StaffUser } from '@/api/types';
import { CountryPhoneInput, parseNationalPhone } from '@/components/CountryPhoneInput';
import { PasswordInput } from '@/components/PasswordInput';
import { roleAccess, roleLabel, staffRoles } from '@/lib/staffRoles';
import { staffErrorsFromDetails, staffFieldLabels, validateStaffDraft, type StaffErrors, type StaffField } from '@/lib/staffValidation';

const emptyDraft = { name: '', email: '', phone: '', phoneCountry: 'PK' as CountryCode, password: '', role: 'cashier' as StaffRole };

export default function CreateStaffPage() {
  const [draft, setDraft] = useState(emptyDraft);
  const [created, setCreated] = useState<StaffUser | null>(null);
  const [error, setError] = useState('');
  const [fieldErrors, setFieldErrors] = useState<StaffErrors>({});
  const [busy, setBusy] = useState(false);
  const submitting = useRef(false);
  const errorSummary = useRef<HTMLDivElement>(null);
  function reportError(message: string) {
    setError(message);
    requestAnimationFrame(() => errorSummary.current?.focus());
  }

  function updateDraft<K extends keyof typeof draft>(key: K, value: typeof draft[K]) {
    setDraft((current) => ({ ...current, [key]: value }));
    const field = key === 'phoneCountry' ? 'phone' : key;
    setFieldErrors((current) => ({ ...current, [field]: undefined }));
  }

  async function createUser(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (submitting.current) return;
    const errors = validateStaffDraft(draft);
    setFieldErrors(errors); setError('');
    if (Object.keys(errors).length) { reportError('Review the highlighted fields before creating this account.'); return; }
    const phone = parseNationalPhone(draft.phone, draft.phoneCountry)!;
    submitting.current = true; setBusy(true);
    try {
      const user = await api.createStaffUser({ ...draft, name: draft.name.trim(), email: draft.email.trim(), phone });
      setDraft(emptyDraft); setCreated(user);
    } catch (reason) {
      const details = reason instanceof ApiRequestError ? staffErrorsFromDetails(reason.details) : {};
      setFieldErrors(details);
      reportError(Object.values(details).some(Boolean)
        ? 'Account not created. Correct the highlighted details and try again.'
        : reason instanceof Error ? reason.message : 'Account could not be created. Please try again.');
    } finally { submitting.current = false; setBusy(false); }
  }

  const validation = (field: StaffField) => ({
    validationState: fieldErrors[field] ? 'error' as const : 'none' as const,
    validationMessage: fieldErrors[field]
  });

  return <main className="page-main admin-main users-workspace staff-create-page">
    <Link href="/admin/users" className="page-back-link">← Back to user management</Link>
    <div className="page-title-row"><div><Text className="breadcrumb">PEOPLE & ACCESS</Text><div className="title-with-icon"><PeopleRegular /><Text as="h1" size={700} weight="semibold">Create staff account</Text></div><Text className="section-hint">A personal sign-in for every member of your team.</Text></div><Badge appearance="outline">Super-admin only</Badge></div>
    {created ? <Card className="staff-created-card"><CheckmarkCircleRegular /><Text as="h2" size={600} weight="semibold">Account ready</Text><Text>{created.name} can sign in with their email and initial password.</Text><div className="staff-created-details"><span>{roleLabel(created.role)}</span><strong>{created.userCode}</strong></div><div className="users-actions"><Link href="/admin/users" className="page-action-link">View all users</Link><Button onClick={() => setCreated(null)}>Create another account</Button></div></Card> :
    <form className="staff-create-layout" noValidate onSubmit={createUser} aria-busy={busy}>
      <Card className="staff-details-card">
        <div className="staff-card-heading"><span className="staff-step">01</span><div><Text as="h2" size={500} weight="semibold">Employee details</Text><Text className="section-hint">All fields are required. Sign-in uses email and password.</Text></div></div>
        {error && <div ref={errorSummary} tabIndex={-1} className="staff-error-summary" role="alert"><strong>{error}</strong>{Object.entries(fieldErrors).some(([, message]) => message) && <ul>{(Object.entries(fieldErrors) as [StaffField, string][]).filter(([, message]) => message).map(([field, message]) => <li key={field}><a href={`#staff-${field}`}>{staffFieldLabels[field]}: {message}</a></li>)}</ul>}</div>}
        <fieldset disabled={busy} className="staff-fields">
          <Field label="Full name" required {...validation('name')}><Input id="staff-name" autoComplete="name" value={draft.name} onChange={(event) => updateDraft('name', event.target.value)} placeholder="e.g. Ahmed Khan" maxLength={160} required /></Field>
          <Field label="Email address" required {...validation('email')}><Input id="staff-email" type="email" autoComplete="off" value={draft.email} onChange={(event) => updateDraft('email', event.target.value)} placeholder="name@example.com" maxLength={254} required /></Field>
          <Field className="staff-field-wide" label="Phone number" required {...validation('phone')}><CountryPhoneInput id="staff-phone" invalid={Boolean(fieldErrors.phone)} country={draft.phoneCountry} phone={draft.phone} onCountryChange={(value) => updateDraft('phoneCountry', value)} onPhoneChange={(value) => updateDraft('phone', value)} /></Field>
          <Field className="staff-field-wide" label="Initial password" required {...validation('password')} hint="At least 8 characters. Avoid common passwords and share it securely."><PasswordInput id="staff-password" autoComplete="new-password" value={draft.password} onChange={(event) => updateDraft('password', event.target.value)} placeholder="Create a secure password" minLength={8} maxLength={128} required /></Field>
        </fieldset>
        <div className="staff-form-footer"><Text className="section-hint">The user ID is generated automatically.</Text><div className="users-actions"><Link href="/admin/users" className="page-back-link">Cancel</Link><Button type="submit" disabled={busy} appearance="primary" icon={<AddRegular />}>{busy ? 'Creating account…' : 'Create staff account'}</Button></div></div>
      </Card>
      <aside className="staff-access-panel">
        <div className="staff-card-heading"><span className="staff-step">02</span><div><Text as="h2" size={500} weight="semibold">Role & access</Text><Text className="section-hint">Choose the access this employee needs.</Text></div></div>
        <Field label="Staff role" required {...validation('role')}><select id="staff-role" className="pos-native-select" aria-label="Staff role" disabled={busy} value={draft.role} onChange={(event) => updateDraft('role', event.target.value as StaffRole)}>{staffRoles.map((role) => <option key={role} value={role}>{roleLabel(role)}</option>)}</select></Field>
        <div className="staff-role-preview"><ShieldPersonRegular /><strong>{roleLabel(draft.role)}</strong><p>{roleAccess[draft.role]}</p></div>
        <p className="section-hint">Super-admin access cannot be assigned here. Customers register separately.</p>
      </aside>
    </form>}
  </main>;
}
