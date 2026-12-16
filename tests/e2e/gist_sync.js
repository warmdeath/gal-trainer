// Two computers (two browser profiles) sync through a secret gist (run by tests/test_web_e2e.py).
// api.github.com is routed to a fake gist API (tests/fake_github.py). Prints one JSON line.
const { chromium } = require(process.env.PLAYWRIGHT || 'playwright');
const SITE = process.env.SITE_URL, FAKE = process.env.FAKE_GITHUB;
(async () => {
  const browser = await chromium.launch();
  const out = { errors: [], github: 0 };
  async function computer() {
    const ctx = await browser.newContext({ viewport: { width: 390, height: 844 } });
    await ctx.route('https://api.github.com/**', async (route) => {
      out.github++;
      const u = new URL(route.request().url());
      const response = await route.fetch({ url: FAKE + u.pathname + u.search });
      await route.fulfill({ response });
    });
    const page = await ctx.newPage();
    page.on('pageerror', (e) => out.errors.push('uncaught ' + String(e).slice(0, 300)));
    page.on('console', (m) => {                 // a plain static host has no /api/profile (the terminal's): 404 expected
      const url = (m.location() || {}).url || '';
      const expected = (/404/.test(m.text()) && /api\/profile/.test(url)) || (/401/.test(m.text()) && /api\.github\.com/.test(url));  // + the wrong token
      if (m.type() === 'error' && !expected) out.errors.push(m.text().slice(0, 300));
    });
    await page.goto(SITE, { waitUntil: 'domcontentloaded' });
    await page.waitForFunction(() => window.GAL && window.GAL.ready, null, { timeout: 120000 });
    return page;
  }
  async function connect(page, token) {
    await page.evaluate(() => window.GAL.go('profilo'));
    await page.locator('input[type=password]').fill(token);
    await page.evaluate(() => { document.getElementById('toast').hidden = true; });
    await page.locator('button', { hasText: 'Collega' }).click();
    await page.waitForSelector('#toast:not([hidden])');
    return page.locator('#toast').innerText();
  }
  async function solveOne(page, topic) {
    return page.evaluate((t) => {
      const ex = window.GAL.api('exercise', { topic: t, mix: false });
      let fin = null;
      for (const p of ex.parts) {
        const text = window.GAL.api('typed', { token: ex.token, part: p.index }).text;
        fin = window.GAL.api('answer', { token: ex.token, part: p.index, text }).finish;
      }
      return !!fin;
    }, topic);
  }
  try {
    const a = await computer();
    out.bad = await connect(a, 'wrong-token');              // a wrong token is reported, nothing breaks
    await a.locator('button', { hasText: 'Scollega' }).click();
    out.first = await connect(a, 'tok-ok');                 // creates the secret gist
    await solveOne(a, 'determinant');
    await a.evaluate(() => window.GAL.go('profilo'));
    await a.evaluate(() => { document.getElementById('toast').hidden = true; });
    await a.locator('button', { hasText: 'Sincronizza ora' }).click();
    await a.waitForFunction(() => /caricato/.test(document.getElementById('toast').textContent));
    const b = await computer();
    await solveOne(b, 'rank');
    out.second = await connect(b, 'tok-ok');                // finds the gist, merges, uploads the union
    out.b = await b.evaluate(() => window.GAL.api('stats').exercises);
    await a.reload({ waitUntil: 'domcontentloaded' });      // A gets B's exercise when it opens again
    await a.waitForFunction(() => window.GAL && window.GAL.ready, null, { timeout: 120000 });
    await a.waitForFunction(() => window.GAL.api('stats').exercises === 2, null, { timeout: 20000 }).catch(() => {});
    out.a = await a.evaluate(() => window.GAL.api('stats').exercises);
    out.label = await a.locator('#store').innerText();
  } catch (e) {
    out.crash = String(e).slice(0, 500);
  }
  await browser.close();
  console.log(JSON.stringify(out));
})();
