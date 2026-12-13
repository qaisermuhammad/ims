import {test,expect,openTerminal} from '../fixtures/terminal';
test('@security @blackbox sessions are HttpOnly and unsafe requests reject missing CSRF',async({page,browserName})=>{
 await openTerminal(page);
 const cookies=await page.context().cookies();
 const session=cookies.find(c=>c.name==='sessionid');expect(session?.httpOnly).toBe(true);// Windows WebKit does not round-trip SameSite on imported cookies.
 // Raw Set-Cookie attributes are checked during global authentication setup.
 if(browserName !== 'webkit') expect(session?.sameSite).toBe('Strict');
 expect(await page.evaluate(()=>document.cookie)).not.toContain('sessionid=');
 const response=await page.request.post('/api/sync/operations',{data:{clientId:'probe',operations:[]}});
 expect(response.status()).toBe(403);
 const products=await page.request.get('/api/products');
 expect(products.headers()['x-content-type-options']).toBe('nosniff');
 expect(products.headers()['cache-control']).toContain('no-store');
});
