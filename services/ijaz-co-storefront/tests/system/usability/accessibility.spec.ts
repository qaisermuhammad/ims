import { writeFile } from 'node:fs/promises';
import AxeBuilder from '@axe-core/playwright';
import {test,expect,openTerminal,scan} from '../fixtures/terminal';
test('@usability @blackbox terminal has no serious or critical WCAG A/AA violations',async({page},info)=>{
 await openTerminal(page);await scan(page,'TEST-PACK');
 await expect(page.getByRole('heading',{name:'Recent sales'})).toHaveCSS('color','rgb(19, 34, 56)');
 await expect(page.getByText('Sales for the selected day')).toHaveCSS('color','rgb(51, 65, 85)');
 await expect(page.getByText('Printer & scale')).toHaveCount(0);
 await expect(page.locator('.pos-recent-sales .table-card')).toHaveCSS('background-color','rgb(255, 255, 255)');
 const result=await new AxeBuilder({page}).include('main').withTags(['wcag2a','wcag2aa','wcag21aa']).analyze();
 await writeFile(info.outputPath('accessibility.json'),JSON.stringify(result,null,2));
 await info.attach('accessibility.json',{path:info.outputPath('accessibility.json'),contentType:'application/json'});
 expect(result.violations.filter(v=>['serious','critical'].includes(v.impact??''))).toEqual([]);
});
test('@usability @blackbox scanner and payment controls support keyboard use',async({page})=>{
 await openTerminal(page);
 const scanner=page.getByRole('textbox',{name:'Barcode or SKU'});
 await scanner.focus();await expect(scanner).toBeFocused();await page.keyboard.press('Tab');await page.keyboard.press('Shift+Tab');await expect(scanner).toBeFocused();
 await scanner.fill('TEST-PACK');await scanner.press('Enter');
 await expect(page.getByRole('spinbutton',{name:/Quantity for TEST-PACK/})).toHaveValue('1');
 await expect(scanner).toBeFocused();
 const exact=page.getByRole('button',{name:'Exact cash'});await exact.focus();await page.keyboard.press('Enter');
 await expect(page.getByRole('spinbutton',{name:'Cash received (PKR)'})).toHaveValue('10.00');
});
