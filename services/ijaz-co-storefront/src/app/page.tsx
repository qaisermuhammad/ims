'use client';

import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { useCallback, useState } from 'react';
import { motion, useReducedMotion } from 'framer-motion';
import {
  ArrowRightRegular, CheckmarkCircleRegular, CartRegular, ClockRegular, AddRegular,
  BoxRegular, ArrowSyncRegular, SearchRegular
} from '@fluentui/react-icons';
import { Badge, Button, Card, CardFooter, CardHeader, CardPreview, Text } from '@fluentui/react-components';
import { api } from '@/api';
import type { Product } from '@/api/types';
import { useAuth } from '@/components/AuthProvider';
import { useApiData } from '@/hooks/useApiData';
import { PageStates } from '@/components/PageStates';

const money = (amount: number) => `PKR ${amount.toLocaleString('en-PK')}`;

export default function StorefrontPage() {
  const router = useRouter();
  const [query, setQuery] = useState('');
  const [cart, setCart] = useState<string[]>([]);
  const [notice, setNotice] = useState('');
  const { user } = useAuth();
  const reduceMotion = useReducedMotion();
  const loadProducts = useCallback(() => api.listProducts(query), [query]);
  const state = useApiData(loadProducts, (items: Product[]) => items.length === 0);

  function addToOrder(product: Product) {
    if (cart.filter((id) => id === product.id).length + 1 > product.quantity) {
      setNotice('The requested quantity exceeds available stock.');
      return;
    }
    setCart((current) => [...current, product.id]);
    setNotice(`${product.name} added to your order.`);
    window.setTimeout(() => setNotice(''), 2600);
  }

  return <main className="page-main storefront-main">
    <section aria-labelledby="welcome-title">
    <Card appearance="filled-alternative" className="hero-card">
      <svg className="hero-mesh" aria-hidden="true" viewBox="0 0 800 400" preserveAspectRatio="none">
        <defs>
          <radialGradient id="hero-accent" cx="0%" cy="0%" r="80%"><stop offset="0%" stopColor="var(--brand-accent)" stopOpacity=".55" /><stop offset="100%" stopColor="var(--brand-accent)" stopOpacity="0" /></radialGradient>
          <radialGradient id="hero-primary" cx="100%" cy="100%" r="80%"><stop offset="0%" stopColor="var(--brand-primary)" stopOpacity=".55" /><stop offset="100%" stopColor="var(--brand-primary)" stopOpacity="0" /></radialGradient>
        </defs>
        <rect width="800" height="400" fill="url(#hero-accent)" /><rect width="800" height="400" fill="url(#hero-primary)" />
      </svg>
      <div className="hero-content">
        <Text className="eyebrow"><span className="eyebrow-dot" /> PAKISTAN TRADE DESK</Text>
        <Text as="h1" size={900} weight="semibold" className="hero-title" id="welcome-title">Your daily essentials, at a glance.</Text>
        <Text className="hero-subtitle">Compare retail and verified wholesale rates, then build your next customer order with confidence.</Text>
        {user?.role === 'Owner' || user?.role === 'Cashier' ? <div className="hero-actions">
          <Button onClick={() => router.push('/admin/pos')} appearance="primary" icon={<CartRegular />} iconPosition="after">Open POS</Button>
          {user.role === 'Owner' && <Button onClick={() => router.push('/admin/inventory')} appearance="subtle" className="hero-secondary" icon={<BoxRegular />}>Manage inventory</Button>}
        </div> : null}
      </div>
      <div className="hero-stamp"><CheckmarkCircleRegular /><span><strong>Verified wholesale</strong><small>Rates for approved trade accounts</small></span></div>
    </Card>
    </section>

    <Card className="price-index-card">
      <div className="price-index-copy">
        <span className="price-index-icon"><ArrowSyncRegular /></span>
        <span><Text weight="semibold">Wholesale price index</Text><Text size={200}>Last verified rates are shown on products below.</Text></span>
      </div>
      <Badge appearance="tint" color="success" icon={<CheckmarkCircleRegular />}>Rates verified today</Badge>
    </Card>

    <section className="catalog-section" aria-labelledby="essentials-title">
      <div className="section-heading">
        <div className="section-heading-title"><span className="section-icon"><BoxRegular /></span><div>
          <Text as="h2" size={600} weight="semibold" id="essentials-title">Everyday essentials</Text>
          <Text className="section-hint">Staples available for retail or verified wholesale</Text>
        </div></div>
        <label className="catalog-search catalog-search--products"><SearchRegular aria-hidden="true" />
          <span className="sr-only">Filter products</span>
          <input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Search products, SKU or barcode" type="search" />
        </label>
      </div>
      <PageStates state={state} emptyTitle="No essentials found" emptyBody="Try a different search, or clear the filter to browse the full catalog." emptyAction={<Button appearance="primary" icon={<SearchRegular />} onClick={() => setQuery('')}>Clear search</Button>}>
        <div className="product-grid">
          {state.status === 'data' && state.data.map((product) => <motion.div key={product.id} className="product-motion" whileHover={reduceMotion ? undefined : { y: -2 }} transition={{ duration: 0.18 }}>
            <Card className="product-card">
              <CardPreview className="product-image-wrap"><img className="product-image" src={product.image} alt={product.name} loading="lazy" onError={(event) => { event.currentTarget.onerror = null; event.currentTarget.src = "/product-images/product.svg"; }} width={640} height={420} sizes="(max-width: 700px) 90vw, (max-width: 1100px) 45vw, 30vw" /></CardPreview>
              <div className="product-meta"><Badge appearance="tint" color={product.stockStatus === 'In stock' ? 'success' : 'warning'} icon={product.stockStatus === 'In stock' ? <CheckmarkCircleRegular /> : <BoxRegular />}>{product.stockStatus}</Badge><Text size={200}>{product.category}</Text></div>
              <CardHeader header={<Text as="h3" weight="semibold">{product.name}</Text>} description={<Text>{product.description}</Text>} />
              <div className="price-table">
                <span>Retail</span><strong>{money(product.retailPrice)}</strong>
                <span>Verified wholesale</span><strong className="wholesale-price">{money(product.wholesalePrice)}</strong>
              </div>
              <Text className="product-availability">{product.quantity} {product.unit} available</Text><CardFooter><Button appearance="secondary" icon={<AddRegular />} onClick={() => addToOrder(product)} disabled={product.quantity < 1} aria-label={`Add ${product.name} to a customer order`}>Add to order</Button></CardFooter>
            </Card>
          </motion.div>)}
        </div>
      </PageStates>
    </section>
    <div className="catalog-bottom">
      <Text size={300} className="muted-copy"><ClockRegular /> Prices in PKR · Wholesale access verified</Text>
      {user && ['Owner', 'Cashier'].includes(user.role) ? <>
        <Button appearance="subtle" icon={<CartRegular />} onClick={() => { if (cart.length) setNotice(`${cart.length} item${cart.length === 1 ? '' : 's'} ready for your customer order.`); }}>
          Order list {cart.length ? `(${cart.length})` : ''}
        </Button>
        <Link href="/admin/pos" className="text-link">Go to counter sales <ArrowRightRegular /></Link>
      </> : null}
      {user?.role === 'Procurement' && <Link href="/admin/suppliers" className="text-link">Manage suppliers <ArrowRightRegular /></Link>}
      {user?.role === 'Accountant' && <>
        <Link href="/admin/credit" className="text-link">Open credit accounts <ArrowRightRegular /></Link>
        <Link href="/admin/suppliers" className="text-link">Open supplier accounts <ArrowRightRegular /></Link>
      </>}
      {user?.role === 'Inventory' && <Link href="/admin/inventory" className="text-link">Manage inventory <ArrowRightRegular /></Link>}
    </div>
    {notice && <div role="status" className="toast-message"><CheckmarkCircleRegular />{notice}<button type="button" onClick={() => setNotice('')} aria-label="Dismiss notification">×</button></div>}
  </main>;
}
