 'use client';
import Link from 'next/link';
import { useCallback } from 'react';
import { Button, Card, Text } from '@fluentui/react-components';
import { api } from '@/api';
import { useApiData } from '@/hooks/useApiData';
import { PageStates } from '@/components/PageStates';
const money = (n: number) => `PKR ${n.toLocaleString('en-PK', {maximumFractionDigits: 2, minimumFractionDigits: 2})}`;
export default function DashboardPage() {
  const load = useCallback(async () => { const [products, suppliers, accounts, sales] = await Promise.all([api.listProducts(), api.listSuppliers(), api.listCreditAccounts(), api.listRecentSales()]); return {products, suppliers, accounts, sales}; }, []);
  const state = useApiData(load, () => false);
  return <main className="page-main admin-main operations-dashboard">
    <div className="dashboard-toolbar"><div><span className="dashboard-eyebrow">IJAZ & CO / OPERATIONS</span><h1>Business overview</h1><Text>Recorded sales, stock and outstanding accounts in one place.</Text></div><Button onClick={state.reload}>Refresh figures</Button></div>
    <PageStates state={state} emptyTitle="No activity yet" emptyBody="Your recorded activity will appear here." emptyAction={null}>{state.status === 'data' && <>
      <div className="dashboard-metrics">{[
        ['Loaded sales value', money(state.data.sales.reduce((sum,sale) => sum + (sale.status === 'Paid' || sale.status === 'Udhaar' ? sale.total : 0),0)), 'blue'],
        ['Loaded receipts', String(state.data.sales.length), 'teal'],
        ['Customer receivables', money(state.data.accounts.reduce((sum,a) => sum+a.outstanding,0)), 'purple'],
        ['Supplier payables', money(state.data.suppliers.reduce((sum,a) => sum+a.outstandingBalance,0)), 'orange'],
        ['Active products', String(state.data.products.length), 'cyan'],
        ['Reorder / out of stock', String(state.data.products.filter(p => p.stockStatus !== 'In stock').length), 'pink']
      ].map(([label,value,color]) => <div key={label} className={`dashboard-metric dashboard-metric--${color}`}><span>{label}</span><strong>{value}</strong><small>Live recorded data</small></div>)}</div>
      <Card className="dashboard-panel"><div className="section-heading"><h2>Sales summary</h2><Link href="/admin/pos">Open point of sale →</Link></div><Text className="section-hint">Latest sales returned by the sales feed; this is not a lifetime revenue or profit report.</Text><div className="table-scroll"><table className="operations-table"><thead><tr><th>Receipt</th><th>Customer</th><th>Status</th><th className="numeric">Sale amount</th></tr></thead><tbody>{state.data.sales.map(s => <tr key={s.receipt}><td>{s.receipt}</td><td>{s.customer || 'Walk-in customer'}</td><td><span className={`operation-status operation-status--${s.status.toLowerCase()}`}>{s.status}</span></td><td className="numeric">{money(s.total)}</td></tr>)}</tbody></table>{!state.data.sales.length && <p className="dashboard-empty">No sales recorded yet. Completed sales will appear here.</p>}</div></Card>
      <div className="dashboard-panels"><Card className="dashboard-panel"><div className="section-heading"><h2>Customer accounts</h2><Link href="/admin/credit">View statements →</Link></div>{state.data.accounts.slice(0,6).map(a => <div className="dashboard-summary-row" key={a.id}><span>{a.account}<small>{a.status}</small></span><strong>{money(a.outstanding)}</strong></div>)}{!state.data.accounts.length && <p>No customer accounts yet.</p>}</Card><Card className="dashboard-panel"><div className="section-heading"><h2>Supplier accounts</h2><Link href="/admin/suppliers">View payables →</Link></div>{state.data.suppliers.slice(0,6).map(s => <div className="dashboard-summary-row" key={s.id}><span>{s.name}<small>Paid: {money(s.totalPaid)}</small></span><strong>{money(s.outstandingBalance)}</strong></div>)}{!state.data.suppliers.length && <p>No supplier accounts yet.</p>}</Card></div>
    </>}</PageStates>
  </main>;
}
