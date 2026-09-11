const { chromium } = require('../../products/chat/web/node_modules/playwright');
const assert = require('node:assert/strict');
const path = require('node:path');
const fs = require('node:fs');
const { pathToFileURL } = require('node:url');
(async () => {
  const browser = await chromium.launch({headless:true});
  const out=path.join(__dirname,'ui-2026-09-11');
  const page=await browser.newPage({viewport:{width:1440,height:1100}});
  const errors=[]; page.on('pageerror', e=>errors.push(e.message));
  const checks=[];
  try {
    await page.goto(pathToFileURL(path.join(out,'design-direction.html')).href);
    for(const width of [1440,390,320]) {
      await page.setViewportSize({width,height:width===1440?1100:844});
      for(const name of ['home','chat','plan']) {
        await page.locator(`#tab-${name}`).click();
        assert.equal(await page.locator(`#${name}`).isVisible(),true);
        const measured=await page.evaluate(()=>({viewport:innerWidth,document:document.documentElement.scrollWidth}));
        assert.ok(measured.document<=width,`${name}: horizontal overflow at ${width}`);
        checks.push({view:name,width,overflow:false});
        if(width!==320 && name!=='plan') await page.screenshot({path:path.join(out,`concept-${name}-${width}.jpg`),quality:80});
      }
    }
    await page.locator('#tab-chat').click();
    await page.locator('.chat-locations button').filter({hasText:'सोलापुर'}).click();
    assert.match(await page.locator('#context-location').innerText(),/सोलापुर/);
    assert.equal(await page.locator('#selection-result').isVisible(),true);
    await page.locator('#tab-home').focus();
    await page.keyboard.press('ArrowRight');
    assert.equal(await page.locator('#tab-chat').getAttribute('aria-selected'),'true');
    assert.deepEqual(errors,[]);
    fs.writeFileSync(path.join(out,'concept-checks.json'),JSON.stringify({checks,selection:true,keyboardTabs:true,runtimeErrors:errors},null,2));
    console.log('PASS: 9 view/width checks, district selection, keyboard tabs, no page errors.');
  } finally {await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1});
