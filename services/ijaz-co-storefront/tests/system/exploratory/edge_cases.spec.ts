import {test,expect,openTerminal,scan} from '../fixtures/terminal';
test('@exploratory @regression @blackbox unknown codes and fractional packs retain a recoverable draft',async({page})=>{
 await openTerminal(page);await scan(page,'DOES-NOT-EXIST');
 await expect(page.getByText('No active product matches that code',{exact:true})).toBeVisible();
 await expect(page.getByText('Ready for the next sale')).toBeVisible();
 await scan(page,'TEST-PACK');
 const quantity=page.getByRole('spinbutton',{name:/Quantity for TEST-PACK/});
 await quantity.fill('1.5');await quantity.blur();
 await page.getByRole('button',{name:'Exact cash'}).click();await page.getByRole('checkbox').check();
 await expect(page.getByRole('button',{name:'COMPLETE SALE'})).toBeDisabled();
 await quantity.fill('2');await page.getByRole('button',{name:'Exact cash'}).click();await page.getByRole('checkbox').check();
 await expect(page.getByRole('button',{name:'COMPLETE SALE'})).toBeEnabled();
});
