import {test,expect,authenticate} from '../fixtures/terminal';
test('@smoke @blackbox all owner workspaces load without unhandled script errors',async ({page})=>{
 test.setTimeout(120000);
 const errors:string[]=[];page.on('pageerror',error=>errors.push(error.message));
 page.on('response',response=>{if(response.status()>=500)errors.push(`${response.status()} ${response.url()}`);});
 await authenticate(page);
 for(const route of ['/','/admin/dashboard','/admin/pos','/admin/inventory','/admin/suppliers','/admin/credit','/admin/users','/admin/users/create','/account/security']) {
  const response=await page.goto(route);expect(response?.status(),route).toBe(200);
  await expect(page.locator('main')).toBeVisible();
  await expect(page.getByText('Opening your workspace')).toHaveCount(0);
 }
 expect(errors).toEqual([]);
});
