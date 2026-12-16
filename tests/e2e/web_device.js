// The claude.ai variant of the site (`gal web --artifact`, run by tests/test_web_e2e.py).
// Like the artifact viewer, only scripts may come from jsdelivr (routed here to local copies);
// any other request leaving the site is refused, so the WebAssembly, the standard library and
// the lock file must come from what the student picks. Prints one JSON line.
const { chromium } = require(process.env.PLAYWRIGHT || 'playwright');
const path = require('path');
const SITE = process.env.SITE_URL, CDN = process.env.CDN, LOCAL = process.env.PYODIDE_DIR;
const KATEX_URL = process.env.KATEX_URL, KATEX_FILE = process.env.KATEX_FILE;
const PICK = JSON.parse(process.env.PICKS);     // {wrong: [..], tgz: [..], tar: [..], two: [..], last: [..]}
(async () => {
  const browser = await chromium.launch();
  const out = { errors: [], refused: [], cdn: 0, katex: 0 };
  async function fresh() {                       // a new browser profile: empty IndexedDB
    const ctx = await browser.newContext({ viewport: { width: 390, height: 844 } });
    await ctx.route('**/*', (route) => {
      const u = route.request().url();
      if (u.startsWith(CDN)) {
        const name = u.slice(CDN.length).split('?')[0];
        if (name === 'pyodide.js' || name === 'pyodide.asm.js') {
          out.cdn++;
          return route.fulfill({ path: path.join(LOCAL, name), contentType: 'text/javascript; charset=utf-8',
                                 headers: { 'access-control-allow-origin': '*' } });
        }
      }
      if (u === KATEX_URL) {                       // pinned + Subresource Integrity: needs CORS
        out.katex++;
        return route.fulfill({ path: KATEX_FILE, contentType: 'text/javascript; charset=utf-8',
                               headers: { 'access-control-allow-origin': '*' } });
      }
      if (u.startsWith(SITE)) return route.continue();
      if (/^https:\/\/fonts\.(googleapis|gstatic)\.com\//.test(u)) {     // allowed by the viewer, offline here
        return route.fulfill({ status: 200, contentType: 'text/css', body: '' });
      }
      out.refused.push(u.slice(0, 120));
      return route.abort();
    });
    await ctx.addInitScript(() => {             // did the setup card ever appear?
      window.__sawRuntime = false;
      new MutationObserver(() => { if (document.getElementById('runtime')) window.__sawRuntime = true; })
        .observe(document, { childList: true, subtree: true });
    });
    const page = await ctx.newPage();
    page.on('pageerror', (e) => out.errors.push('uncaught ' + String(e).slice(0, 300)));
    page.on('console', (m) => { if (m.type() === 'error') out.errors.push(m.text().slice(0, 300)); });
    await page.goto(SITE, { waitUntil: 'domcontentloaded' });
    return page;
  }
  const ready = (page) => page.waitForFunction(() => window.GAL && window.GAL.ready, null, { timeout: 180000 });
  const works = (page) => page.evaluate(() => window.GAL.api('lesson', { topic: 'determinant' }).gens.length > 0);
  async function pick(page, files) {
    await page.locator('#runtime input[type=file]').setInputFiles(files);
  }
  async function said(page) {
    await page.waitForFunction(() => { const s = document.querySelector('#runtime .fb'); return s && !s.hidden && s.textContent !== 'Controllo…'; });
    return page.locator('#runtime .fb').textContent();
  }
  try {
    // 1. the downloaded .tgz, after a file that is not the engine
    let page = await fresh();
    await page.waitForSelector('#runtime', { timeout: 30000 });
    await pick(page, PICK.wrong);
    out.wrong = await said(page);
    await pick(page, PICK.tgz);
    await ready(page);
    out.tgz = await works(page);
    // formulas typeset by KaTeX (MathML) in an exercise
    await page.evaluate(() => window.GAL.go('t-systems'));
    if (await page.locator('button', { hasText: 'Apri comunque' }).count()) await page.locator('button', { hasText: 'Apri comunque' }).click();
    await page.waitForSelector('text=Tipi di esercizio');
    await page.locator('section.gens .list .item').first().click();
    await page.waitForSelector('[data-part]');
    out.math = await page.locator('.prompt .tex math').count();
    // 2. the next opening starts from the copy kept in the browser
    await page.reload({ waitUntil: 'domcontentloaded' });
    await ready(page);
    out.reload = { works: await works(page), sawRuntime: await page.evaluate(() => window.__sawRuntime) };
    await page.context().close();
    // 3. a .tar (gzip layer already removed by the browser)
    page = await fresh();
    await page.waitForSelector('#runtime', { timeout: 30000 });
    await pick(page, PICK.tar);
    await ready(page);
    out.tar = await works(page);
    await page.context().close();
    // 4. the extracted files, picked in two goes
    page = await fresh();
    await page.waitForSelector('#runtime', { timeout: 30000 });
    await pick(page, PICK.two);
    out.partial = await said(page);
    await pick(page, PICK.last);
    await ready(page);
    out.files = await works(page);
    await page.context().close();
  } catch (e) {
    out.crash = String(e).slice(0, 500);
  }
  await browser.close();
  console.log(JSON.stringify(out));
})();
