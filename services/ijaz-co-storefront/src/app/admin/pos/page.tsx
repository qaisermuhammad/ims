'use client';

import './terminal.css';
import { useCallback, useEffect, useRef, useState, type FormEvent } from 'react';
import { ArrowSyncRegular, BarcodeScannerRegular, DismissRegular, PrintRegular } from '@fluentui/react-icons';
import { Badge, Button, Card, Checkbox, Field, Input, MessageBar, Table, TableBody, TableCell, TableHeader, TableHeaderCell, TableRow, Text } from '@fluentui/react-components';
import { api } from '@/api';
import type { Customer, Product, PosReceipt, SaleRecord, SyncOperation } from '@/api/types';
import { useAuth } from '@/components/AuthProvider';
import { BrandLogo } from '@/components/BrandLogo';
import { useApiData } from '@/hooks/useApiData';
import { PageStates } from '@/components/PageStates';
import { connectScale, printReceipt, readScaleValues } from '@/features/pos/deviceAdapters';
import { cashError, formatMoney, isWholeUnit, lineCents, quantityError } from '@/features/pos/saleMath';

type CartItem = { product: Product; quantity: string };
type QueuedSale = { operation: SyncOperation; names: string[]; status: 'pending' | 'rejected'; error?: string };
type Outcome = { message: string; intent: 'success' | 'warning' | 'error' };

export default function PosPage() {
  const { user } = useAuth();
  const productsState = useApiData(useCallback(() => api.listProducts(), []), (items: Product[]) => !items.length);
  const customersState = useApiData(useCallback(() => api.listCustomers(), []), (items: Customer[]) => !items.length);
  const [salesDay, setSalesDay] = useState(() => new Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Shanghai', year: 'numeric', month: '2-digit', day: '2-digit' }).format(new Date()));
  const [salesScope, setSalesScope] = useState<'all' | 'mine'>('all');
  const salesState = useApiData(useCallback(() => api.listRecentSales(salesDay), [salesDay]), (items: SaleRecord[]) => !items.length);
  const [catalogOpen, setCatalogOpen] = useState(false);
  const [keypadTarget, setKeypadTarget] = useState<'code' | 'quantity' | 'cash'>('code');
  const cashInput = useRef<HTMLInputElement>(null);
  const [search, setSearch] = useState('');
  const [code, setCode] = useState('');
  const [selectedProduct, setSelectedProduct] = useState<Product | null>(null);
  const [quantity, setQuantity] = useState('1');
  const [cart, setCart] = useState<CartItem[]>([]);
  const [customerId, setCustomerId] = useState('walk-in');
  const [customerQuery, setCustomerQuery] = useState('');
  const [payment, setPayment] = useState<'cash' | 'bank' | 'credit' | 'card' | 'easypaisa' | 'jazzcash' | 'raast'>('cash');
  const [cash, setCash] = useState('');
  const [cashSettlement, setCashSettlement] = useState<'change' | 'udhaar' | 'stored'>('change');
  const [reference, setReference] = useState('');
  const [cashConfirmed, setCashConfirmed] = useState(false);
  const [online, setOnline] = useState(true);
  const [queue, setQueue] = useState<QueuedSale[]>([]);
  const queueRef = useRef<QueuedSale[]>([]);
  const [queueReady, setQueueReady] = useState(false);
  const [busy, setBusy] = useState(false);
  const [lookupBusy, setLookupBusy] = useState(false);
  const [outcome, setOutcome] = useState<Outcome | null>(null);
  const [lastReceipt, setLastReceipt] = useState<PosReceipt | null>(null);
  const [receiptPreviewOpen, setReceiptPreviewOpen] = useState(false);
  const [quantityTouched, setQuantityTouched] = useState(false);
  const [deviceMessage, setDeviceMessage] = useState('');
  const [confirmClear, setConfirmClear] = useState(false);
  const [reviewedKey, setReviewedKey] = useState<string | null>(null);
  const scannerInput = useRef<HTMLInputElement>(null);
  const requestLock = useRef(false);
  const scaleDisconnect = useRef<(() => Promise<void>) | null>(null);
  const scaleUnit = useRef('');
  const queueKey = user ? `ijaz-pos-queue:${user.id}` : '';
  const clientId = user ? `ijaz-pos-${user.id}` : '';
  const customer = customersState.status === 'data' ? customersState.data.find((entry) => entry.id === customerId) : undefined;
  const wholesale = customer?.type === 'Verified wholesale';
  const priceOf = (product: Product) => wholesale ? product.wholesalePrice : product.retailPrice;
  const reservedQuantity = (id: string) => queue.filter((entry) => entry.status === 'pending').reduce((sum, entry) => sum + entry.operation.payload.items.filter((item) => item.productId === id).reduce((qty, item) => qty + item.quantity, 0), 0);
  const available = (product: Product) => Math.max(0, product.quantity - reservedQuantity(product.id));
  const totalCents = cart.reduce((sum, item) => sum + lineCents(Number(item.quantity), priceOf(item.product)), 0);
  const total = totalCents / 100;
  const cartInvalid = cart.some((item) => quantityError(item.quantity, item.product.unit, available(item.product)));
  const cashCents = Math.round(Number(cash) * 100);
  const cashFormatError = !/^\d{1,13}(\.\d{1,2})?$/.test(cash) || cashCents <= 0 ? 'Enter cash received, with up to two decimal places.' : '';
  const cashSettlementError = cashSettlement === 'udhaar'
    ? !customer?.credit ? 'Select a registered customer with a credit account.' : cashCents >= totalCents ? 'Cash must be less than the sale total for partial Udhaar.' : customer.credit.status === 'blocked' ? 'This credit account is blocked.' : customer.credit.available * 100 < totalCents - cashCents ? 'The unpaid amount exceeds available credit.' : ''
    : cashSettlement === 'stored' ? !customer?.credit ? 'Select a registered customer with an account.' : cashCents <= totalCents ? 'Cash must exceed the sale total to store the excess.' : ''
    : cashError(cash, totalCents);
  const paymentError = payment === 'cash' ? cashFormatError || cashSettlementError || (!cashConfirmed ? 'Confirm physical cash has been received.' : '')
    : payment === 'credit' ? customerId === 'walk-in' || !customer ? 'Select a registered customer for Udhaar.' : !customer.credit ? 'This customer has no credit account.' : customer.credit.status === 'blocked' ? 'This credit account is blocked.' : customer.credit.available < total ? 'The sale exceeds available credit.' : ''
    : 'Electronic payments are not configured. No funds can be collected.';
  const canCheckout = cart.length > 0 && !cartInvalid && !paymentError && (customerId === 'walk-in' || !!customer) && Number.isSafeInteger(totalCents) && !busy && queueReady;
  const selectionError = selectedProduct ? quantityError(quantity, selectedProduct.unit, available(selectedProduct) - (Number(cart.find((item) => item.product.id === selectedProduct.id)?.quantity) || 0)) : '';
  const filteredProducts = productsState.status === 'data' ? productsState.data.filter((product) => `${product.name} ${product.sku} ${product.barcode ?? ''}`.toLowerCase().includes(search.trim().toLowerCase())) : [];
  const matchingCustomers = customersState.status === 'data' ? customersState.data.filter((entry) => entry.id === customerId || `${entry.name} ${entry.phone} ${entry.email ?? ''}`.toLowerCase().includes(customerQuery.trim().toLowerCase())) : [];
  const dailySales = salesState.status === 'data' ? salesState.data : [];
  const myDailySales = dailySales.filter((sale) => sale.cashierId === user?.id);
  const visibleSales = salesScope === 'mine' ? myDailySales : dailySales;
  const myDailyTotal = myDailySales.reduce((sum, sale) => sum + sale.total, 0);
  const isTodaySelected = salesDay === new Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Shanghai', year: 'numeric', month: '2-digit', day: '2-digit' }).format(new Date());
  scaleUnit.current = selectedProduct?.unit.toLowerCase() ?? '';

  useEffect(() => {
    if (!queueKey) return;
    try {
      const stored: unknown = JSON.parse(localStorage.getItem(queueKey) ?? '[]');
      if (!Array.isArray(stored) || stored.some((entry) => !entry?.operation?.payload?.items || !Array.isArray(entry.names) || !['pending', 'rejected'].includes(entry.status))) throw new Error('Invalid queue');
      queueRef.current = stored;
      setQueue(stored);
      setQueueReady(true);
    } catch {
      setOutcome({ intent: 'error', message: 'The saved sale queue could not be read. Checkout is paused to protect pending sales. Keep this browser data and contact your administrator.' });
    }
  }, [queueKey]);

  useEffect(() => {
    setOnline(navigator.onLine);
    const update = () => setOnline(navigator.onLine);
    window.addEventListener('online', update);
    window.addEventListener('offline', update);
    return () => { window.removeEventListener('online', update); window.removeEventListener('offline', update); };
  }, []);

  useEffect(() => () => { void scaleDisconnect.current?.(); }, []);

  const persistQueue = useCallback((next: QueuedSale[]) => {
    // Write before clearing any draft or sending a sale; storage failures must retain it.
    localStorage.setItem(queueKey, JSON.stringify(next));
    queueRef.current = next;
    setQueue(next);
  }, [queueKey]);

  const syncQueue = useCallback(async () => {
    if (requestLock.current || !queueReady || !navigator.onLine) return;
    const pending = queueRef.current.filter((entry) => entry.status === 'pending');
    if (!pending.length) return;
    requestLock.current = true;
    setBusy(true);
    try {
      const results = await api.syncOperations(clientId, pending.slice(0, 100).map((entry) => entry.operation));
      const next = queueRef.current.flatMap((entry) => {
        const result = results.find((row) => row.idempotencyKey === entry.operation.idempotencyKey);
        if (!result) return [entry];
        if (result.status === 'accepted') return [];
        return [{ ...entry, status: 'rejected' as const, error: result.message ?? `Sale rejected (${result.conflictCode}). Review stock and customer credit.` }];
      });
      persistQueue(next);
      const accepted = results.filter((result) => result.status === 'accepted');
      const receipt = accepted.at(-1)?.receipt;
      if (receipt) { setLastReceipt(receipt); setReceiptPreviewOpen(false); }
      setOutcome(results.some((result) => result.status === 'rejected')
        ? { intent: 'warning', message: 'A sale needs review. Rejected sales remain listed below; stock and credit were not allocated for them.' }
        : { intent: 'success', message: `${accepted.length} sale${accepted.length === 1 ? '' : 's'} recorded. ${receipt?.receiptNumber ?? ''}` });
      productsState.reload();
      customersState.reload();
      salesState.reload();
    } catch (error) {
      setOutcome({ intent: 'warning', message: `${error instanceof Error ? error.message : 'Sync failed.'} Saved sales remain on this device. Retry uses the same sale reference to prevent duplicates.` });
    } finally { requestLock.current = false; setBusy(false); }
  }, [queueReady, clientId, persistQueue, productsState.reload, customersState.reload, salesState.reload]);

  useEffect(() => {
    void syncQueue();
    const timer = window.setInterval(() => { void syncQueue(); }, 60000);
    return () => window.clearInterval(timer);
  }, [syncQueue, online]);

  function selectProduct(product: Product) {
    setSelectedProduct(product); setQuantity('1'); setQuantityTouched(false);
  }

  function addProduct(product: Product, value = '1') {
    const inCart = Number(cart.find((item) => item.product.id === product.id)?.quantity) || 0;
    const error = quantityError(value, product.unit, available(product) - inCart);
    if (error) { setOutcome({ intent: 'error', message: error }); setQuantityTouched(true); return; }
    setCart((current) => {
      const existing = current.find((item) => item.product.id === product.id);
      return existing ? current.map((item) => item.product.id === product.id ? { product, quantity: String((Math.round(Number(item.quantity) * 10000) + Math.round(Number(value) * 10000)) / 10000) } : item) : [...current, { product, quantity: value }];
    });
    setCash(''); setCashConfirmed(false); setConfirmClear(false); setOutcome(null); setQuantity('1'); setQuantityTouched(false); setSelectedProduct(null);
    setKeypadTarget('code');
    scannerInput.current?.focus();
  }

  async function lookupProduct() {
    if (!code.trim() || lookupBusy) return;
    setLookupBusy(true);
    try {
      const product = await api.lookupProductByCode(code.trim());
      selectProduct(product);
      if (isWholeUnit(product.unit)) addProduct(product);
      else setOutcome({ intent: 'success', message: `${product.name} selected. Enter the measured quantity, then add to sale.` });
      setCode('');
    } catch (error) { setOutcome({ intent: 'error', message: error instanceof Error ? error.message : 'Product not found.' }); }
    finally { setLookupBusy(false); }
  }

  async function connectCounterScale() {
    try {
      await scaleDisconnect.current?.();
      const port = await connectScale();
      scaleDisconnect.current = readScaleValues(port, (value) => {
        if (scaleUnit.current !== 'kg') return;
        setQuantity(value.toFixed(4)); setQuantityTouched(true); setDeviceMessage(`Scale: ${value.toFixed(4)} kg.`);
      }, (message) => setDeviceMessage(message));
      setDeviceMessage('Scale connected. Select a product sold in kg to use its weight.');
    } catch (error) { setDeviceMessage(error instanceof Error ? error.message : 'Scale unavailable.'); }
  }

  async function handlePrint() {
    if (!lastReceipt) return;
    printReceipt();
  }

  async function checkout(event: FormEvent) {
    event.preventDefault();
    if (requestLock.current || !canCheckout) return;
    const key = crypto.randomUUID();
    const operation: SyncOperation = {
      idempotencyKey: key, type: 'pos-sale', occurredAt: new Date().toISOString(),
      payload: { idempotencyKey: key, customerId, payment, expectedTotal: total.toFixed(2),
        cashReceived: payment === 'cash' ? Number(cash).toFixed(2) : undefined,
        cashAmount: payment === 'cash' && cashSettlement === 'udhaar' ? Number(cash).toFixed(2) : undefined,
        storeExcess: payment === 'cash' && cashSettlement === 'stored',
        reference: payment === 'bank' ? reference.trim() : undefined,
        items: cart.map((item) => ({ productId: item.product.id, quantity: Number(item.quantity) })) }
    };
    try {
      persistQueue([...queueRef.current.filter((entry) => entry.operation.idempotencyKey !== reviewedKey), { operation, names: cart.map((item) => item.product.name), status: 'pending' }]);
    } catch {
      setOutcome({ intent: 'error', message: 'This browser could not save the sale. Your cart is retained. Free browser storage before retrying.' }); return;
    }
    setCart([]); setCash(''); setCashSettlement('change'); setCashConfirmed(false); setReference(''); setConfirmClear(false); setReviewedKey(null);
    setOutcome({ intent: 'warning', message: 'Sale saved on this device, awaiting confirmation. Keep this browser data until it syncs.' });
    await syncQueue();
  }

  function reviewRejected(entry: QueuedSale) {
    if (cart.length) { setOutcome({ intent: 'warning', message: 'Finish or clear the current cart before reviewing another sale.' }); return; }
    if (productsState.status !== 'data') return;
    const restored = entry.operation.payload.items.map((item) => ({ product: productsState.data.find((product) => product.id === item.productId), quantity: String(item.quantity) }));
    if (restored.some((item) => !item.product)) { setOutcome({ intent: 'error', message: 'A product in this sale is no longer available. The rejected sale has been retained for review.' }); return; }
    setReviewedKey(entry.operation.idempotencyKey);
    setCart(restored as CartItem[]); setCustomerId(entry.operation.payload.customerId); setPayment(entry.operation.payload.payment);
    setCashSettlement(entry.operation.payload.storeExcess ? 'stored' : entry.operation.payload.cashAmount ? 'udhaar' : 'change');
    setCash(entry.operation.payload.cashReceived ?? ''); setCashConfirmed(false); setReference('');
    setOutcome({ intent: 'warning', message: 'Review the corrected quantities, customer and payment before submitting this as a new sale.' });
  }

  function refreshProducts() {
    productsState.reload();
    setOutcome({ intent: 'success', message: 'Refreshing products and prices. Review your cart total before checkout.' });
  }

  useEffect(() => {
    if (productsState.status !== 'data') return;
    const catalog = productsState.data;
    setCart((current) => current.map((item) => ({ ...item, product: catalog.find((product) => product.id === item.product.id) ?? { ...item.product, quantity: 0 } })));
    setSelectedProduct((current) => current ? catalog.find((product) => product.id === current.id) ?? null : null);
    setCash(''); setCashConfirmed(false);
  }, [productsState.status === 'data' ? productsState.data : null]);

  function keypad(key: string) {
    if (busy || (keypadTarget === 'cash' && (!cart.length || payment !== 'cash'))) return;
    const value = keypadTarget === 'cash' ? cash : keypadTarget === 'quantity' ? quantity : code;
    if (key === '.' && value.includes('.')) return;
    const next = key === 'CLR' ? '' : key === '⌫' ? value.slice(0, -1) : value + key;
    if (keypadTarget === 'cash') { setCash(next); setCashConfirmed(false); }
    else if (keypadTarget === 'quantity') { setQuantity(next); setQuantityTouched(true); }
    else setCode(next);
  }

  return <main className="page-main admin-main pos-page classic-pos">
    <div className="terminal-status"><span>SALES TERMINAL · {user?.name}</span><span>{online ? '● ONLINE' : '● OFFLINE'} · {myDailySales.length} of your sales {isTodaySelected ? 'today' : `on ${salesDay}`} ({formatMoney(myDailyTotal)}) · {dailySales.length} counter sales · {queue.length} pending on this device</span><a href="/">Exit terminal ↗</a></div>
    {outcome && <MessageBar intent={outcome.intent}>{outcome.message}</MessageBar>}
    <div className="terminal-layout">
      <section className="terminal-invoice" aria-label="Current sale">
        <h1 className="terminal-title">IJAZ &amp; CO SUPERMARKET</h1>
        <form className="terminal-entry" onSubmit={(event) => { event.preventDefault(); void lookupProduct(); }}>
          <label><span>ITEM CODE / BARCODE</span><input ref={scannerInput} value={code} onFocus={() => setKeypadTarget('code')} onChange={(event) => setCode(event.target.value)} autoComplete="off" placeholder="Scan or enter item code" aria-label="Barcode or SKU" /></label>
          <button type="submit" disabled={!code.trim() || lookupBusy || busy}>{lookupBusy ? 'Finding…' : 'Find item'}</button>
        </form>
        {selectedProduct && <form className="terminal-measure" onSubmit={(event) => { event.preventDefault(); addProduct(selectedProduct, quantity); }}><strong>{selectedProduct.name} · {formatMoney(priceOf(selectedProduct))} / {selectedProduct.unit}</strong><Field label={`Quantity (${selectedProduct.unit})`} validationState={quantityTouched && selectionError ? 'error' : 'none'} validationMessage={quantityTouched && selectionError ? selectionError : undefined}><Input value={quantity} onFocus={() => setKeypadTarget('quantity')} onChange={(_, data) => { setQuantity(data.value); setQuantityTouched(true); }} type="number" min={isWholeUnit(selectedProduct.unit) ? '1' : '.0001'} step={isWholeUnit(selectedProduct.unit) ? '1' : '.0001'} /></Field><Button type="submit" disabled={busy || !!selectionError}>Add item</Button>{selectedProduct.unit.toLowerCase() === 'kg' && <Button onClick={() => void connectCounterScale()}>Read scale</Button>}</form>}
        {deviceMessage && <p className="terminal-device-status" role="status">{deviceMessage}</p>}
        <div className="terminal-lines"><table><thead><tr><th>ITEM CODE</th><th>DESCRIPTION</th><th>QTY</th><th>PRICE</th><th>TOTAL</th><th>REMOVE</th></tr></thead><tbody>{cart.map((item) => {
          const error = quantityError(item.quantity, item.product.unit, available(item.product));
          return <tr key={item.product.id}><td>{item.product.sku}</td><td><strong>{item.product.name}</strong><small>{item.product.unit}</small></td><td><Field validationState={error ? 'error' : 'none'} validationMessage={error}><Input aria-label={`Quantity for ${item.product.name} (${item.product.unit})`} type="number" min={isWholeUnit(item.product.unit) ? 1 : .0001} step={isWholeUnit(item.product.unit) ? 1 : .0001} value={item.quantity} disabled={busy} onChange={(_, data) => { setCart((current) => current.map((entry) => entry.product.id === item.product.id ? { ...entry, quantity: data.value } : entry)); setCash(''); setCashConfirmed(false); }} /></Field></td><td>{formatMoney(priceOf(item.product))}</td><td><strong>{formatMoney(lineCents(Number(item.quantity), priceOf(item.product)) / 100)}</strong></td><td><Button appearance="subtle" icon={<DismissRegular />} aria-label={`Remove ${item.product.name}`} disabled={busy} onClick={() => { setCart((current) => current.filter((entry) => entry.product.id !== item.product.id)); setCash(''); setCashConfirmed(false); }} /></td></tr>;
        })}</tbody></table>{!cart.length && <div className="terminal-empty"><BarcodeScannerRegular /><strong>Ready for the next sale</strong><span>Scan a barcode, enter an item code, or open item search.</span></div>}</div>
        <div className="terminal-totals"><div><span>ITEMS</span><strong>{cart.length}</strong></div><div><span>SUB TOTAL</span><strong>{formatMoney(total)}</strong></div><div><span>PAYMENT</span><strong>{formatMoney(payment === 'cash' ? Number(cash) || 0 : 0)}</strong></div><div><span>CHANGE</span><strong>{formatMoney(payment === 'cash' && cashSettlement === 'change' && !cashError(cash, totalCents) ? (Math.round(Number(cash) * 100) - totalCents) / 100 : 0)}</strong></div></div>
        <div className="terminal-customer"><label><span>FIND REGISTERED CUSTOMER</span><input type="search" aria-label="Find registered customer" value={customerQuery} onChange={(event) => setCustomerQuery(event.target.value)} placeholder="Name, phone or email" disabled={busy} /></label><label><span>CUSTOMER</span><select aria-label="Customer" value={customerId} disabled={busy} onChange={(event) => { setCustomerId(event.target.value); setCash(''); setCashConfirmed(false); if (event.target.value === 'walk-in') setPayment('cash'); }}><option value="walk-in">Walk-in customer</option>{matchingCustomers.map((entry) => <option key={entry.id} value={entry.id}>{entry.name} · {entry.phone}{entry.email ? ` · ${entry.email}` : ''}</option>)}</select></label><div><span>PRICE LEVEL</span><strong>{wholesale ? 'Verified wholesale' : 'Retail'}</strong></div><div><span>LAST RECEIPT</span><strong>{lastReceipt?.receiptNumber ?? '—'}</strong></div></div>
        {customerQuery && matchingCustomers.length === 0 && customersState.status === 'data' && <p role="status">No registered customer matches this search.</p>}
        {customersState.status === 'error' && <MessageBar intent="warning">Customer list unavailable. <Button onClick={customersState.reload}>Retry</Button></MessageBar>}
        <div className="terminal-actions"><button onClick={() => { setCatalogOpen((value) => !value); }} className="key-lilac">Item<br />search</button><button onClick={() => scannerInput.current?.focus()} className="key-coral">Barcode<br />entry</button><button disabled={!cart.length || busy} onClick={() => setConfirmClear(true)} className="key-orange" aria-label="Void sale">Void<br />sale</button><button onClick={refreshProducts} disabled={busy} className="key-yellow">Refresh<br />prices</button><button disabled={!lastReceipt} onClick={() => void handlePrint()} className="key-pink">Print last<br />receipt</button><button disabled={busy || !online || !queue.length} onClick={() => void syncQueue()} className="key-lilac">Sync saved<br />sales</button><a href="/" className="key-red">EXIT<br />TERMINAL</a></div>
        {confirmClear && <div className="terminal-confirm" role="alert"><strong>Clear every item from this draft sale?</strong><Button disabled={busy} onClick={() => { setCart([]); setCash(''); setCashConfirmed(false); setConfirmClear(false); }}>Clear draft</Button><Button onClick={() => setConfirmClear(false)}>Keep items</Button></div>}
        {catalogOpen && <section className="terminal-catalog" aria-label="Product selection"><div className="terminal-catalog-heading"><strong>ITEM SEARCH</strong><Button onClick={() => setCatalogOpen(false)}>Close</Button></div><Field label="Search products"><Input value={search} onChange={(_, data) => setSearch(data.value)} placeholder="Product name, SKU or barcode" type="search" /></Field><PageStates state={productsState} emptyTitle="No products available" emptyBody="Add stock in Inventory before selling.">{filteredProducts.length ? <div className="terminal-product-list">{filteredProducts.map((product) => <button key={product.id} disabled={available(product) <= 0 || busy} onClick={() => { selectProduct(product); setCatalogOpen(false); setKeypadTarget('quantity'); }}><span>{product.sku}</span><strong>{product.name}</strong><span>{available(product)} {product.unit}</span><b>{formatMoney(priceOf(product))}</b></button>)}</div> : <p>No matching products.</p>}</PageStates></section>}
      </section>
      <aside className="terminal-controls" aria-label="Payment controls">
        <div className="terminal-display"><span>{keypadTarget === 'cash' ? 'CASH RECEIVED' : keypadTarget === 'quantity' ? 'QUANTITY' : 'ITEM CODE'}</span><output>{(keypadTarget === 'cash' ? cash : keypadTarget === 'quantity' ? quantity : code) || '0'}</output></div>
        <div className="terminal-keypad" aria-label="Numeric keypad">{['7','8','9','4','5','6','1','2','3','.','0','CLR'].map((key) => <button key={key} type="button" disabled={busy} onClick={() => keypad(key)} aria-label={key === 'CLR' ? 'Clear keypad entry' : key}>{key}</button>)}<button className="terminal-payment-key" onClick={() => { setKeypadTarget('cash'); cashInput.current?.focus(); }} disabled={!cart.length || busy}>PAYMENT</button></div>
        <div className="terminal-command-grid"><button className="key-cyan" onClick={() => { setKeypadTarget('code'); scannerInput.current?.focus(); }}>Item code</button><button className="key-green" onClick={() => { setCatalogOpen(true); }}>Item search</button><button className="key-yellow" disabled={!cart.length || busy} onClick={() => { setPayment('cash'); setCashSettlement('change'); setCash(total.toFixed(2)); setCashConfirmed(false); setKeypadTarget('cash'); }}>Exact cash</button><button className="key-red" disabled={!cart.length || busy} onClick={() => setConfirmClear(true)}>Cancel bill</button><button className="key-lilac" disabled={!lastReceipt} onClick={() => void handlePrint()}>Print receipt</button><button className="key-green" onClick={() => document.getElementById('recent-sales-title')?.scrollIntoView({ behavior: 'smooth' })}>Recent sales</button></div>
        <form className="terminal-payment-form" onSubmit={checkout}>
          <Field label="Mode of payment"><select className="pos-native-select" aria-label="Payment method" value={payment} disabled={busy} onChange={(event) => { setPayment(event.target.value as typeof payment); setCashConfirmed(false); }}><option value="cash">Cash</option><option value="credit">Udhaar (customer credit)</option><option value="card" disabled>Electronic payments — unavailable</option></select></Field>
          {payment === 'cash' && <><Field label="Cash received (PKR)" required validationState={cash && (cashFormatError || cashSettlementError) ? 'error' : 'none'} validationMessage={cash ? cashFormatError || cashSettlementError : undefined}><Input ref={cashInput} type="number" min={0} step="0.01" value={cash} placeholder="0.00" disabled={!cart.length || busy} onFocus={() => setKeypadTarget('cash')} onChange={(_, data) => { setCash(data.value); setCashConfirmed(false); }} /></Field><Field label="How to settle the difference"><select className="pos-native-select" aria-label="Cash settlement" value={cashSettlement} disabled={busy} onChange={(event) => { setCashSettlement(event.target.value as typeof cashSettlement); setCashConfirmed(false); }}><option value="change">Return change</option><option value="udhaar">Add unpaid amount to Udhaar</option><option value="stored">Keep excess as customer credit</option></select></Field>{cashSettlement === 'udhaar' && cashCents > 0 && cashCents < totalCents && <p>Udhaar to add: {formatMoney((totalCents - cashCents) / 100)}</p>}{cashSettlement === 'stored' && cashCents > totalCents && <p>Customer funds to store: {formatMoney((cashCents - totalCents) / 100)}</p>}<Checkbox label="Cash physically received" checked={cashConfirmed} disabled={busy || !cart.length} onChange={(_, data) => setCashConfirmed(!!data.checked)} /></>}
          {(payment === 'credit' || (payment === 'cash' && cashSettlement !== 'change')) && customer?.credit && <div className="terminal-credit-summary" aria-label="Customer credit details"><strong>{customer.name}</strong><span>Outstanding debit: {formatMoney(customer.credit.outstanding)}</span><span>Available credit: {formatMoney(customer.credit.available)}</span><span>Stored customer funds: {formatMoney(customer.credit.storedBalance)}</span><span>Net account balance: {formatMoney(customer.credit.netBalance)}</span><span>Credit limit: {formatMoney(customer.credit.limit)}</span><span>Status: {customer.credit.status}{customer.credit.dueDate ? ` · Due ${customer.credit.dueDate}` : ''}</span><small>Account figures are rechecked when the sale is confirmed.</small></div>}
          {payment === 'credit' && paymentError && <p role="alert">{paymentError}</p>}
          {!['cash', 'credit'].includes(payment) && <MessageBar intent="warning">Electronic payments are not configured. Select cash or Udhaar.</MessageBar>}
          {!online && <p>Offline sales stay pending until the server confirms stock, prices and credit.</p>}
          <div className="terminal-payable"><span>TOTAL DUE · PKR</span><strong>{formatMoney(total)}</strong></div>
          <button className="terminal-complete" type="submit" disabled={!canCheckout}>{busy ? 'CONFIRMING…' : online ? 'COMPLETE SALE' : 'SAVE PENDING SALE'}</button>
        </form>
      </aside>
    </div>
    <div className="terminal-support">
        {lastReceipt && <Card className={`pos-receipt-card${receiptPreviewOpen ? ' is-open' : ''}`}><div className="pos-receipt-print"><BrandLogo /><h2>Sale receipt</h2><p>{lastReceipt.receiptNumber}<br />{new Date(lastReceipt.issuedAt).toLocaleString('en-PK')}<br />{lastReceipt.customer}</p><div className="pos-receipt-lines">{lastReceipt.items.map((item, index) => <div key={index}><span>{item.name}<small>{Number(item.quantity)} {item.unit} × {formatMoney(Number(item.unitPrice))}</small></span><strong>{formatMoney(Number(item.lineTotal))}</strong></div>)}</div><div className="pos-receipt-total"><span>Total</span><strong>{formatMoney(Number(lastReceipt.total))}</strong></div><p>Paid now: {formatMoney(Number(lastReceipt.paidAmount ?? (lastReceipt.payment === "cash" ? lastReceipt.total : 0)))}{Number(lastReceipt.udhaarAdded ?? 0) > 0 && <><br />Added to Udhaar: {formatMoney(Number(lastReceipt.udhaarAdded))}</>}{Number(lastReceipt.storedCreditAdded ?? 0) > 0 && <><br />Added to customer funds: {formatMoney(Number(lastReceipt.storedCreditAdded))}</>}</p><p>{lastReceipt.payment === 'credit' ? 'Udhaar · amount due' : lastReceipt.payment === 'bank_transfer' ? 'Paid by bank transfer' : 'Cash received · confirmed by cashier'}{lastReceipt.reference && <><br />Reference: {lastReceipt.reference}</>}</p>{lastReceipt.cashReceived && <div className="pos-receipt-cash"><span>Cash received: {formatMoney(Number(lastReceipt.cashReceived))}</span><span>Change: {formatMoney(Number(lastReceipt.change ?? 0))}</span></div>}<p>Thank you for shopping with Ijaz &amp; Co.</p></div><Button appearance="secondary" icon={<PrintRegular />} onClick={() => void handlePrint()}>Print last receipt</Button></Card>}
    </div>
    {queue.length > 0 && <Card className="pos-queue-card"><div className="pos-catalog-heading"><Text as="h2" size={500} weight="semibold">Saved sales · {queue.filter((entry) => entry.status === 'pending').length} pending</Text><Button icon={<ArrowSyncRegular />} disabled={busy || !online} onClick={() => void syncQueue()}>Sync now</Button></div>{queue.map((entry) => <div key={entry.operation.idempotencyKey} className="pos-queued-sale"><Badge color={entry.status === 'rejected' ? 'danger' : 'warning'} appearance="tint">{entry.status === 'rejected' ? 'Needs review' : 'Pending confirmation'}</Badge><Text>{entry.names.join(', ')}</Text><Text className="table-subtext">{entry.operation.idempotencyKey.slice(0, 8)} · {entry.error ?? 'Saved on this device; final stock allocation is not confirmed.'}</Text>{entry.status === 'rejected' && <Button disabled={busy || cart.length > 0} onClick={() => reviewRejected(entry)}>Edit rejected sale</Button>}</div>)}</Card>}
    <section className="pos-recent-sales" aria-labelledby="recent-sales-title"><div className="pos-catalog-heading"><div><Text as="h2" id="recent-sales-title" size={500} weight="semibold">Recent sales</Text><Text className="table-subtext">Sales for the selected day · {myDailySales.length} yours, {dailySales.length} total</Text></div><label className="recent-sales-date">Date <input type="date" value={salesDay} onChange={(event) => setSalesDay(event.target.value)} /></label><label className="recent-sales-date">Cashier <select aria-label="Filter sales by cashier" value={salesScope} onChange={(event) => setSalesScope(event.target.value as 'all' | 'mine')}><option value="all">All cashiers</option><option value="mine">My sales</option></select></label><Button appearance="subtle" icon={<ArrowSyncRegular />} onClick={salesState.reload}>Refresh sales</Button></div><Card className="table-card"><PageStates state={salesState} emptyTitle="No recorded sales" emptyBody="Completed sales will appear here.">{salesState.status === 'data' && <div className="table-scroll"><Table aria-label="Recent sales"><TableHeader><TableRow><TableHeaderCell>Receipt</TableHeaderCell><TableHeaderCell>Customer</TableHeaderCell><TableHeaderCell>Cashier</TableHeaderCell><TableHeaderCell>Total</TableHeaderCell><TableHeaderCell>Status</TableHeaderCell></TableRow></TableHeader><TableBody>{visibleSales.map((sale) => <TableRow key={sale.receipt}><TableCell>{sale.receipt}{sale.receiptData && <Button appearance="subtle" onClick={() => { setLastReceipt(sale.receiptData!); setReceiptPreviewOpen(true); }}>View receipt</Button>}</TableCell><TableCell>{sale.customer}</TableCell><TableCell>{sale.cashierName ?? 'Former staff member'}</TableCell><TableCell>{formatMoney(sale.total)}</TableCell><TableCell><span className={`pos-sale-status ${sale.paymentMethod === 'cash' && sale.status === 'Paid' ? 'pos-sale-status--cash' : (sale.paymentMethod === 'credit' || sale.status === 'Udhaar') && sale.creditAvailableAfter != null ? sale.creditAvailableAfter > 0 ? 'pos-sale-status--credit' : 'pos-sale-status--exhausted' : 'pos-sale-status--other'}`}>{sale.paymentMethod === 'cash' && sale.status === 'Paid' ? 'Cash paid' : (sale.paymentMethod === 'credit' || sale.status === 'Udhaar') && sale.creditAvailableAfter != null ? sale.creditAvailableAfter > 0 ? `Udhaar · ${formatMoney(sale.creditAvailableAfter)} left` : 'Udhaar · limit reached' : sale.status}</span></TableCell></TableRow>)}</TableBody></Table>{visibleSales.length === 0 && <p>No sales match this cashier filter.</p>}</div>}</PageStates></Card></section>
  </main>;
}
