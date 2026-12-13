// @vitest-environment jsdom
import React from 'react';
import { render, screen, waitFor, cleanup } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, afterEach, describe, it, expect, vi } from 'vitest';
const mocks = vi.hoisted(() => ({
  call: 0, reload: vi.fn(), lookup: vi.fn(), sync: vi.fn(),
  products: [{ id:'pack', name:'Test pack', sku:'TEST-PACK', unit:'pack', retailPrice:10, wholesalePrice:8, quantity:5, stockStatus:'In stock', description:'', category:'Test', image:'/product-images/product.svg' }]
}));
vi.mock('@/components/AuthProvider', () => ({ useAuth: () => ({user:{id:'test-user', name:'Test cashier', role:'Cashier'}}) }));
vi.mock('@/hooks/useApiData', () => ({ useApiData: () => (++mocks.call % 3 === 1 ? {status:'data',data:mocks.products,reload:mocks.reload} : {status:'empty',reload:mocks.reload}) }));
vi.mock('@/api', () => ({api:{lookupProductByCode:mocks.lookup, syncOperations:mocks.sync}}));
import PosPage from '../../src/app/admin/pos/page';
beforeEach(() => { vi.stubGlobal("ResizeObserver", class { observe() {} unobserve() {} disconnect() {} }); mocks.call=0; vi.clearAllMocks(); localStorage.clear(); mocks.lookup.mockResolvedValue(mocks.products[0]); mocks.sync.mockResolvedValue([]); });
afterEach(() => { cleanup(); vi.unstubAllGlobals(); });
async function addPack(user: ReturnType<typeof userEvent.setup>) {
  await user.type(screen.getByRole('textbox',{name:'Barcode or SKU'}),'TEST-PACK{Enter}');
  await screen.findByRole('spinbutton',{name:'Quantity for Test pack (pack)'});
}
describe('POS component integration', () => {
 it('scans stock, validates tender and resets cash confirmation when the amount changes', async () => {
  const user=userEvent.setup(); render(React.createElement(PosPage)); await addPack(user);
  const submit=screen.getByRole('button',{name:'COMPLETE SALE'});
  expect((submit as HTMLButtonElement).disabled).toBe(true);
  await user.click(screen.getByRole('button',{name:'Exact cash'}));
  await user.click(screen.getByRole('checkbox',{name:'Cash physically received'}));
  expect((submit as HTMLButtonElement).disabled).toBe(false);
  await user.type(screen.getByRole('spinbutton',{name:/Cash received/}),'0');
  expect((submit as HTMLButtonElement).disabled).toBe(true);
  expect((screen.getByRole('checkbox') as HTMLInputElement).checked).toBe(false);
 });
 it('keeps an overstock edit visible and blocks checkout', async () => {
  const user=userEvent.setup(); render(React.createElement(PosPage)); await addPack(user);
  const qty=screen.getByRole('spinbutton',{name:'Quantity for Test pack (pack)'});
  await user.clear(qty); await user.type(qty,'6');
  await user.click(screen.getByRole('button',{name:'Exact cash'}));
  await user.click(screen.getByRole('checkbox'));
  expect((screen.getByRole('button',{name:'COMPLETE SALE'}) as HTMLButtonElement).disabled).toBe(true);
  expect(mocks.sync).not.toHaveBeenCalled();
 });
 it('requires explicit confirmation to void a draft', async () => {
  const user=userEvent.setup(); render(React.createElement(PosPage)); await addPack(user);
  await user.click(screen.getByRole('button',{name:/Void sale/}));
  expect(screen.getByRole('spinbutton',{name:/Quantity for/})).toBeTruthy();
  await user.click(screen.getByRole('button',{name:'Keep items'}));
  expect(screen.queryByRole('button',{name:'Clear draft'})).toBeNull();
  await user.click(screen.getByRole('button',{name:/Void sale/}));
  await user.click(screen.getByRole('button',{name:'Clear draft'}));
  expect(screen.queryByRole('spinbutton',{name:/Quantity for/})).toBeNull();
 });
 it('fails closed on corrupt saved sales without destroying the queue', async () => {
  localStorage.setItem('ijaz-pos-queue:test-user','broken');
  const user=userEvent.setup(); render(React.createElement(PosPage)); await addPack(user);
  await user.click(screen.getByRole('button',{name:'Exact cash'})); await user.click(screen.getByRole('checkbox'));
  expect((screen.getByRole('button',{name:'COMPLETE SALE'}) as HTMLButtonElement).disabled).toBe(true);
  expect(localStorage.getItem('ijaz-pos-queue:test-user')).toBe('broken');
 });
 it('persists before submitting and keeps a stable retry key after a network failure', async () => {
  mocks.sync.mockRejectedValue(new Error('Network down'));
  const user=userEvent.setup(); render(React.createElement(PosPage)); await addPack(user);
  await user.click(screen.getByRole('button',{name:'Exact cash'})); await user.click(screen.getByRole('checkbox'));
  await user.click(screen.getByRole('button',{name:'COMPLETE SALE'}));
  await waitFor(() => expect(mocks.sync).toHaveBeenCalledTimes(1));
  const saved=JSON.parse(localStorage.getItem('ijaz-pos-queue:test-user')!);
  expect(saved).toHaveLength(1);
  const key=saved[0].operation.idempotencyKey;
  await screen.findByText(/Network down/);
  await user.click(screen.getByRole('button',{name:'Sync now'}));
  await waitFor(() => expect(mocks.sync).toHaveBeenCalledTimes(2));
  expect(mocks.sync.mock.calls[1][1][0].idempotencyKey).toBe(key);
 });
});
