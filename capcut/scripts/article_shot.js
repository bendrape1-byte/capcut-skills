// Screenshot of an article page for a proof card, and where given phrases sit on it.
// usage: node article_shot.js <url> <out.png> '<json cfg>'
//   cfg: {phrases: ["200,000"], sels: ["h1"], css: "...", w: 720, h: 2400, full: true, wait: 5000}
// Prints the page title, the boxes (CSS px; the PNG is 2x, so double them) of every phrase and selector, and the
// fixed/sticky elements (cookie banners, pop-ups) to hide with cfg.css. Only hides things; never changes the text.
// Needs Google Chrome and playwright-core; PLAYWRIGHT_CORE=<its folder> if require() cannot find it.
const { chromium } = require(process.env.PLAYWRIGHT_CORE || 'playwright-core');
const [url, out, cfgJson] = process.argv.slice(2);
const cfg = JSON.parse(cfgJson || '{}');

(async () => {
  const browser = await chromium.launch({
    executablePath: process.env.CHROME || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
    headless: true,
  });
  const page = await browser.newPage({
    viewport: { width: cfg.w || 720, height: cfg.h || 2400 },
    deviceScaleFactor: 2,
    locale: 'en-US',
  });
  await page.goto(url, { waitUntil: 'domcontentloaded', timeout: 60000 });
  await page.waitForTimeout(cfg.wait || 5000);
  if (cfg.css) await page.addStyleTag({ content: cfg.css });
  await page.waitForTimeout(800);

  const info = await page.evaluate(({ phrases, sels }) => {
    const sx = window.scrollX, sy = window.scrollY;
    const box = r => ({ x: Math.round(r.left + sx), y: Math.round(r.top + sy), w: Math.round(r.width), h: Math.round(r.height) });
    // all visible text in one string, so a phrase can span <a>/<em> boundaries
    const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
    const nodes = []; let text = '';
    while (w.nextNode()) {
      const n = w.currentNode, tag = n.parentElement && n.parentElement.tagName;
      if (['SCRIPT', 'STYLE', 'NOSCRIPT', 'TEMPLATE'].includes(tag)) continue;
      nodes.push({ n, s: text.length }); text += n.data.replace(/ /g, ' ');   // same length, offsets stay valid
    }
    const at = i => { let k = nodes.length - 1; while (k > 0 && nodes[k].s > i) k--; return [nodes[k].n, i - nodes[k].s]; };
    const found = {};
    for (const p of phrases || []) {
      found[p] = [];
      // any whitespace run between words: the HTML can hold double spaces or line breaks the page shows as one space
      const re = new RegExp(p.trim().replace(/[.*+?^${}()|[\]\\]/g, '\\$&').replace(/\s+/g, '\\s+'), 'g');
      for (const m of text.matchAll(re)) {
        const i = m.index, r = document.createRange();
        r.setStart(...at(i)); r.setEnd(...at(i + m[0].length));
        const rects = [...r.getClientRects()].filter(q => q.width > 1 && q.height > 1).map(box);   // one per text line
        if (rects.length) found[p].push({ rects, ctx: text.slice(Math.max(0, i - 250), i + m[0].length + 250) });
      }
    }
    const el = {};
    for (const s of sels || []) el[s] = [...document.querySelectorAll(s)].slice(0, 5).map(e => box(e.getBoundingClientRect()));
    const fixed = [...document.querySelectorAll('body *')].filter(e => ['fixed', 'sticky'].includes(getComputedStyle(e).position) && e.getBoundingClientRect().height > 20)
      .slice(0, 25).map(e => `${e.tagName.toLowerCase()}#${e.id}.${String(e.className).slice(0, 60)} ${JSON.stringify(box(e.getBoundingClientRect()))} "${(e.innerText || '').slice(0, 50).replace(/\s+/g, ' ')}"`);
    return { title: document.title, url: location.href, docH: document.documentElement.scrollHeight, found, el, fixed };
  }, { phrases: cfg.phrases, sels: cfg.sels });

  await page.screenshot({ path: out, fullPage: !!cfg.full });
  console.log(JSON.stringify(info, null, 1));
  await browser.close();
})().catch(e => { console.error(e.message); process.exit(1); });
