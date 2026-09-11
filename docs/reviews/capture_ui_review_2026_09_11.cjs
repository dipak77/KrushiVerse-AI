// Local visual review only. API responses are fixtures; no production requests.
// Start marketing (5175) and chat with VITE_LOCAL_REVIEW=true (5174) before running.
const { chromium } = require('../../products/chat/web/node_modules/playwright');
const fs = require('node:fs');
const path = require('node:path');
const out = path.join(__dirname, 'ui-2026-09-11');
fs.mkdirSync(out, { recursive: true });
const results = [];
async function capture(page, name) {
  await page.screenshot({ path: path.join(out, `${name}.jpg`), fullPage: true, quality: 65 });
  const result = await page.evaluate(() => ({
    url: location.href, title: document.title, lang: document.documentElement.lang,
    viewport: innerWidth, documentWidth: document.documentElement.scrollWidth,
    height: document.documentElement.scrollHeight,
    headings: [...document.querySelectorAll('h1,h2')].map(e => e.textContent.trim()),
    smallControls: [...document.querySelectorAll('button,a,input,select')].filter(e => {
      const r = e.getBoundingClientRect(); return r.width && r.height && (r.height < 24 || r.width < 24);
    }).length,
    unnamedButtons: [...document.querySelectorAll('button')].filter(e => {
      const r = e.getBoundingClientRect(); return r.width && r.height && !e.textContent.trim() && !e.getAttribute('aria-label') && !e.title;
    }).length,
    brokenImages: [...document.images].filter(e => e.complete && !e.naturalWidth).map(e => e.getAttribute('src')),
    runningAnimations: document.getAnimations().filter(a => a.playState === 'running').length,
  }));
  results.push({ name, ...result });
  console.log(name, result.viewport, result.documentWidth, result.height);
}
(async () => {
  const browser = await chromium.launch({ headless: true });
  try {
    const context = await browser.newContext({ viewport: { width: 1440, height: 1000 }, reducedMotion: 'reduce' });
    await context.route('**/*', route => {
      const u = new URL(route.request().url());
      if (/^\/(api\/|health)/.test(u.pathname)) return route.fulfill({ json: { ok: true, sessions: [], source: 'UI review fixture' } });
      if (!['127.0.0.1', 'localhost'].includes(u.hostname)) return route.abort();
      return route.continue();
    });
    const page = await context.newPage();
    page.on('pageerror', e => results.push({ runtimeError: e.message, url: page.url() }));
    for (const [name, url] of [
      ['home-desktop','/'], ['product-desktop','/product'], ['blog-desktop','/blog'],
      ['article-desktop','/blog/introducing-ai-krushi-mitra'], ['releases-desktop','/releases'], ['about-desktop','/about'],
    ]) {
      await page.goto(`http://127.0.0.1:5175${url}?lang=en`);
      await page.waitForTimeout(700);
      await capture(page, name);
    }
    await page.setViewportSize({ width: 390, height: 844 });
    for (const lang of ['en','hi','mr']) {
      await page.goto(`http://127.0.0.1:5175/?lang=${lang}`);
      await page.waitForTimeout(500);
      await capture(page, `home-mobile-${lang}`);
    }
    await context.addInitScript(() => localStorage.setItem('krushi_app_settings_v3', JSON.stringify({ language:'hi', autoLocation:false, cropPestAnimation:false })));
    await page.setViewportSize({ width: 1440, height: 1000 });
    await page.goto('http://127.0.0.1:5174');
    await page.waitForTimeout(800);
    await capture(page, 'chat-empty-desktop-hi');
    const settings = page.getByRole('button', {name: /Settings/i});
    if (await settings.count()) {
      await settings.first().click();
      await capture(page, 'chat-settings-desktop-hi');
      await page.keyboard.press('Escape');
    }
    await page.setViewportSize({ width:390, height:844 });
    await capture(page, 'chat-empty-mobile-hi');
    // Seed a clarification fixture to inspect presentation independently of inference.
    await page.evaluate(() => {
      const session = { id:'review-conversation', title:'बरसात में छिड़काव', updatedAt:Date.now(), messages:[
        {role:'user',content:'बरसात और बादलों वाले मौसम में कीटनाशक छिड़काव करते समय क्या सावधानी बरतें?',timestamp:Date.now()-60000},
        {role:'assistant',content:'कृपया अपना जिला बताएं।',timestamp:Date.now(),data:{schema_version:'2.0',language:'hi',answer:'कृपया अपना जिला बताएं।',summary:{answer:'कृपया अपना जिला बताएं।'},kind:'general',status:'needs_context',outcome:'INTERRUPTED',user_query:'बरसात और बादलों वाले मौसम में कीटनाशक छिड़काव करते समय क्या सावधानी बरतें?',modules:[],sources:[],suggestions:[],trace:{model:'UI review fixture'}}},
      ]};
      localStorage.setItem('krushi_sessions_u_local-review-user', JSON.stringify({[session.id]:session}));
    });
    await page.reload();
    await page.waitForTimeout(700);
    await capture(page, 'chat-clarification-mobile-hi');
    await page.setViewportSize({width:1440,height:1000});
    await capture(page, 'chat-clarification-desktop-hi');
    await context.close();
  } finally {
    fs.writeFileSync(path.join(out,'audit.json'), JSON.stringify(results,null,2));
    await browser.close();
  }
})().catch(e => { console.error(e); process.exitCode=1; });
