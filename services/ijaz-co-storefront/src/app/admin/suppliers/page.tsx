'use client';

import { useCallback, useEffect, useRef, useState, type FormEvent } from 'react';
import {
  AddRegular, ArrowSyncRegular, BuildingRetailRegular, CheckmarkCircleRegular, DismissRegular, MoneyRegular
} from '@fluentui/react-icons';
import {
  Badge, Button, Card, Checkbox, Field, Input, MessageBar, Table, TableBody,
  TableCell, TableHeader, TableHeaderCell, TableRow, Text
} from '@fluentui/react-components';
import { api } from '@/api';
import type { Product, Supplier, SupplierLedgerEntry } from '@/api/types';
import { PageStates } from '@/components/PageStates';
import { useApiData } from '@/hooks/useApiData';
import { useDocumentReference } from '@/hooks/useDocumentReference';
import { useAuth } from '@/components/AuthProvider';

const formatMoney = (value: number) => `PKR ${Math.abs(value).toLocaleString('en-PK', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;

interface PurchaseDraftLine {
  product: Product;
  quantity: number;
  unitCost: number;
}

export default function SuppliersPage() {
  const { user } = useAuth();
  const canProcure = user?.role === 'Owner' || user?.role === 'Procurement';
  const canPay = user?.role === 'Owner' || user?.role === 'Accountant';
  const loadSuppliers = useCallback(() => api.listSuppliers(), []);
  const loadProducts = useCallback(() => api.listProducts(), []);
  const suppliersState = useApiData(loadSuppliers, (items: Supplier[]) => items.length === 0);
  const productsState = useApiData(loadProducts, (items: Product[]) => items.length === 0);
  const [selectedSupplierId, setSelectedSupplierId] = useState('');
  const [selectedProductId, setSelectedProductId] = useState('');
  const [supplierDraft, setSupplierDraft] = useState({ name: '', phone: '', address: '' });
  const [invoiceReference, setInvoiceReference] = useState('');
  const [quantity, setQuantity] = useState('');
  const [unitCost, setUnitCost] = useState('');
  const [purchaseItems, setPurchaseItems] = useState<PurchaseDraftLine[]>([]);
  const [paymentAmount, setPaymentAmount] = useState('');
  const [paymentMethod, setPaymentMethod] = useState<'cash' | 'bank' | 'jazzcash'>('cash');
  const [paymentReference, renewPaymentReference, referenceError] = useDocumentReference('SP');
  const [ledger, setLedger] = useState<SupplierLedgerEntry[]>([]);
  const [ledgerError, setLedgerError] = useState('');
  const [ledgerRefresh, setLedgerRefresh] = useState(0);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [busy, setBusy] = useState(false);
  const [cashConfirmed, setCashConfirmed] = useState(false);
  const submitting = useRef(false);
  const wholeProduct = !!selectedProductId && productsState.status === 'data' && productsState.data.some((product) => product.id === selectedProductId && ['each', 'ea', 'piece', 'pieces', 'unit', 'units', 'pack', 'bottle', 'tin', 'can'].includes(product.unit.toLowerCase()));

  const selectedSupplier = suppliersState.status === 'data'
    ? suppliersState.data.find((supplier) => supplier.id === selectedSupplierId)
    : undefined;
  const selectedProduct = productsState.status === 'data'
    ? productsState.data.find((product) => product.id === selectedProductId)
    : undefined;

  useEffect(() => {
    if (!selectedSupplierId && suppliersState.status === 'data') {
      setSelectedSupplierId(suppliersState.data[0]?.id ?? '');
    }
  }, [selectedSupplierId, suppliersState.status, suppliersState.status === 'data' ? suppliersState.data : undefined]);

  useEffect(() => {
    if (!selectedProductId && productsState.status === 'data') {
      setSelectedProductId(productsState.data[0]?.id ?? '');
    }
  }, [productsState.status, productsState.status === 'data' ? productsState.data : undefined, selectedProductId]);

  useEffect(() => {
    let active = true;
    setLedger([]);
    setLedgerError('');
    if (!selectedSupplierId) return () => { active = false; };
    api.getSupplierLedger(selectedSupplierId).then((result) => {
      if (active) setLedger(result.entries);
    }).catch((reason: unknown) => {
      if (active) setLedgerError(reason instanceof Error ? reason.message : 'Supplier ledger could not be loaded.');
    });
    return () => { active = false; };
  }, [selectedSupplierId, ledgerRefresh]);

  function chooseSupplier(id: string) {
    setSelectedSupplierId(id);
    setCashConfirmed(false);
    setPaymentAmount('');
    renewPaymentReference();
    setPurchaseItems([]);
    setInvoiceReference('');
    setQuantity('');
    setUnitCost('');
    setError('');
    setNotice('');
  }

  async function submitSupplier(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (submitting.current) return;
    submitting.current = true;
    setBusy(true);
    setError('');
    setNotice('');
    try {
      if (!supplierDraft.name.trim()) throw new Error('Enter a supplier name.');
      const supplier = await api.createSupplier({ name: supplierDraft.name.trim(), phone: supplierDraft.phone.trim(), address: supplierDraft.address.trim() });
      setSupplierDraft({ name: '', phone: '', address: '' });
      setSelectedSupplierId(supplier.id);
      setNotice(`${supplier.name} added to supplier accounts.`);
      suppliersState.reload();
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Supplier could not be created.');
    } finally {
      submitting.current = false;
      setBusy(false);
    }
  }

  async function receivePurchase(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (submitting.current) return;
    if (!selectedSupplier) {
      setError('Choose a supplier and product before recording a delivery.');
      return;
    }
    if (!invoiceReference.trim()) { setError('Enter the supplier invoice reference.'); return; }
    if (quantity || unitCost) {
      setError('Add the current product details to the invoice before receiving it.');
      return;
    }
    if (purchaseItems.length === 0) {
      setError('Add at least one product line before receiving the delivery.');
      return;
    }
    submitting.current = true;
    setBusy(true);
    setError('');
    setNotice('');
    try {
      const result = await api.receiveSupplierPurchase(selectedSupplier.id, {
        invoiceReference,
        items: purchaseItems.map((item) => ({
          productId: item.product.id,
          quantity: item.quantity,
          unitCost: item.unitCost
        }))
      });
      setInvoiceReference('');
      setQuantity('');
      setUnitCost('');
      setPurchaseItems([]);
      setNotice(`Delivery received. ${result.supplier.name} payable balance is ${formatMoney(result.supplier.outstandingBalance)}.`);
      suppliersState.reload();
      productsState.reload();
      setLedgerRefresh((current) => current + 1);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Supplier delivery could not be recorded.');
    } finally {
      submitting.current = false;
      setBusy(false);
    }
  }

  function addPurchaseLine() {
    if (busy) return;
    if (wholeProduct && !Number.isInteger(Number(quantity))) { setError('This product requires a whole-number quantity.'); return; }
    if (!selectedProduct || !Number.isFinite(Number(quantity)) || Number(quantity) <= 0 ||
      !Number.isFinite(Number(unitCost)) || Number(unitCost) <= 0 ||
      (quantity.split('.')[1]?.length ?? 0) > 4 || (unitCost.split('.')[1]?.length ?? 0) > 2) {
      setError('Choose a product and enter a positive quantity (up to 4 decimals) and unit cost (up to 2 decimals).');
      return;
    }
    if (purchaseItems.some((item) => item.product.id === selectedProduct.id)) {
      setError('A product can appear only once on an invoice. Remove the existing line and add the corrected quantity.');
      return;
    }
    setError('');
    setPurchaseItems((items) => [...items, {
      product: selectedProduct,
      quantity: Number(quantity),
      unitCost: Number(unitCost)
    }]);
    setQuantity('');
    setUnitCost('');
  }

  async function recordPayment(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (submitting.current) return;
    if (!selectedSupplier) {
      setError('Choose a supplier before recording a payment.');
      return;
    }
    if (paymentMethod !== 'cash' || !cashConfirmed || !paymentReference.trim()) {
      setError('Confirm cash was handed to the supplier and wait for the automatic payment number to load.'); return;
    }
    if (!/^\d{1,13}(\.\d{1,2})?$/.test(paymentAmount) || Number(paymentAmount) <= 0 || Number(paymentAmount) > selectedSupplier.outstandingBalance) {
      setError('Enter a positive amount with up to two decimals, no more than the outstanding payable.'); return;
    }
    submitting.current = true;
    setBusy(true);
    setError('');
    setNotice('');
    try {
      const result = await api.recordSupplierPayment(selectedSupplier.id, {
        amount: Number(paymentAmount),
        method: paymentMethod,
        reference: paymentReference
      });
      setPaymentAmount('');
      renewPaymentReference();
      setCashConfirmed(false);
      setNotice(`Payment recorded. ${result.supplier.name} payable balance is ${formatMoney(result.supplier.outstandingBalance)}.`);
      suppliersState.reload();
      setLedgerRefresh((current) => current + 1);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Supplier payment could not be recorded.');
    } finally {
      submitting.current = false;
      setBusy(false);
    }
  }

  return <main className={`page-main admin-main supplier-workspace${canProcure ? '' : ' supplier-workspace--accountant'}`}>
    <div className="page-title-row">
      <div>
        <Text className="breadcrumb">Trade desk <span>/</span> Procurement</Text>
        <div className="title-with-icon"><BuildingRetailRegular /><Text as="h1" size={700} weight="semibold">Suppliers &amp; payables</Text></div>
      </div>
      <Badge appearance="outline" icon={<CheckmarkCircleRegular />}>Receipts update stock atomically</Badge>
    </div>
    {error && <MessageBar intent="error">{error}</MessageBar>}
    {notice && <MessageBar intent="success">{notice}</MessageBar>}

    <div className="pos-columns">
      <section>
        {canProcure && <Card className="adjustment-card">
          <Text as="h2" size={500} weight="semibold">Add a supplier</Text>
          <Text size={300}>Supplier accounts are staff-managed and retained for audit history.</Text>
          <form className="adjustment-form" onSubmit={submitSupplier}>
            <Field label="Supplier name" required><Input disabled={busy} placeholder="Supplier or business name" value={supplierDraft.name} onChange={(event) => setSupplierDraft((value) => ({ ...value, name: event.target.value }))} maxLength={200} required /></Field>
            <Field label="Phone"><Input disabled={busy} type="tel" placeholder="Phone number with country code" value={supplierDraft.phone} onChange={(event) => setSupplierDraft((value) => ({ ...value, phone: event.target.value }))} maxLength={32} /></Field>
            <Field label="Address"><Input disabled={busy} placeholder="Business address" value={supplierDraft.address} onChange={(event) => setSupplierDraft((value) => ({ ...value, address: event.target.value }))} maxLength={300} /></Field>
            <Button type="submit" appearance="primary" icon={<AddRegular />} disabled={busy}>Create supplier</Button>
          </form>
        </Card>}

        {canProcure && <Card className="adjustment-card">
          <Text as="h2" size={500} weight="semibold">Receive supplier delivery</Text>
          <Text size={300}>Receiving an invoice adds stock and creates the supplier payable in one transaction. Duplicate invoice references are rejected. Changing suppliers clears the current draft.</Text>
          <form className="adjustment-form" onSubmit={receivePurchase}>
            <Field label="Supplier" required>
              <select className="pos-native-select" aria-label="Supplier" required disabled={busy} value={selectedSupplierId} onChange={(event) => { chooseSupplier(event.target.value); }}>
                <option value="">Select a supplier</option>{suppliersState.status === 'data' && suppliersState.data.map((supplier) => <option key={supplier.id} value={supplier.id}>{supplier.name}</option>)}
              </select>
            </Field>
            <Field label="Supplier invoice number" required hint="Use the number printed on the supplier’s invoice; internal receipt IDs are generated automatically."><Input disabled={busy} placeholder="Supplier invoice number" value={invoiceReference} onChange={(event) => setInvoiceReference(event.target.value)} maxLength={64} required /></Field>
            <Field label="Product" required>
              <select className="pos-native-select" aria-label="Received product" disabled={busy} value={selectedProductId} onChange={(event) => setSelectedProductId(event.target.value)}>
                <option value="">Select a product</option>{productsState.status === 'data' && productsState.data.map((product) => <option key={product.id} value={product.id}>{product.name} · {product.sku}</option>)}
              </select>
            </Field>
            <Field label={`Quantity (${selectedProduct?.unit ?? 'unit'})`}><Input disabled={busy} type="number" min={wholeProduct ? "1" : "0.0001"} step={wholeProduct ? "1" : "0.0001"} value={quantity} onChange={(event) => setQuantity(event.target.value)} /></Field>
            <Field label="Unit cost (PKR)"><Input disabled={busy} type="number" min="0.01" step="0.01" value={unitCost} onChange={(event) => setUnitCost(event.target.value)} /></Field>
            <Button type="button" appearance="secondary" icon={<AddRegular />} onClick={addPurchaseLine} disabled={busy || !selectedProduct}>Add invoice line</Button>
            {purchaseItems.length > 0 && <div className="table-scroll"><Table size="small" aria-label="Supplier invoice draft">
              <TableHeader><TableRow><TableHeaderCell>Product</TableHeaderCell><TableHeaderCell>Quantity</TableHeaderCell><TableHeaderCell>Unit cost</TableHeaderCell><TableHeaderCell>Line total</TableHeaderCell><TableHeaderCell>Remove</TableHeaderCell></TableRow></TableHeader>
              <TableBody>{purchaseItems.map((item) => <TableRow key={item.product.id}>
                <TableCell>{item.product.name}</TableCell>
                <TableCell>{item.quantity.toFixed(4)} {item.product.unit}</TableCell>
                <TableCell>{formatMoney(item.unitCost)}</TableCell>
                <TableCell>{formatMoney(item.quantity * item.unitCost)}</TableCell>
                <TableCell><Button type="button" appearance="subtle" icon={<DismissRegular />} disabled={busy} aria-label={`Remove ${item.product.name}`} onClick={() => setPurchaseItems((items) => items.filter((line) => line.product.id !== item.product.id))} /></TableCell>
              </TableRow>)}</TableBody>
            </Table></div>}
            <Button type="submit" appearance="primary" icon={<ArrowSyncRegular />} disabled={busy || !selectedSupplier || purchaseItems.length === 0}>Receive delivery</Button>
          </form>
        </Card>}
      </section>

      <section className="pos-sales-column">
        {canPay && <Card className="adjustment-card">
          <Text as="h2" size={500} weight="semibold">Supplier payment</Text>
          <Text size={300}>Payments are append-only and cannot exceed the supplier’s outstanding payable.</Text>
          <form className="adjustment-form" onSubmit={recordPayment}>
            <Field label="Supplier account" required>
              <select className="pos-native-select" aria-label="Supplier account" required disabled={busy} value={selectedSupplierId} onChange={(event) => { chooseSupplier(event.target.value); }}>
                <option value="">Select a supplier</option>{suppliersState.status === 'data' && suppliersState.data.map((supplier) => <option key={supplier.id} value={supplier.id}>{supplier.name}</option>)}
              </select>
            </Field>
            <Field label="Amount (PKR)" required><Input disabled={busy} type="number" min="0.01" step="0.01" value={paymentAmount} onChange={(event) => { setPaymentAmount(event.target.value); setCashConfirmed(false); }} required /></Field>
            <Field label="Payment method">
              <select className="pos-native-select" aria-label="Payment method" disabled={busy} value={paymentMethod} onChange={(event) => { setPaymentMethod(event.target.value as typeof paymentMethod); setCashConfirmed(false); }}>
                <option value="cash">Cash</option><option value="bank" disabled>Bank transfer · setup required</option><option value="jazzcash" disabled>JazzCash · setup required</option>
              </select>
            </Field>
            <Field label="Cash payment number" hint="Generated automatically; retained if a submission fails."><Input readOnly placeholder="Generating payment number…" value={paymentReference} />{referenceError && <><Text role="alert">{referenceError}</Text><Button type="button" onClick={() => void renewPaymentReference()}>Retry number</Button></>}</Field>
            <Checkbox label="I have handed this cash to the supplier" checked={cashConfirmed} disabled={busy} onChange={(_, data) => setCashConfirmed(!!data.checked)} />
            <Text size={200}>This records a cash disbursement; it does not transfer money.</Text>
            <Button type="submit" appearance="primary" icon={<MoneyRegular />} disabled={busy || !selectedSupplier || !cashConfirmed}>Record cash payment</Button>
          </form>
        </Card>}
        {selectedSupplier && <Card className="receipt-card">
          <Text as="h2" size={500} weight="semibold">{selectedSupplier.name} account</Text>
          <Text size={300}>{selectedSupplier.phone || 'No phone recorded'} · {selectedSupplier.address || 'No address recorded'}</Text>
          <dl className="account-summary"><div><dt>Total purchases</dt><dd>{formatMoney(selectedSupplier.totalPurchased)}</dd></div><div><dt>Total paid to supplier</dt><dd>{formatMoney(selectedSupplier.totalPaid)}</dd></div><div><dt>Still payable</dt><dd>{formatMoney(selectedSupplier.outstandingBalance)}</dd></div></dl>
          <Text>Purchases increase what we owe. Payments reduce it. Totals include the full account history.</Text>
          <div className="sale-total"><Text weight="semibold">Outstanding payable</Text><Text as="strong" size={600} weight="semibold">{formatMoney(selectedSupplier.outstandingBalance)}</Text></div>
          {ledgerError && <MessageBar intent="error">{ledgerError}</MessageBar>}
          <div className="table-scroll"><Table size="small" aria-label="Supplier ledger">
            <TableHeader><TableRow><TableHeaderCell>Entry</TableHeaderCell><TableHeaderCell>Reference / method</TableHeaderCell><TableHeaderCell>Amount</TableHeaderCell></TableRow></TableHeader>
            <TableBody>{ledger.map((entry) => <TableRow key={entry.id}>
              <TableCell>{entry.type === 'purchase' ? 'Invoice received' : 'Payment'}<Text className="table-subtext">{new Date(entry.createdAt).toLocaleDateString()}</Text></TableCell>
              <TableCell>{entry.reference || entry.method || '—'}</TableCell>
              <TableCell>{entry.amount < 0 ? '−' : ''}{formatMoney(entry.amount)}</TableCell>
            </TableRow>)}</TableBody>
          </Table></div>
        </Card>}
      </section>
    </div>
    <PageStates state={suppliersState} emptyTitle="No suppliers registered" emptyBody="Create a supplier account to record purchase deliveries, inventory receipts, and payables." emptyAction={null}>
      {suppliersState.status === 'data' && <Card className="table-card">
        <Text as="h2" size={500} weight="semibold">Supplier balances</Text>
        <div className="table-scroll"><Table size="small" aria-label="Supplier accounts">
          <TableHeader><TableRow><TableHeaderCell>Supplier</TableHeaderCell><TableHeaderCell>Phone</TableHeaderCell><TableHeaderCell>Purchases</TableHeaderCell><TableHeaderCell>Paid</TableHeaderCell><TableHeaderCell>Still payable</TableHeaderCell></TableRow></TableHeader>
          <TableBody>{suppliersState.data.map((supplier) => <TableRow key={supplier.id}>
            <TableCell><Button appearance="subtle" disabled={busy} onClick={() => { chooseSupplier(supplier.id); }}>{supplier.name}</Button></TableCell>
            <TableCell>{supplier.phone || '—'}</TableCell>
            <TableCell>{formatMoney(supplier.totalPurchased)}</TableCell><TableCell>{formatMoney(supplier.totalPaid)}</TableCell><TableCell>{formatMoney(supplier.outstandingBalance)}</TableCell>
          </TableRow>)}</TableBody>
        </Table></div>
      </Card>}
    </PageStates>
  </main>;
}
