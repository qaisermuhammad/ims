import { test, expect, openTerminal, scan, authenticate, password } from '../fixtures/terminal';
test('@security @blackbox UAT-04: customer accounts cannot enter staff POS or call the sales API',async ({page})=>{
 await authenticate(page,'customer');
 await page.goto('/admin/pos');
 await expect(page).toHaveURL('http://127.0.0.1:18766/');
 const response=await page.request.get('/api/pos/sales/recent'); expect(response.status()).toBe(403);
});