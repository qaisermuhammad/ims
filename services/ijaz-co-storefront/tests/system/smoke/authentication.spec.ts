import { test, expect, password } from '../fixtures/terminal';
test('@smoke @blackbox UAT-01: signs in through the real browser and restores the session',async ({page})=>{
 await page.goto('/login');
 await page.getByRole('textbox',{name:'Email address'}).fill('cashier@example.test');
 await page.getByRole('textbox',{name:'Password',exact:true}).fill(password);
 await page.getByRole('button',{name:'Sign in',exact:true}).click();
 await expect(page).toHaveURL('http://127.0.0.1:18766/');
 await page.goto('/admin/pos'); await page.reload();
 await expect(page.getByRole('heading',{name:'IJAZ & CO SUPERMARKET'})).toBeVisible();
});