'use client';

import { useCallback, useRef, useState, type FormEvent } from 'react';
import {
  ArrowDownloadRegular, ArrowSyncRegular, CalendarRegular, CheckmarkCircleRegular,
  CreditCardClockRegular, MoneyRegular, PeopleRegular, SearchRegular, WarningRegular
} from '@fluentui/react-icons';
import {
  Badge, Button, Card, Checkbox, Field, Input, MessageBar, Tab, TabList,
  Table, TableBody, TableCell, TableHeader, TableHeaderCell, TableRow, Text
} from '@fluentui/react-components';
import { api } from '@/api';
import type { CreditAccount, CreditPaymentRecord, RecoveryExport } from '@/api/types';
import { useApiData } from '@/hooks/useApiData';
import { useDocumentReference } from '@/hooks/useDocumentReference';
import { PageStates } from '@/components/PageStates';

type CreditTab = 'accounts' | 'payments' | 'statement' | 'recovery';
const formatMoney = (amount: number) => `PKR ${amount.toLocaleString('en-PK', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;

export default function CreditPage() {
  const [activeTab, setActiveTab] = useState<CreditTab>('accounts');
  const [query, setQuery] = useState('');
  const [selectedAccount, setSelectedAccount] = useState('');
  const [amount, setAmount] = useState('');
  const [reference, renewReference, referenceError] = useDocumentReference('CR');
  const [method, setMethod] = useState<'cash' | 'bank' | 'jazzcash'>('cash');
  const [message, setMessage] = useState('');
  const [recoveryNotice, setRecoveryNotice] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [confirmed, setConfirmed] = useState(false);
  const submitting = useRef(false);
  const loadAccounts = useCallback(() => api.listCreditAccounts(activeTab === 'accounts' ? query : ''), [query, activeTab]);
  const loadPayments = useCallback(() => activeTab === 'payments' ? api.listCreditPayments() : Promise.resolve([]), [activeTab]);
  const loadRecovery = useCallback(() => activeTab === 'recovery' ? api.listRecoveryExports() : Promise.resolve([]), [activeTab]);
  const accountsState = useApiData(loadAccounts, (items: CreditAccount[]) => items.length === 0);
  const paymentsState = useApiData(loadPayments, (items: CreditPaymentRecord[]) => items.length === 0);
  const recoveryState = useApiData(loadRecovery, (items: RecoveryExport[]) => items.length === 0);

  const loadStatement = useCallback(() => activeTab === 'statement' && selectedAccount ? api.getCreditStatement(selectedAccount) : Promise.resolve(null), [activeTab, selectedAccount]);
  const statementState = useApiData(loadStatement, (value) => value === null);

  async function submitPayment(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (submitting.current) return;
    setError('');
    setMessage('');
    if (!selectedAccount || method !== 'cash' || !confirmed || !reference.trim()) { setError('Select an account and confirm physical cash receipt. Wait for the automatic receipt number to load.'); return; }
    const account = accountsState.status === 'data' ? accountsState.data.find((item) => item.id === selectedAccount) : undefined;
    if (!account || Number(amount) > account.outstanding) { setError('Select a current account and enter no more than its outstanding balance.'); return; }
    if (!/^\d{1,13}(\.\d{1,2})?$/.test(amount)) { setError('Enter a valid amount with up to two decimal places.'); return; }
    const numericAmount = Number(amount);
    if (!Number.isFinite(numericAmount) || numericAmount <= 0) { setError('Enter a payment amount greater than zero.'); return; }
    submitting.current = true; setBusy(true);
    try {
      const result = await api.recordCreditPayment(selectedAccount, { amount: numericAmount, method, reference });
      setMessage(`Payment ${reference} recorded. Updated balance: ${formatMoney(result.balance)}.`);
      setAmount('');
      renewReference(); setConfirmed(false);
      void accountsState.reload();
      void paymentsState.reload();
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Payment could not be recorded.');
    } finally { submitting.current = false; setBusy(false); }
  }

  return <main className="page-main admin-main credit-workspace">
    <section className="credit-intro">
      <div className="section-heading credit-heading">
        <div className="title-with-icon"><CreditCardClockRegular /><Text as="h1" size={700} weight="semibold">Credit accounts</Text></div>
        <Badge appearance="outline" icon={<PeopleRegular />}>Udhaar ledger · live accounts</Badge>
      </div>
      <Text className="credit-intro-copy">Review customer balances, credit limits and payment follow-up across your trade accounts.</Text>
    </section>
    <TabList className="credit-tabs" selectedValue={activeTab} onTabSelect={(_event, data) => setActiveTab(data.value as CreditTab)} aria-label="Credit account sections">
      <Tab value="accounts" icon={<PeopleRegular />}>Accounts</Tab>
      <Tab value="payments" icon={<MoneyRegular />}>Payments</Tab>
      <Tab value="statement" icon={<MoneyRegular />}>Account statement</Tab>
      <Tab value="recovery" icon={<ArrowDownloadRegular />}>Recovery exports</Tab>
    </TabList>

    {activeTab === 'accounts' && <section aria-label="Account balances">
      <div className="section-heading">
        <div className="section-heading-title"><span className="section-icon"><PeopleRegular /></span><div><Text as="h2" size={500} weight="semibold">Account balances</Text><Text className="section-hint">Outstanding amounts · credit limits · payment due dates</Text></div></div>
        <label className="catalog-search"><span className="sr-only">Search accounts</span><input type="search" value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Search accounts" /></label>
      </div>
      <Card className="table-card">
        <PageStates state={accountsState} emptyTitle="No accounts to show" emptyBody="No Udhaar accounts match your search. Clear the filter to see all customer accounts." emptyAction={<Button appearance="primary" icon={<SearchRegular />} onClick={() => setQuery('')}>Clear search</Button>}>
          {accountsState.status === 'data' && <div className="table-scroll"><Table size="small" aria-label="Udhaar accounts">
            <TableHeader><TableRow><TableHeaderCell>Account</TableHeaderCell><TableHeaderCell>Outstanding</TableHeaderCell><TableHeaderCell>Credit limit</TableHeaderCell><TableHeaderCell>Payment status</TableHeaderCell><TableHeaderCell>Due date</TableHeaderCell><TableHeaderCell>Utilization</TableHeaderCell><TableHeaderCell>Statement</TableHeaderCell></TableRow></TableHeader>
            <TableBody>{accountsState.data.map((account) => <TableRow key={account.id}>
              <TableCell><Text weight="semibold">{account.account}</Text><Text className="table-subtext identifier">Account ID: {account.accountNumber || "Pending assignment"}</Text></TableCell>
              <TableCell><Text weight="semibold">{formatMoney(account.outstanding)}</Text></TableCell>
              <TableCell>{formatMoney(account.creditLimit)}</TableCell>
              <TableCell><Badge appearance="tint" color={account.status === 'Credit blocked' ? 'danger' : account.status === 'Overdue' ? 'warning' : 'success'} icon={account.status === 'Current' ? <CheckmarkCircleRegular /> : account.status === 'Due soon' ? <CalendarRegular /> : <WarningRegular />}>{account.status}</Badge></TableCell>
              <TableCell>{account.dueDate}</TableCell>
              <TableCell><span className="utilization-track"><span style={{ width: `${Math.min(100, Math.max(0, account.creditLimit > 0 ? account.outstanding / account.creditLimit * 100 : account.outstanding > 0 ? 100 : 0))}%` }} className={`utilization-fill ${account.outstanding > account.creditLimit ? 'utilization-fill--over' : (account.creditLimit > 0 ? account.outstanding / account.creditLimit : 0) > .75 ? 'utilization-fill--high' : (account.creditLimit > 0 ? account.outstanding / account.creditLimit : 0) > .4 ? 'utilization-fill--mid' : 'utilization-fill--low'}`} /></span><Text size={200}>{Math.round((account.creditLimit > 0 ? account.outstanding / account.creditLimit : 0) * 100)}%</Text></TableCell>
              <TableCell><Button onClick={() => { setSelectedAccount(account.id); setActiveTab('statement'); }}>View statement</Button></TableCell>
            </TableRow>)}</TableBody>
          </Table></div>}
        </PageStates>
      </Card>
    </section>}

    {activeTab === 'payments' && <section className="credit-payments">
      <div className="section-heading"><div className="section-heading-title"><span className="section-icon"><MoneyRegular /></span><div><Text as="h2" size={500} weight="semibold">Record a payment</Text><Text className="section-hint">Udhaar payments are append-only ledger entries.</Text></div></div></div>
      {error && <MessageBar intent="error">{error}</MessageBar>}
      {message && <MessageBar intent="success">{message}</MessageBar>}
      <Card className="payment-entry-card">
        <form className="payment-form" onSubmit={submitPayment}>
          {accountsState.status === 'error' && <MessageBar intent="error">Accounts could not load. <Button onClick={accountsState.reload}>Retry accounts</Button></MessageBar>}
          <Field label="Account" required>
            <select className="pos-native-select" aria-label="Account" required disabled={busy} value={selectedAccount} onChange={(event) => { setSelectedAccount(event.target.value); setConfirmed(false); }}><option value="">Select account</option>{accountsState.status === 'data' && accountsState.data.map((account) => <option key={account.id} value={account.id}>{account.account} — {formatMoney(account.outstanding)} outstanding</option>)}</select>
          </Field>
          <Field label="Amount (PKR)" required hint="Enter no more than the selected account’s outstanding balance. Recorded payments cannot be edited.">
            <Input type="number" min="0.01" step="0.01" max={accountsState.status === 'data' ? accountsState.data.find(a => a.id === selectedAccount)?.outstanding : undefined} value={amount} disabled={busy} onChange={(event) => { setAmount(event.target.value); setConfirmed(false); }} required />
          </Field>
          <Field label="Payment method" required>
            <select className="pos-native-select" aria-label="Payment method" disabled={busy} value={method} onChange={(event) => { setMethod(event.target.value as typeof method); setConfirmed(false); }}>
              <option value="cash">Cash</option><option value="bank" disabled>Bank transfer · setup required</option><option value="jazzcash" disabled>JazzCash · setup required</option>
            </select>
          </Field>
          <Field label="Cash receipt number" hint="Generated automatically; retained if a submission fails."><Input value={reference} readOnly placeholder="Assigning receipt number…" />{referenceError && <><Text role="alert">{referenceError}</Text><Button type="button" onClick={() => void renewReference()}>Retry number</Button></>}</Field>
          <div className="payment-confirmation"><Checkbox label="I have physically received and counted this cash" checked={confirmed} disabled={busy} onChange={(_, data) => setConfirmed(!!data.checked)} /></div><div className="payment-actions"><Button type="submit" disabled={busy || !confirmed || !selectedAccount || !reference || !amount} appearance="primary" icon={<CheckmarkCircleRegular />}>{busy ? "Recording…" : "Record cash payment"}</Button></div>
        </form>
      </Card>
      <div className="section-heading payment-history-heading"><div className="section-heading-title"><span className="section-icon"><CalendarRegular /></span><div><Text as="h2" size={500} weight="semibold">Payment history</Text><Text className="section-hint">Recorded credit payments</Text></div></div></div>
      <PageStates state={paymentsState} emptyTitle="No payments recorded yet" emptyBody="Recorded customer payments will appear here with their ledger reference." emptyAction={<Button appearance="secondary" icon={<MoneyRegular />} onClick={() => document.querySelector<HTMLSelectElement>('.payment-form select')?.focus()}>Enter a payment</Button>}>
        {paymentsState.status === 'data' && <Card className="table-card"><div className="table-scroll"><Table size="small" aria-label="Credit payment history">
          <TableHeader><TableRow><TableHeaderCell>Account</TableHeaderCell><TableHeaderCell>Amount</TableHeaderCell><TableHeaderCell>Method</TableHeaderCell><TableHeaderCell>Reference</TableHeaderCell><TableHeaderCell>Recorded</TableHeaderCell><TableHeaderCell>Recorded by</TableHeaderCell></TableRow></TableHeader>
          <TableBody>{paymentsState.data.map((payment) => <TableRow key={payment.id}><TableCell>{payment.account}</TableCell><TableCell>{formatMoney(payment.amount)}</TableCell><TableCell>{payment.method}</TableCell><TableCell>{payment.reference || "—"}</TableCell><TableCell>{payment.recordedAt}</TableCell><TableCell>{payment.recordedBy || 'Legacy record'}</TableCell></TableRow>)}</TableBody>
        </Table></div></Card>}
      </PageStates>
    </section>}

    {activeTab === 'statement' && <section className="credit-statement">
      <Text as="h2" size={500} weight="semibold">Customer account statement</Text>
      <Field label="Customer account"><select className="pos-native-select" aria-label="Statement customer account" value={selectedAccount} onChange={(event) => setSelectedAccount(event.target.value)}><option value="">Choose an account</option>{accountsState.status === 'data' && accountsState.data.map((account) => <option key={account.id} value={account.id}>{account.account}</option>)}</select></Field>
      <PageStates state={statementState} emptyTitle="Select a customer account" emptyBody="See charges, payments and reversals with the resulting balance." emptyAction={null}>
        {statementState.status === 'data' && statementState.data && <Card className="table-card">
          {!statementState.data.reconciled && <MessageBar intent="error">This account does not reconcile with its ledger. Resolve the discrepancy before recording payments.</MessageBar>}
          <dl className="account-summary"><div><dt>Total debits / charges</dt><dd>{formatMoney(Number(statementState.data.totalDebits))}</dd></div><div><dt>Total credits / reductions</dt><dd>{formatMoney(Number(statementState.data.totalCredits))}</dd></div><div><dt>Ledger outstanding</dt><dd>{formatMoney(Number(statementState.data.ledgerBalance))}</dd></div></dl>
          <Text>Debits increase what the customer owes; credits reduce it. Reversals remain visible. Totals cover all history; the latest 100 entries appear below, newest first.</Text>
          {statementState.data.hasMore && <MessageBar intent="info">Older entries are not shown in this view; they are included in totals and running balances.</MessageBar>}
          <div className="table-scroll"><Table aria-label="Customer account statement"><TableHeader><TableRow><TableHeaderCell>Date</TableHeaderCell><TableHeaderCell>Source / reference</TableHeaderCell><TableHeaderCell>Debit</TableHeaderCell><TableHeaderCell>Credit</TableHeaderCell><TableHeaderCell>Balance after entry</TableHeaderCell></TableRow></TableHeader><TableBody>{statementState.data.entries.map((entry) => <TableRow key={entry.entryId}><TableCell>{new Date(entry.createdAt).toLocaleString()}</TableCell><TableCell>{entry.source}<Text className="table-subtext">{entry.reference}</Text></TableCell><TableCell>{formatMoney(Number(entry.debit))}</TableCell><TableCell>{formatMoney(Number(entry.credit))}</TableCell><TableCell>{formatMoney(Number(entry.balance))}</TableCell></TableRow>)}</TableBody></Table></div>{!statementState.data.entries.length && <Text className="dashboard-empty">No ledger entries for this account yet.</Text>}
        </Card>}
      </PageStates>
    </section>}

    {activeTab === 'recovery' && <section>
      <div className="section-heading"><div className="section-heading-title"><span className="section-icon"><ArrowDownloadRegular /></span><div><Text as="h2" size={500} weight="semibold">Recovery exports</Text><Text className="section-hint">30-day recovery summaries · ready for authorized review</Text></div></div><Badge appearance="outline" icon={<ArrowSyncRegular />}>Daily schedule</Badge></div>
      {recoveryNotice && <MessageBar intent="info">{recoveryNotice}</MessageBar>}
      <PageStates state={recoveryState} emptyTitle="No recovery summary ready" emptyBody="No 30-day recovery summary is awaiting review today." emptyAction={<Button appearance="primary" icon={<CalendarRegular />} onClick={() => setRecoveryNotice('Recovery exports are generated by the configured background worker. No downloadable file is available on this page yet.')}>Review recovery schedule</Button>}>
        {recoveryState.status === 'data' && <Card className="table-card"><div className="table-scroll"><Table size="small" aria-label="Recovery exports">
          <TableHeader><TableRow><TableHeaderCell>Account</TableHeaderCell><TableHeaderCell>Period</TableHeaderCell><TableHeaderCell>Status</TableHeaderCell><TableHeaderCell>Action</TableHeaderCell></TableRow></TableHeader>
          <TableBody>{recoveryState.data.map((exportItem) => <TableRow key={exportItem.id}><TableCell>{exportItem.customer}</TableCell><TableCell>{exportItem.period}</TableCell><TableCell><Badge appearance="tint" color="success">{exportItem.status}</Badge></TableCell><TableCell><Text>Download unavailable</Text></TableCell></TableRow>)}</TableBody>
        </Table></div></Card>}
      </PageStates>
    </section>}
  </main>;
}
