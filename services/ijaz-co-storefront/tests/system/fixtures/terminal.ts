import { test as base, expect, type Page } from '@playwright/test';
import { readFile } from 'node:fs/promises';
import { resolve } from 'node:path';
export const password='Isolated-test-only-938!';
export const test=base;
export { expect };
export async function authenticate(page:Page, role:'owner'|'customer'='owner') {
  const state=JSON.parse(await readFile(resolve(`../../reports/testing/auth/${role}.json`),'utf8'));
  await page.context().addCookies(state.cookies);
}
export async function openTerminal(page:Page) {
  await authenticate(page);
  await page.goto('/admin/pos');
  await expect(page.getByRole('heading',{name:'IJAZ & CO SUPERMARKET'})).toBeVisible();
}
export async function scan(page:Page, code:string) {
  await page.getByRole('textbox',{name:'Barcode or SKU'}).fill(code);
  await page.getByRole('textbox',{name:'Barcode or SKU'}).press('Enter');
}
