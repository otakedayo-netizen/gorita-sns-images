// Usage: node render_slides.js <html> <outdir> <prefix>
// Renders every <section class="slide"> to a PNG at its own size.
const { chromium } = require('playwright');
const path = require('path');
const fs = require('fs');

(async () => {
  const [html, outdir, prefix] = process.argv.slice(2);
  fs.mkdirSync(outdir, { recursive: true });
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1080, height: 1350 }, deviceScaleFactor: 1 });
  await page.goto('file://' + path.resolve(html));
  await page.evaluate(() => document.fonts.ready);
  await page.waitForTimeout(500);
  const ids = await page.$$eval('section.slide', els => els.map(e => e.id));
  for (const id of ids) {
    const el = await page.$('#' + id);
    const file = path.join(outdir, `${prefix}_${id}.png`);
    await el.screenshot({ path: file });
    console.log(file);
  }
  await browser.close();
})();
