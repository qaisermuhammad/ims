'use client';

import Link from 'next/link';
import { PasswordInput } from '@/components/PasswordInput';
import { assignableRoles, groups, roleAccess, roleLabel } from '@/lib/staffRoles';
import { useCallback, useRef, useState, type FormEvent } from 'react';
import { AddRegular, PeopleRegular } from '@fluentui/react-icons';
import { Badge, Button, Card, Field, Input, MessageBar, Table, TableBody, TableCell, TableHeader, TableHeaderCell, TableRow, Text } from '@fluentui/react-components';
import { api } from '@/api';
import type { StaffUser, AssignableRole } from '@/api/types';
import { PageStates } from '@/components/PageStates';
import { useApiData } from '@/hooks/useApiData';
import { useAuth } from '@/components/AuthProvider';
import { CountryPhoneInput, parseNationalPhone } from '@/components/CountryPhoneInput';
import { formatNationalPhone, getPhoneCountry } from '@/lib/phoneNumbers';
import type { CountryCode } from 'libphonenumber-js';

export default function UsersPage() {
  const { user: currentUser, logout } = useAuth();
  const loadUsers = useCallback(() => api.listStaffUsers(), []);
  const state = useApiData(loadUsers, (items: StaffUser[]) => items.length === 0);
  const [selected, setSelected] = useState<StaffUser | null>(null);
  const [edit, setEdit] = useState({ name: '', email: '', phone: '', phoneCountry: 'PK' as CountryCode, role: 'customer' as AssignableRole, isActive: true, adminPassword: '', reason: '' });
  const [query, setQuery] = useState('');
  const [group, setGroup] = useState('all');
  const [status, setStatus] = useState('all');
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [busy, setBusy] = useState(false);
  const submitting = useRef(false);
  const users = state.status === 'data' ? state.data : [];
  const filtered = users.filter((user) => (group === 'all' || (user.role ?? 'unassigned') === group) && (status === 'all' || user.isActive === (status === 'active')) && `${user.name} ${user.email} ${user.phone}`.toLowerCase().includes(query.trim().toLowerCase()));

  function startEdit(user: StaffUser) {
    setSelected(user); setError(''); setNotice('');
    setEdit({ name: user.name, email: user.email, phone: formatNationalPhone(user.phone, user.phoneCountry), phoneCountry: getPhoneCountry(user.phoneCountry), role: assignableRoles.includes(user.role as AssignableRole) ? user.role as AssignableRole : 'customer', isActive: user.isActive, adminPassword: '', reason: '' });
  }

  async function saveUser(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); if (!selected || submitting.current) return;
    setError(''); setNotice('');
    const phone = parseNationalPhone(edit.phone, edit.phoneCountry);
    if (!phone || !edit.name.trim()) { setError('Enter a name and valid phone number.'); return; }
    const roleChanged = selected.role !== 'owner' && selected.role !== edit.role;
    const sensitive = phone !== selected.phone || edit.email.trim().toLowerCase() !== selected.email.toLowerCase() || edit.isActive !== selected.isActive || roleChanged;
    if (sensitive && !edit.adminPassword) { setError('Enter your super-admin password to confirm contact or access changes.'); return; }
    if (!edit.reason.trim()) { setError('Enter a reason for this change.'); return; }
    submitting.current = true; setBusy(true);
    try {
      await api.updateStaffUser(selected.id, { name: edit.name.trim(), email: edit.email.trim(), phone, phoneCountry: edit.phoneCountry, isActive: edit.isActive, ...(roleChanged ? { role: edit.role } : {}), adminPassword: edit.adminPassword, reason: edit.reason.trim() });
      setSelected(null); setEdit((value) => ({ ...value, adminPassword: '' }));
      if (selected.id === currentUser?.id && sensitive) { await logout(); return; }
      setNotice(`${edit.name.trim()} updated. Contact and access changes revoke existing sessions.`); void state.reload();
    } catch (reason) { setError(reason instanceof Error ? reason.message : 'Account could not be updated.'); setEdit((value) => ({ ...value, adminPassword: '' })); }
    finally { submitting.current = false; setBusy(false); }
  }

  return <main className="page-main admin-main users-workspace">
    <div className="page-title-row"><div><Text className="breadcrumb">Super-admin controls / Access</Text><div className="title-with-icon"><PeopleRegular /><Text as="h1" size={700} weight="semibold">User management</Text></div><Text className="section-hint">Manage individual accounts and assign only the access each person needs.</Text></div><div className="users-actions"><Badge appearance="tint" color="success">Super-admin only</Badge><Link href="/admin/users/create" className="page-action-link"><AddRegular />Create staff account</Link></div></div>
    {error && <MessageBar intent="error">{error}</MessageBar>}{notice && <MessageBar intent="success">{notice}</MessageBar>}
    <Card className="adjustment-card"><Text as="h2" size={500} weight="semibold">All users ({users.length})</Text>
      <div className="users-filters">
        <Field label="Search users"><Input type="search" value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Name, email or phone" /></Field>
        <Field label="User group"><select className="pos-native-select" aria-label="User group" value={group} onChange={(event) => setGroup(event.target.value)}><option value="all">All groups</option>{groups.map((role) => <option key={role ?? 'unassigned'} value={role ?? 'unassigned'}>{roleLabel(role)} ({users.filter((user) => user.role === role).length})</option>)}</select></Field>
        <Field label="Account status"><select className="pos-native-select" aria-label="Account status" value={status} onChange={(event) => setStatus(event.target.value)}><option value="all">All statuses</option><option value="active">Active</option><option value="inactive">Inactive</option></select></Field>
      </div>
      <PageStates state={state} emptyTitle="No user accounts" emptyBody="No accounts have been created." emptyAction={null}>
        {state.status === 'data' && <><Text size={300}>{filtered.length} of {users.length} users shown</Text>{filtered.length === 0 && <Text>No users match these filters.</Text>}{groups.map((role) => {
          const members = filtered.filter((user) => user.role === role);
          return members.length > 0 && <section key={role ?? 'unassigned'} className="users-group"><Text as="h3" weight="semibold">{roleLabel(role)} · {members.length}</Text><div className="table-scroll"><Table size="small" aria-label={`${roleLabel(role)} accounts`}><TableHeader><TableRow><TableHeaderCell>Name</TableHeaderCell><TableHeaderCell>Email</TableHeaderCell><TableHeaderCell>Phone</TableHeaderCell><TableHeaderCell>Status</TableHeaderCell><TableHeaderCell>Action</TableHeaderCell></TableRow></TableHeader><TableBody>{members.map((user) => <TableRow key={user.id}><TableCell>{user.name}{user.id === currentUser?.id ? ' (you)' : ''}<Text className="table-subtext identifier">User ID: {user.userCode || "Pending assignment"}</Text></TableCell><TableCell><Text>{user.email}</Text><Text className="table-subtext">{user.emailVerified ? 'Verified' : 'Not verified'}</Text></TableCell><TableCell><Text>{user.phone}</Text><Text className="table-subtext">{user.phoneVerified ? 'Verified' : 'Not verified'}</Text></TableCell><TableCell><Badge appearance="tint" color={user.isActive ? 'success' : 'danger'}>{user.isActive ? 'Active' : 'Inactive'}</Badge></TableCell><TableCell><Button disabled={busy} onClick={() => startEdit(user)}>Edit {user.name}</Button></TableCell></TableRow>)}</TableBody></Table></div></section>;
        })}</>}
      </PageStates>
    </Card>
    {selected && <Card className="adjustment-card" aria-label="Edit user"><Text as="h2" size={500} weight="semibold">Edit {selected.name}</Text><Text>Changed contacts become unverified. Contact or access changes sign the user out. Passwords are never displayed; use the password-reset flow.</Text>
      <form className="users-form" onSubmit={saveUser}><fieldset disabled={busy}><Field label="Full name" required><Input value={edit.name} onChange={(event) => setEdit((value) => ({ ...value, name: event.target.value }))} maxLength={160} required /></Field>
        <Field label="Email address" required><Input type="email" value={edit.email} onChange={(event) => setEdit((value) => ({ ...value, email: event.target.value }))} maxLength={254} required /></Field>
        <Field label="Phone number" required><CountryPhoneInput country={edit.phoneCountry} phone={edit.phone} onCountryChange={(phoneCountry) => setEdit((value) => ({ ...value, phoneCountry }))} onPhoneChange={(phone) => setEdit((value) => ({ ...value, phone }))} /></Field>
        {selected.role !== 'owner' ? <Field label="Role" validationState="none" validationMessage={roleAccess[edit.role]}><select className="pos-native-select" aria-label="Edit role" value={edit.role} onChange={(event) => setEdit((value) => ({ ...value, role: event.target.value as AssignableRole }))}>{assignableRoles.map((role) => <option key={role} value={role}>{roleLabel(role)}</option>)}</select></Field> : <Text>Group: {roleLabel(selected.role)}. Super-admin grants are managed separately.</Text>}
        <Field label="Access"><select className="pos-native-select" aria-label="Edit access" disabled={selected.id === currentUser?.id} value={edit.isActive ? 'active' : 'inactive'} onChange={(event) => setEdit((value) => ({ ...value, isActive: event.target.value === 'active' }))}><option value="active">Active</option><option value="inactive">Inactive</option></select></Field>
        <Field label="Reason for change" required><Input value={edit.reason} onChange={(event) => setEdit((value) => ({ ...value, reason: event.target.value }))} maxLength={300} placeholder="Explain the correction or access change" required /></Field>
        <Field label="Your super-admin password" validationState="none" validationMessage="Required for contact and access changes."><PasswordInput key={selected.id} autoComplete="current-password" value={edit.adminPassword} onChange={(event) => setEdit((value) => ({ ...value, adminPassword: event.target.value }))} maxLength={128} /></Field>
        <div className="users-actions"><Button type="submit" appearance="primary">{busy ? 'Saving…' : 'Save changes'}</Button><Button type="button" onClick={() => { setSelected(null); setEdit((value) => ({ ...value, adminPassword: '' })); }}>Cancel</Button></div>
      </fieldset></form>
    </Card>}
  </main>;
}
