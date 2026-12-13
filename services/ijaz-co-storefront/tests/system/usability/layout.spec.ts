import { test, expect, openTerminal, scan, authenticate, password } from '../fixtures/terminal';
test('@compatibility @usability @blackbox UAT-06: terminal fits desktop and mobile without document overflow',async ({page},testInfo)=>{
 await openTerminal(page);
 for(const viewport of [{width:1440,height:1000},{width:390,height:844}]) {
  await page.setViewportSize(viewport);
  const overflow=await page.evaluate(()=>({width:window.innerWidth,scroll:document.documentElement.scrollWidth,offenders:[...document.querySelectorAll('main *')].filter(el=>el.getBoundingClientRect().right>window.innerWidth).map(el=>el.className).slice(0,15)}));
  expect(overflow.scroll,JSON.stringify(overflow)).toBeLessThanOrEqual(overflow.width);
  await page.screenshot({path:testInfo.outputPath(`terminal-${viewport.width}.png`),fullPage:true});
 }
});
