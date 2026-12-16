// Browser smoke test of the site built by `gal web` (run by tests/test_web_e2e.py).
// Boots Pyodide, answers generated and official exercises through the widgets, sits a paper
// and a mock exam, exports and re-imports the profile. Prints one JSON line.
const { chromium } = require(process.env.PLAYWRIGHT || 'playwright');
const URL = process.env.SITE_URL;
(async () => {
  const browser = await chromium.launch();
  const ctx = await browser.newContext({ viewport: { width: 390, height: 844 }, acceptDownloads: true });
  const page = await ctx.newPage();
  const errors = [], fails = [];
  page.on('pageerror', e => errors.push('uncaught ' + String(e).slice(0, 300)));
  page.on('console', m => { if (m.type() === 'error') errors.push(m.text().slice(0, 300)); });
  await page.goto(URL, { waitUntil: 'domcontentloaded' });
  await page.waitForFunction(() => window.GAL && window.GAL.ready, null, { timeout: 120000 });
  async function answerOnScreen(label) {
    const ex = await page.evaluate(() => window.GAL.current);
    for (let k = 0; k < ex.parts.length; k++) {
      const p = ex.parts[k], part = page.locator('[data-part]').nth(k);
      if (p.self_assessed) {
        await part.locator('button', { hasText: 'Mostra la risposta modello' }).click();
        await part.locator('button', { hasText: 'Giusta' }).click();
      } else {
        const typed = await page.evaluate(([t, k]) => window.GAL.api('typed', { token: t, part: k }).text, [ex.token, k]);
        await page.evaluate(([k, t]) => window.GAL.fillPart(k, t), [k, typed]);
        await part.locator('button.btn', { hasText: 'Controlla' }).click();
      }
      await part.locator('.fb').first().waitFor({ timeout: 10000 });
      if (!/\bok\b/.test(await part.locator('.fb').first().getAttribute('class'))) fails.push(label + ' ' + p.widget.type);
    }
  }
  // the guided path: «Oggi» → "Lo so già" → the series of the first topic until it is finished
  const path = {};
  await page.locator('button', { hasText: 'Lo so già' }).first().click();
  for (let k = 0; k < 12; k++) {
    await page.waitForSelector('[data-part]');
    await answerOnScreen('serie');
    await page.locator('.card .fb').last().waitFor();
    if (await page.locator('button', { hasText: 'Torna a Oggi' }).count()) { path.finished = (await page.locator('text=Serie completata').count()) > 0; break; }
    const tok = await page.evaluate(() => window.GAL.current.token);
    await page.locator('button', { hasText: 'Prossimo esercizio' }).click();
    await page.waitForFunction((t) => window.GAL.current && window.GAL.current.token !== t, tok);
  }
  await page.locator('button', { hasText: 'Torna a Oggi' }).click();
  await page.waitForSelector('text=Il tuo percorso');
  path.next = await page.locator('.card', { hasText: 'Il tuo percorso' }).first().innerText();
  await page.waitForTimeout(600);
  await page.screenshot({ path: (process.env.OUT_DIR || '.') + '/oggi.png', fullPage: true });
  // one exercise of each kind of answer widget, from the generators
  for (const [t, g] of [['determinant', 'det'], ['inverse', 'inverse'], ['systems', 'solve'], ['bases', 'dim_span'],
                        ['cart_param', 'param_to_cart'], ['eigen', 'charpoly'], ['eigen', 'eigenvalues'], ['affine', 'line_line'],
                        ['orthogonality', 'unit'], ['gram_schmidt', 'gs'], ['inverse', 'invertible']]) {
    await page.evaluate(() => window.GAL.go('oggi'));
    await page.evaluate((h) => window.GAL.go(h), 't-' + t.replace(/_/g, '-'));
    if (await page.locator('button', { hasText: 'Apri comunque' }).count()) await page.locator('button', { hasText: 'Apri comunque' }).click();
    await page.waitForSelector('text=Tipi di esercizio');
    const gens = await page.evaluate((t) => window.GAL.api('lesson', { topic: t }).gens.map(x => x.key), t);
    await page.locator('section.gens .list .item').nth(gens.indexOf(g)).click();
    await page.waitForSelector('[data-part]');
    await answerOnScreen(t + '/' + g);
    if (t === 'systems' || t === 'eigen') {     // the formulas are typeset (KaTeX, MathML), the solution too
      path['math_' + g] = await page.locator('.tex math').count();
      await page.locator('details summary', { hasText: 'Soluzione' }).first().click().catch(() => {});
      await page.waitForTimeout(300);
      await page.screenshot({ path: (process.env.OUT_DIR || '.') + `/${g}.png`, fullPage: true });
    }
  }
  // official items: a multiple choice, an open (self-assessed) and a 'not defined' matrix item
  for (const [sid, pick] of [['Q01', (it) => it.auto], ['F07', (it) => !it.auto], ['F01', (it) => it.id.startsWith('F01-E2')]]) {
    await page.evaluate(() => window.GAL.go('oggi'));
    await page.evaluate((s) => window.GAL.go('f-' + s), sid);
    await page.waitForSelector('section.card.flat .item');
    const items = await page.evaluate((s) => window.GAL.api('source', { id: s }).items, sid);
    const i = items.findIndex(pick);
    await page.locator('section.card.flat .item').nth(i).click();
    await page.waitForSelector('[data-part]');
    await answerOnScreen(items[i].id);
  }
  // a paper: start, answer one question, hand in, self-grade, report
  await page.evaluate(() => window.GAL.go('temi'));
  await page.locator('section.card.flat .item').first().click();
  await page.locator('button', { hasText: 'Inizia' }).click();
  await page.waitForSelector('.timer');
  const radio = page.locator('[data-part] input[type=radio]');
  if (await radio.count()) await radio.first().check();
  await page.locator('.timer button', { hasText: 'Consegna' }).click();
  await page.locator('.confirm button', { hasText: 'Consegna' }).click();
  await page.waitForSelector('h1:has-text("Autovalutazione"), .big', { timeout: 20000 });
  if (await page.locator('h1', { hasText: 'Autovalutazione' }).count()) {
    const n = await page.locator('button', { hasText: 'Sbagliata' }).count();
    for (let k = 0; k < n; k++) await page.locator('button', { hasText: 'Sbagliata' }).nth(k).click();
    await page.locator('button', { hasText: 'Calcola il voto' }).click();
  }
  await page.waitForSelector('.big');
  const paper = await page.locator('.big').first().innerText();
  // mock exam handed in blank
  await page.evaluate(() => window.GAL.go('temi'));
  await page.locator('button', { hasText: 'Prepara una simulazione' }).click();
  await page.locator('select').selectOption('4');
  await page.locator('button', { hasText: 'Inizia' }).click();
  await page.waitForSelector('.timer');
  await page.locator('.timer button', { hasText: 'Consegna' }).click();
  await page.locator('.confirm button', { hasText: 'Consegna' }).click();
  await page.waitForSelector('.big');
  const mock = await page.locator('.big').first().innerText();
  // export, then import the same file: nothing new
  await page.evaluate(() => window.GAL.go('profilo'));
  await page.waitForSelector('text=Esporta profilo');
  const [dl] = await Promise.all([page.waitForEvent('download', { timeout: 10000 }), page.locator('button', { hasText: 'Esporta profilo' }).click()]);
  const file = process.env.OUT_DIR + '/export.json';
  await dl.saveAs(file);
  await page.locator('input[type=file]').setInputFiles(file);
  await page.waitForSelector('#toast:not([hidden])');
  const toast = await page.locator('#toast').innerText();
  await page.waitForTimeout(3500);          // the debounced save reaches the terminal's profile
  console.log(JSON.stringify({ fails, errors, paper, mock, toast, file, path }));
  await browser.close();
})().catch((e) => { console.log(JSON.stringify({ crash: String(e).slice(0, 800) })); process.exit(1); });
