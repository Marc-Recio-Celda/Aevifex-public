// check.js: checks a built page, whatever its words: everything is read from the page, so no id is written here.
//     node check.js <the piece's page folder>            exit code 1 if any check fails
//     FINAL=1 node check.js <the piece's page folder>    also fails while a placeholder or a pending measure is left
// At 1440x900 and 390x844, from disk: every picture loads, no sideways scroll, no console error, no request outside the
// page's files, marks disabled and the banner saying nothing is saved; switches and lightbox work. With a stand-in
// database: the first mark and the first choice are stored under opiniones/<their part>, and a switch stores nothing.
// Privacy: no line of privacy.txt (one regular expression a line, # for a comment) is found in the page's words; the
// file must exist and hold at least one. Writes look/real-desktop-full.png and look/real-phone-full.png.
const path = require('path');
let pw;
try { pw = require('playwright'); } catch (e) { console.error('playwright not found; install with `npm install playwright`'); process.exit(2); }
const { chromium } = pw;
if (!process.argv[2]) { console.error('usage: node check.js <page folder>'); process.exit(2); }
const HERE = path.resolve(process.argv[2]);
const URL = 'file://' + path.join(HERE, 'artifact', 'index.html');
const LOOK = path.join(HERE, 'look');
require('fs').mkdirSync(LOOK, { recursive: true });

const stub = () => {
  const store = {}; window.__store = store; window.__writes = [];
  let next = null;
  const snap = () => ({ metadata: { fromCache: false }, docs: Object.keys(store).sort().map((id) => ({ id, exists: true, data: () => JSON.parse(JSON.stringify(store[id])) })) });
  const db = {
    collection: (c) => { window.__collection = c; return { onSnapshot: (n) => { next = n; setTimeout(() => next(snap()), 120); return () => {}; } }; },
    doc: (p) => { const id = p.split('/')[1]; window.__paths = (window.__paths || []).concat(p); return {
      update: async (b) => { if (!store[id]) { const e = new Error('no document'); e.code = 'invalid_argument'; throw e; } Object.assign(store[id], JSON.parse(JSON.stringify(b))); window.__writes.push(['update', id]); setTimeout(() => next(snap()), 30); },
      set: async (b) => { store[id] = JSON.parse(JSON.stringify(b)); window.__writes.push(['set', id]); setTimeout(() => next(snap()), 30); },
    }; },
  };
  window.claude = { use: (n) => new Promise((r) => setTimeout(() => r(n === 'db' ? db : null), 150)) };
};

let pass = 0, fail = 0;
const ok = (cond, what) => { if (cond) pass++; else { fail++; console.log('  FAIL', what); } };
const src = (loc) => loc.getAttribute('data-src');
const luzSrc = (page) => page.locator('#luz-img').getAttribute('src');

(async () => {
  let browser;
  try { browser = await chromium.launch(); } catch (e) { browser = await chromium.launch({ channel: 'chrome' }); console.log('(bundled Chromium missing; using the installed Chrome)'); }
  const errors = [], outside = [];
  const open = async (name, viewport, withDb) => {
    const ctx = await browser.newContext({ viewport, colorScheme: 'light' });
    if (withDb) await ctx.addInitScript(stub);
    const page = await ctx.newPage();
    page.on('console', (m) => { if (m.type() === 'error') errors.push(name + ': ' + m.text().slice(0, 200)); });
    page.on('pageerror', (e) => errors.push(name + ': ' + String(e).slice(0, 200)));
    page.on('request', (r) => { if (!r.url().startsWith('file://')) outside.push(name + ': ' + r.url()); });
    await page.goto(URL); await page.waitForTimeout(withDb ? 900 : 400);
    return { ctx, page };
  };

  for (const [name, viewport] of [['desktop', { width: 1440, height: 900 }], ['phone', { width: 390, height: 844 }]]) {
    console.log(name + ' ' + viewport.width + 'x' + viewport.height + ', no database:');
    const { ctx, page } = await open(name, viewport, false);
    const banner = await page.locator('#estado').textContent();
    ok(await page.locator('#estado').isVisible() && /outside claude\.ai/.test(banner) && /read-only/.test(banner), name + ': the banner says nothing is saved here');
    const nsec = await page.locator('section.sec').count(), ntoc = await page.locator('nav.toc li').count();
    ok(nsec > 0 && nsec === ntoc, name + ': every part rendered, one per index entry (' + nsec + ' parts, ' + ntoc + ' entries)');
    const nmarks = await page.locator('.mark').count();
    ok(nmarks > 0 && await page.locator('.mark:disabled').count() === nmarks, name + ': marks stay disabled without a database (' + nmarks + ')');
    const wide = await page.evaluate(() => document.documentElement.scrollWidth > document.documentElement.clientWidth);
    ok(!wide, name + ': no sideways scroll');
    // every picture loaded
    await page.evaluate(() => Promise.all(Array.from(document.images).map((i) => { i.loading = 'eager'; return i.decode().catch(() => null); })));
    const imgs = await page.evaluate(() => Array.from(document.querySelectorAll('.vis img')).map((i) => [i.getAttribute('src'), i.naturalWidth]));
    const broken = imgs.filter(([, w]) => !w).map(([s]) => s);
    ok(imgs.length > 0 && broken.length === 0, name + ': every picture loads (' + imgs.length + ' pictures; broken: ' + broken.join(', ') + ')');
    // each picture button opens its own picture
    const mism = await page.evaluate(() => Array.from(document.querySelectorAll('.pic')).filter((b) => b.dataset.src !== b.querySelector('img').getAttribute('src')).length);
    ok(mism === 0, name + ': every picture button enlarges the picture it holds');

    // switches: every option is the only one pressed and shows its own picture
    const switches = await page.locator('.switch').count(); let presses = 0;
    for (let s = 0; s < switches; s++) {
      const box = page.locator('.switch').nth(s), segs = box.locator('.seg'), n = await segs.count();
      const shown = [];
      for (let i = 0; i < n; i++) {
        await segs.nth(i).click(); presses++;
        const st = await box.evaluate((b, i) => ({
          pressed: Array.from(b.querySelectorAll('.seg')).map((x) => x.getAttribute('aria-pressed')),
          own: b.querySelectorAll('.seg')[i].getAttribute('aria-controls'),
          visible: Array.from(b.querySelectorAll('figure')).filter((f) => f.offsetParent !== null).map((f) => ({ id: f.id, src: f.querySelector('img').getAttribute('src'), w: f.querySelector('img').naturalWidth })),
        }), i);
        ok(st.pressed.filter((x) => x === 'true').length === 1 && st.pressed[i] === 'true', name + ': switch ' + s + ' option ' + i + ' is the only one pressed');
        ok(st.visible.length === 1 && st.visible[0].id === st.own && st.visible[0].w > 0, name + ': switch ' + s + ' option ' + i + ' shows its own picture, alone');
        // a picture given a width (figure.narrow) is that share of the column, centred, on a wide screen; full width on the phone
        const nw = await box.evaluate((b) => { const f = Array.from(b.querySelectorAll('figure')).find((x) => !x.hidden);
          if (!f || !f.classList.contains('narrow')) return null;
          const fr = f.getBoundingClientRect(), br = b.getBoundingClientRect();
          return { share: fr.width / br.width, want: parseFloat(f.style.getPropertyValue('--w')) / 100, left: fr.left - br.left, right: br.right - fr.right }; });
        if (nw) ok(viewport.width > 900 ? Math.abs(nw.share - nw.want) < 0.02 && Math.abs(nw.left - nw.right) < 2 : nw.share > 0.98,
          name + ': switch ' + s + ' option ' + i + ' takes its given width (' + JSON.stringify(nw) + ')');
        shown.push(st.visible[0] && st.visible[0].src);
      }
      ok(new Set(shown).size === n, name + ': switch ' + s + ' shows a different picture for each option (' + shown.join(' ') + ')');
    }
    console.log('  switches:', switches, '· options pressed:', presses);

    // lightbox from a pair: open, caption, arrows within the block, the › button, Esc, a click
    const npair = await page.locator('.pair').count();
    if (!npair) console.log('  no pair on this page: the lightbox from a pair not tried');
    if (npair) {
      const block = page.locator('.pair').first(), pics = block.locator('.pic'), np = await pics.count();
      const first = pics.first();
      await first.click();
      ok(await page.locator('#luz').isVisible(), name + ': the lightbox opens from a pair');
      const a = await luzSrc(page);
      ok(a === await src(first), name + ': it shows the picture pressed');
      const want = await first.evaluate((b) => { const f = b.closest('figure'); return (f.dataset.name ? f.dataset.name + ' · ' : '') + f.querySelector('.ct').textContent.trim(); });
      ok((await page.locator('#luz-cap').textContent()) === want && want.length > 0, name + ': its caption is the picture\'s own name and caption');
      ok((await page.locator('#luz-n').textContent()) === '1 / ' + np, name + ': it counts 1 / ' + np);
      await page.keyboard.press('ArrowRight');
      const b = await luzSrc(page);
      ok(b === await src(pics.nth(1)) && (await page.locator('#luz-n').textContent()) === '2 / ' + np, name + ': ArrowRight moves to the next picture of the block');
      await page.keyboard.press('ArrowLeft');
      ok((await luzSrc(page)) === a, name + ': ArrowLeft moves back');
      await page.locator('#luz-next').click();
      ok(await page.locator('#luz').isVisible() && (await luzSrc(page)) === b, name + ': the › button moves without closing');
      await page.keyboard.press('Escape');
      ok(await page.locator('#luz').isHidden(), name + ': Esc closes it');
      await first.click();
      await page.mouse.click(viewport.width / 2, viewport.height - 10);
      ok(await page.locator('#luz').isHidden(), name + ': a click closes it');
    }

    // a switch's picture: the arrows move through its options and the switch follows
    for (let s = 0; s < switches; s++) {
      const sw = page.locator('.switch').nth(s), segs = sw.locator('.seg');
      await segs.first().click();
      await sw.locator('figure:not([hidden]) .pic').click();
      await page.keyboard.press('ArrowRight');
      const inLuz = await luzSrc(page);
      await page.mouse.click(viewport.width / 2, viewport.height - 10);
      ok(await page.locator('#luz').isHidden(), name + ': switch ' + s + ': a click closes the lightbox');
      const st = await sw.evaluate((b) => ({ pressed: Array.from(b.querySelectorAll('.seg')).map((x) => x.getAttribute('aria-pressed')),
        shown: Array.from(b.querySelectorAll('figure')).filter((f) => !f.hidden).map((f) => f.querySelector('.pic').dataset.src) }));
      ok(st.pressed[1] === 'true' && st.pressed.filter((x) => x === 'true').length === 1 && st.shown.length === 1 && st.shown[0] === inLuz,
        name + ': switch ' + s + ': after moving to its second option in the lightbox, the switch shows it pressed and its picture');
    }

    // every lone picture: no arrows, the arrow key does not move
    const lone = page.locator('.vis.fig .pic'), nl = await lone.count();
    for (let i = 0; i < nl; i++) {
      const p = lone.nth(i);
      await p.click(); await page.keyboard.press('ArrowRight');
      ok(await page.locator('#luz').isVisible() && await page.locator('#luz-prev').isHidden() && await page.locator('#luz-next').isHidden()
        && (await luzSrc(page)) === await src(p) && (await page.locator('#luz-n').textContent()) === '', name + ': lone picture ' + i + ' has no arrows');
      await page.keyboard.press('Escape');
    }
    ok(await page.locator('#luz').isHidden(), name + ': the lightbox is closed at the end');

    // the whole page, for a look, in its starting state (reloaded: no switch moved), every picture loaded
    await page.evaluate(() => window.scrollTo(0, 0)); await page.reload(); await page.waitForTimeout(400);
    await page.evaluate(() => Promise.all(Array.from(document.images).map((i) => { i.loading = 'eager'; return i.decode().catch(() => null); })));
    await page.evaluate(() => window.scrollTo(0, 0)); await page.waitForTimeout(1200);
    await page.screenshot({ path: path.join(LOOK, 'real-' + name + '-full.png'), fullPage: true });
    await ctx.close();
  }

  console.log('desktop, stand-in database:');
  const { ctx, page } = await open('desktop+db', { width: 1440, height: 900 }, true);
  const nm = await page.locator('.mark').count();
  ok(nm > 0 && await page.locator('.mark:enabled').count() === nm, 'db: marks enabled once the store answered');
  const pick = await page.evaluate(() => {
    const m = document.querySelector('.mark:not(.opt)'); // the first of the page: the first part may ask for none
    const c = document.querySelector('.mark.opt');
    const one = (b) => b && { prop: b.dataset.prop, val: b.dataset.val, part: b.closest('section.sec').id };
    return { mark: one(m), choice: one(c) };
  });
  ok(pick.mark && pick.choice, 'db: the page has a mark and a choice (' + JSON.stringify(pick) + ')');
  if (!pick.mark || !pick.choice) { await browser.close(); console.log('FAILED: the page needs a proposal and a choice'); process.exit(1); }
  const css = (p) => '.mark' + (p === pick.choice ? '.opt' : ':not(.opt)') + '[data-prop="' + p.prop + '"][data-val="' + p.val + '"]';
  if (pick.mark) await page.locator(css(pick.mark)).click();
  if (pick.choice) await page.locator(css(pick.choice)).click();
  await page.waitForTimeout(1500);
  const read = () => page.evaluate((parts) => ({ store: JSON.parse(JSON.stringify(window.__store)), coll: window.__collection, paths: window.__paths || [],
    writes: (window.__writes || []).length,
    pressed: Array.from(document.querySelectorAll('.mark[aria-pressed="true"]')).map((b) => b.dataset.prop + '=' + b.dataset.val),
    hechos: document.querySelector('.n-hechos').textContent,
    status: parts.map((p) => document.querySelector('#' + p + ' .st').textContent) }), [...new Set([pick.mark, pick.choice].filter(Boolean).map((x) => x.part))]);
  const st = await read();
  const parts = [...new Set([pick.mark, pick.choice].filter(Boolean).map((x) => x.part))];
  const want = [pick.mark, pick.choice].filter(Boolean).map((x) => x.prop + '=' + x.val);
  ok(st.pressed.slice().sort().join(' ') === want.slice().sort().join(' '), 'db: the mark and the choice show as pressed, and nothing else (' + st.pressed.join(' ') + ')');
  const docRe = new RegExp('^opiniones/(' + parts.join('|') + ')$');
  ok(st.coll === 'opiniones' && st.paths.length > 0 && st.paths.every((p) => docRe.test(p)), 'db: written under opiniones/<part id> (' + st.paths.join(' ') + ')');
  ok([pick.mark, pick.choice].every((x) => st.store[x.part] && st.store[x.part].marcas && st.store[x.part].marcas[x.prop] === x.val),
    'db: stored as opiniones/' + pick.mark.part + '.marcas.' + pick.mark.prop + '=' + pick.mark.val + ' and opiniones/' + pick.choice.part + '.marcas.' + pick.choice.prop + '=' + pick.choice.val);
  ok(st.hechos === String(parts.length) && st.status.every((s) => /^Saved/.test(s)), 'db: the count says ' + parts.length + ' and each part says Saved (' + st.hechos + '; ' + st.status.join(' | ') + ')');
  // a switch press stores nothing
  const nsw = await page.locator('.switch .seg').count();
  if (!nsw) console.log('  no switch on this page: not tried');
  for (let i = 0; i < nsw; i++) await page.locator('.switch .seg').nth(i).click();
  await page.waitForTimeout(1500);
  const after = await read();
  ok(after.writes === st.writes && JSON.stringify(after.store) === JSON.stringify(st.store), 'db: pressing every switch option stored nothing (' + st.writes + ' writes before, ' + after.writes + ' after)');
  const swIds = await page.evaluate(() => Array.from(document.querySelectorAll('.switch')).map((s) => s.id.replace(/^sw-/, '')));
  ok(swIds.every((id) => JSON.stringify(after.store).indexOf('"' + id + '"') < 0), 'db: no switch id appears in the store');
  console.log('  store:', JSON.stringify(after.store));
  await ctx.close();

  // FINAL=1: the page is ready to publish only when the reviewers' lists have replaced every placeholder
  const fs = require('fs');
  const html = fs.readFileSync(path.join(HERE, 'artifact', 'index.html'), 'utf-8');
  const words = fs.readFileSync(path.join(HERE, 'page.txt'), 'utf-8') + '\n' + html.replace(/<style>[\s\S]*?<\/style>|<script>[\s\S]*?<\/script>/g, ' ').replace(/<[^>]+>/g, ' ');
  const list = path.join(HERE, 'privacy.txt');
  const never = fs.existsSync(list) ? fs.readFileSync(list, 'utf-8').split('\n').map((l) => l.trim()).filter((l) => l && !l.startsWith('#')) : [];
  ok(never.length > 0, 'privacy: privacy.txt names what the page must never say');
  for (const re of never) {
    const hit = words.match(new RegExp(re, 'i'));
    ok(!hit, 'privacy: /' + re + '/ in the page\'s words' + (hit ? ' (found «' + hit[0] + '»)' : ''));
  }
  if (process.env.FINAL === '1') {
    const left = (html.match(/img\/placeholder--[\w-]+/g) || []);
    ok(left.length === 0, 'FINAL: no placeholder picture left (' + [...new Set(left)].join(' ') + ')');
    ok(html.indexOf('(pending: measured in final render)') < 0, 'FINAL: no measure left pending');
  }
  ok(errors.length === 0, 'no console errors (' + errors.join(' | ') + ')');
  ok(outside.length === 0, 'no request outside the page\'s own files (' + outside.join(' | ') + ')');
  await browser.close();
  console.log((fail ? 'FAILED ' : 'ALL PASSED ') + pass + ' passed, ' + fail + ' failed');
  process.exit(fail ? 1 : 0);
})();
