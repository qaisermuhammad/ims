'use client';

import { useCallback, useState, type FormEvent } from 'react';
import { Badge, Button, Card, Field, Input, MessageBar, Textarea, Text,
  Table, TableBody, TableCell, TableHeader, TableHeaderCell, TableRow } from '@fluentui/react-components';
import { api } from '@/api';
import { isWholeUnit } from '@/features/pos/saleMath';
import type { InventoryItem } from '@/api/types';
import { useApiData } from '@/hooks/useApiData';
import { PageStates } from '@/components/PageStates';

const emptyProduct = { name: '', sku: '', barcode: '', description: '', imageUrl: '', unit: 'kg',
  retailPrice: '', wholesalePrice: '', initialQuantity: '0', reorderPoint: '0' };

export default function InventoryPage() {
  const [query, setQuery] = useState('');
  const load = useCallback(() => api.listInventory(query), [query]);
  const state = useApiData(load, (items: InventoryItem[]) => !items.length);
  const [form, setForm] = useState(emptyProduct);
  const [showForm, setShowForm] = useState(false);
  const [editingId, setEditingId] = useState('');
  const [expectedQuantity, setExpectedQuantity] = useState(0);
  const [reason, setReason] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [deleting, setDeleting] = useState<InventoryItem | null>(null);
  const change = (key: keyof typeof form, value: string) => setForm((current) => ({ ...current, [key]: value }));

  function startCreate() {
    setEditingId(''); setForm(emptyProduct); setReason(''); setError(''); setNotice(''); setShowForm(true);
  }

  async function edit(item: InventoryItem) {
    setError(''); setBusy(true);
    try {
      const product = await api.getProduct(item.productId);
      setEditingId(product.id); setExpectedQuantity(product.quantity); setReason('');
      setForm({ name: product.name, sku: product.sku, barcode: product.barcode || '',
        description: product.description, imageUrl: product.image.startsWith('https://') ? product.image : '',
        unit: product.unit, retailPrice: String(product.retailPrice), wholesalePrice: String(product.wholesalePrice),
        initialQuantity: String(product.quantity), reorderPoint: String(item.reorderPoint) });
      setShowForm(true); window.scrollTo({ top: 0, behavior: 'smooth' });
    } catch (error) { setError(error instanceof Error ? error.message : 'Could not load product.'); }
    finally { setBusy(false); }
  }

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy) return;
    if (form.imageUrl && !form.imageUrl.startsWith('https://')) { setError('Product photos must use HTTPS.'); return; }
    if (!form.name.trim() || !form.sku.trim() || !form.unit.trim()) { setError('Name, SKU and unit cannot be blank.'); return; }
    if (isWholeUnit(form.unit) && !Number.isInteger(Number(form.initialQuantity))) { setError('Packaged products require whole quantities.'); return; }
    setBusy(true); setError(''); setNotice('');
    const details = { ...form, retailPrice: Number(form.retailPrice), wholesalePrice: Number(form.wholesalePrice),
      initialQuantity: Number(form.initialQuantity), reorderPoint: Number(form.reorderPoint) };
    try {
      if (editingId) {
        const { unit: _unit, initialQuantity, ...changes } = details;
        await api.updateProduct(editingId, { ...changes, ...(initialQuantity !== expectedQuantity ? { quantity: initialQuantity, expectedQuantity, reason } : {}) });
      } else await api.createProduct(details);
      setShowForm(false); setNotice('Product saved.'); await state.reload();
    } catch (error) { setError(error instanceof Error ? error.message : 'Could not save product.'); }
    finally { setBusy(false); }
  }

  async function remove() {
    if (!deleting) return;
    setBusy(true); setError('');
    try {
      await api.deleteProduct(deleting.productId); setDeleting(null); setNotice('Product removed from the catalog.');
      setShowForm(false); await state.reload();
    } catch (error) { setError(error instanceof Error ? error.message : 'Could not delete product.'); }
    finally { setBusy(false); }
  }

  return <main className="page-main admin-main">
    <div className="page-title-row"><div><Text className="breadcrumb">Trade desk / Stock control</Text>
      <Text as="h1" size={700} weight="semibold">Products &amp; inventory</Text>
      <Text className="section-hint">Manage product details, pictures, prices and stock.</Text></div>
      <Button appearance="primary" onClick={startCreate} disabled={busy}>Add product</Button></div>
    {error && <MessageBar intent="error">{error}</MessageBar>}
    {notice && <MessageBar intent="success">{notice}</MessageBar>}
    {showForm && <Card className="adjustment-card">
      <Text as="h2" size={500} weight="semibold">{editingId ? 'Edit product' : 'Add product'}</Text>
      <form className="adjustment-form" onSubmit={save}>
        <Field label="Product name" required><Input value={form.name} onChange={(e) => change('name', e.target.value)} required maxLength={200} /></Field>
        <Field label="SKU" required><Input value={form.sku} onChange={(e) => change('sku', e.target.value)} required maxLength={64} /></Field>
        <Field label="Barcode"><Input value={form.barcode} onChange={(e) => change('barcode', e.target.value)} maxLength={64} /></Field>
        <Field label="Unit" required hint={editingId ? 'Units stay fixed to preserve transaction history.' : 'e.g. kg, pack, bottle'}><Input value={form.unit} disabled={Boolean(editingId)} onChange={(e) => change('unit', e.target.value)} required maxLength={32} /></Field>
        <Field label="Retail price (PKR)" required><Input type="number" min="0.01" step="0.01" value={form.retailPrice} onChange={(e) => change('retailPrice', e.target.value)} required /></Field>
        <Field label="Wholesale price (PKR)" required><Input type="number" min="0.01" step="0.01" value={form.wholesalePrice} onChange={(e) => change('wholesalePrice', e.target.value)} required /></Field>
        <Field label={editingId ? 'Available quantity' : 'Opening quantity'} required><Input type="number" min="0" step={isWholeUnit(form.unit) ? "1" : "0.0001"} value={form.initialQuantity} onChange={(e) => change('initialQuantity', e.target.value)} required /></Field>
        <Field label="Reorder point" required><Input type="number" min="0" step="0.0001" value={form.reorderPoint} onChange={(e) => change('reorderPoint', e.target.value)} required /></Field>
        <Field className="adjustment-form-wide" label="Description"><Textarea value={form.description} onChange={(e) => change('description', e.target.value)} maxLength={4000} /></Field>
        <Field className="adjustment-form-wide" label="Product photo URL" hint="An HTTPS link to your product photo. Leave blank for a category illustration."><Input type="url" value={form.imageUrl} onChange={(e) => change('imageUrl', e.target.value)} placeholder="https://â€¦" maxLength={1000} /></Field>
        {form.imageUrl.startsWith("https://") && <img className="product-photo-preview" referrerPolicy="no-referrer" src={form.imageUrl} alt="Product photo preview" onError={(event) => { event.currentTarget.onerror = null; event.currentTarget.src = "/product-images/product.svg"; }} />}
        {editingId && Number(form.initialQuantity) !== expectedQuantity && <Field className="adjustment-form-wide" label="Stock correction reason" required><Input value={reason} onChange={(e) => setReason(e.target.value)} required maxLength={500} placeholder="e.g. Physical stock count" /></Field>}
        <div className="adjustment-actions"><Button type="button" disabled={busy} onClick={() => setShowForm(false)}>Cancel</Button>
          <Button type="submit" appearance="primary" disabled={busy}>{busy ? 'Savingâ€¦' : 'Save product'}</Button></div>
      </form>
    </Card>}
    {deleting && <Card className="adjustment-card" role="alertdialog" aria-label="Delete product">
      <Text weight="semibold">Delete {deleting.name}?</Text>
      <Text>This removes the product from the catalog. Existing sales and stock history are retained.</Text>
      <div className="page-actions"><Button disabled={busy} onClick={() => setDeleting(null)}>Cancel</Button>
        <Button disabled={busy} appearance="primary" onClick={() => void remove()}>Delete product</Button></div>
    </Card>}
    <section><div className="section-heading"><Text as="h2" size={500} weight="semibold">Stock on hand</Text>
      <label className="catalog-search"><span className="sr-only">Search products</span><input type="search" value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Search name, SKU or barcode" /></label></div>
      <Card className="table-card"><PageStates state={state} emptyTitle="No products found" emptyBody="Add a product or change your search." emptyAction={<Button onClick={startCreate}>Add product</Button>}>
        {state.status === 'data' && <div className="table-scroll"><Table aria-label="Products and stock">
          <TableHeader><TableRow>{['SKU', 'Product', 'Available', 'Reorder point', 'Status', 'Actions'].map((label) => <TableHeaderCell key={label}>{label}</TableHeaderCell>)}</TableRow></TableHeader>
          <TableBody>{state.data.map((item) => <TableRow key={item.productId}>
            <TableCell>{item.sku}</TableCell><TableCell><div className="inventory-product"><img className="inventory-thumbnail" src={item.image} alt="" loading="lazy" onError={(event) => { event.currentTarget.onerror = null; event.currentTarget.src = "/product-images/product.svg"; }} /><div>{item.name}<span className="table-subtext">{item.description}</span></div></div></TableCell>
            <TableCell>{item.onHand.toFixed(4)} {item.unit}</TableCell><TableCell>{item.reorderPoint} {item.unit}</TableCell>
            <TableCell><Badge appearance="tint" color={item.onHand <= item.reorderPoint ? 'warning' : 'success'}>{item.onHand <= 0 ? 'Out of stock' : item.onHand <= item.reorderPoint ? 'Reorder' : 'In stock'}</Badge></TableCell>
            <TableCell><div className="page-actions"><Button size="small" disabled={busy} onClick={() => void edit(item)}>Edit</Button><Button size="small" appearance="subtle" disabled={busy} onClick={() => setDeleting(item)}>Delete</Button></div></TableCell>
          </TableRow>)}</TableBody>
        </Table></div>}
      </PageStates></Card>
    </section>
  </main>;
}
