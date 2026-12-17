// render.js: opens a staged page from disk at 1440x900 and 390x844, loads every image, and writes in <out>
// the full page plus viewport tiles for visual inspection. Every non-file:// network request is aborted.
//     node render.js <staged folder> <out>
// "broken 1" is expected when the lightbox image holder has no src until opened.
const path = require('path');
const fs = require('fs');
let pw;
try { pw = require('playwright'); } catch (e) {
  console.error('playwright not found; install it with `npm install playwright`');
  process.exit(2);
}
if (process.argv.length !== 4) { console.error('usage: node render.js <staged folder> <out>'); process.exit(2); }
const URL = 'file://' + path.join(path.resolve(process.argv[2]), 'index.html');
const LOOK = path.resolve(process.argv[3]);
fs.mkdirSync(LOOK, { recursive: true });

(async () => {
  let browser;
  try { browser = await pw.chromium.launch(); } catch (e) { browser = await pw.chromium.launch({ channel: 'chrome' }); }
  for (const [w, h] of [[1440, 900], [390, 844]]) {
    const ctx = await browser.newContext({ viewport: { width: w, height: h }, colorScheme: 'light' });
    await ctx.route('**/*', (r) => (r.request().url().startsWith('file://') ? r.continue() : r.abort()));
    const page = await ctx.newPage();
    const errs = [];
    page.on('pageerror', (e) => errs.push(String(e)));
    await page.goto(URL);
    await page.evaluate(() => Promise.all(Array.from(document.images).map((i) => { i.loading = 'eager'; return i.decode().catch(() => null); })));
    await page.waitForTimeout(500);
    const H = await page.evaluate(() => document.documentElement.scrollHeight);
    const broken = await page.evaluate(() => Array.from(document.images).filter((i) => !i.naturalWidth).map((i) => i.src));
    await page.screenshot({ path: path.join(LOOK, `staged-${w}-full.png`), fullPage: true });
    let n = 0;
    for (let y = 0; y < H; y += h) {
      await page.evaluate((yy) => window.scrollTo(0, yy), y);
      await page.waitForTimeout(80);
      await page.screenshot({ path: path.join(LOOK, `staged-${w}-t${String(n).padStart(2, '0')}.png`) });
      n++;
    }
    console.log(w, 'height', H, 'tiles', n, 'broken', broken.length, 'errors', errs.length);
    await ctx.close();
  }
  await browser.close();
})();
