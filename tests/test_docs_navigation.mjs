import assert from 'node:assert/strict';
import {readFile, mkdir, writeFile} from 'node:fs/promises';
import {createServer} from 'node:http';
import path from 'node:path';
import {fileURLToPath, pathToFileURL} from 'node:url';
import test from 'node:test';

const root = fileURLToPath(new URL('../', import.meta.url));
const site = path.join(root, '_site');

// This browser suite exercises generated Pages output, not the installed wheel.
// Build with tools/build_site.py --check before setting SENTINEL_PLAYWRIGHT.
test('documentation wayfinding survives anchors, keyboard use, narrow layouts and text enlargement', {skip: !process.env.SENTINEL_PLAYWRIGHT}, async () => {
  await readFile(path.join(site, 'docs/reference/cli.html'));
  const {chromium} = await import(pathToFileURL(process.env.SENTINEL_PLAYWRIGHT));
  const mime = {'.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.svg': 'image/svg+xml', '.json': 'application/json'};
  const server = createServer(async (req, res) => {
    const pathname = new URL(req.url, 'http://fixture.invalid').pathname;
    if (!pathname.startsWith('/sentinel/')) {res.writeHead(404).end(); return;}
    const file = path.resolve(site, pathname.slice('/sentinel/'.length));
    if (!file.startsWith(site + path.sep)) {res.writeHead(403).end(); return;}
    try {res.writeHead(200, {'Content-Type': mime[path.extname(file)] || 'text/plain'}).end(await readFile(file));}
    catch {res.writeHead(404).end();}
  });
  await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
  const origin = `http://127.0.0.1:${server.address().port}`;
  const browser = await chromium.launch({headless: true, ...(process.env.SENTINEL_CHROME ? {executablePath: process.env.SENTINEL_CHROME} : {})});
  const evidence = path.join(root, 'build/docs-navigation');
  await mkdir(evidence, {recursive: true});
  try {
    const page = await browser.newPage({viewport: {width: 1385, height: 935}, reducedMotion: 'reduce'});
    const errors = [], forbidden = [];
    page.on('pageerror', error => errors.push(error.message));
    await page.route('**/*', route => {
      if (!route.request().url().startsWith(origin + '/sentinel/')) {forbidden.push(route.request().url()); return route.abort();}
      return route.continue();
    });
    await page.goto(origin + '/sentinel/docs/reference/cli.html');
    await page.locator('.docs-aside .docs-toc').waitFor();
    assert.deepEqual(await page.locator('.docs-breadcrumb li').allTextContents(), ['Documentation', 'Reference', 'CLI reference']);
    assert.equal(await page.locator('.docs-breadcrumb [aria-current="page"]').count(), 1);
    assert.ok(await page.locator('.docs-aside .docs-toc ul').count() > 0, 'Subsections keep nested list semantics');
    await page.keyboard.press('Tab');
    await page.keyboard.press('Enter');
    assert.equal(await page.evaluate(() => document.activeElement.id), 'main', 'Skip link moves focus to content');

    const checkVisibleAnchor = async (selector, screenshot) => {
      const link = page.locator(selector).first();
      const id = (await link.getAttribute('href')).slice(1);
      await link.click();
      await page.waitForFunction(id => {
        const heading = document.getElementById(id), bar = document.querySelector('.docs-context');
        return heading && heading.getBoundingClientRect().top >= bar.getBoundingClientRect().bottom - 1;
      }, id);
      assert.equal(await page.evaluate(() => document.activeElement.id), id);
      await page.waitForFunction(id => [...document.querySelectorAll('.docs-toc a[aria-current="location"]')].some(link => decodeURIComponent(link.hash.slice(1)) === id), id);
      assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth), false);
      if (screenshot) await page.screenshot({path: path.join(evidence, screenshot)});
      return id;
    };
    const anchor = await checkVisibleAnchor('.docs-aside .docs-toc > li:nth-child(2) > a', 'desktop-1385.png');
    assert.equal(await page.evaluate(() => Math.round(document.querySelector('.docs-context').getBoundingClientRect().top)), 80);
    await page.reload();
    await page.waitForFunction(id => document.getElementById(id).getBoundingClientRect().top >= document.querySelector('.docs-context').getBoundingClientRect().bottom - 1, anchor, {timeout: 5000}).catch(async error => {
      await writeFile(path.join(evidence, 'reload-failure.json'), JSON.stringify(await page.evaluate(id => ({heading: document.getElementById(id).getBoundingClientRect().toJSON(), context: document.querySelector('.docs-context').getBoundingClientRect().toJSON(), scroll: scrollY, hash: location.hash}), anchor), null, 2));
      await page.screenshot({path: path.join(evidence, 'reload-failure.png')});
      throw error;
    });
    await page.setViewportSize({width: 1280, height: 900});
    assert.equal(await page.locator('.docs-aside').isVisible(), true);
    await page.screenshot({path: path.join(evidence, 'desktop-1280.png')});

    await page.setViewportSize({width: 390, height: 844});
    await page.waitForFunction(() => !document.querySelector('.docs-navigation').open);
    await page.evaluate(() => window.scrollTo(0, 0));
    assert.equal(await page.locator('.docs-aside').isVisible(), false);
    assert.equal(await page.locator('.docs-navigation').getAttribute('open'), null);
    const contents = page.locator('.docs-page-menu summary');
    await contents.focus();
    await page.keyboard.press('Enter');
    assert.equal(await page.locator('.docs-page-menu').getAttribute('open'), '');
    await page.screenshot({path: path.join(evidence, 'mobile-contents.png')});
    await page.keyboard.press('Escape');
    assert.equal(await page.locator('.docs-page-menu').getAttribute('open'), null);
    assert.equal(await contents.evaluate(node => node === document.activeElement), true);
    await page.keyboard.press('Enter');
    await checkVisibleAnchor('.docs-page-menu .docs-toc > li:nth-child(2) > a', 'mobile-anchor.png');
    assert.equal(await page.locator('.docs-page-menu').getAttribute('open'), null);
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth), false);
    const overflow = page.locator('.table-scroll[tabindex="0"]').first();
    assert.ok(await overflow.count(), 'Wide tables become keyboard-scrollable regions');
    await overflow.focus();
    const left = await overflow.evaluate(node => node.scrollLeft);
    await page.keyboard.press('ArrowRight');
    await page.waitForFunction(({index, left}) => document.querySelectorAll('.table-scroll[tabindex="0"]')[index].scrollLeft > left, {index: 0, left});

    // 200% text enlargement on a desktop-sized viewport is a complementary
    // reflow check; this does not claim native OS or browser zoom verification.
    await page.setViewportSize({width: 1280, height: 900});
    await page.addStyleTag({content: 'html{font-size:200%}'});
    await page.evaluate(() => window.scrollTo(0, 0));
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth), false);
    await page.screenshot({path: path.join(evidence, 'text-200-percent.png')});
    // A long page's current section must remain findable inside its own scroll
    // rail after a direct link/reload, without scrolling the document or focus.
    await page.setViewportSize({width: 1280, height: 600});
    await page.goto(origin + '/sentinel/docs/guides/openrig-foundation.html#query-the-journal-from-an-assistant');
    const activeInPanel = selector => {
      const panel = document.querySelector(selector), link = panel?.querySelector('[aria-current="location"]');
      if (!link) return false;
      const item = link.getBoundingClientRect(), bounds = panel.getBoundingClientRect();
      return item.top >= bounds.top && item.bottom <= bounds.bottom;
    };
    await page.waitForFunction(activeInPanel, '.docs-aside');
    assert.ok(await page.locator('.docs-aside').evaluate(node => node.scrollHeight > node.clientHeight && node.scrollTop > 0));
    await page.setViewportSize({width: 390, height: 844});
    await page.waitForFunction(() => !document.querySelector('.docs-navigation').open);
    const priorScroll = await page.evaluate(() => scrollY);
    await page.locator('.docs-page-menu summary').click();
    await page.waitForFunction(activeInPanel, '.docs-page-menu nav');
    assert.equal(await page.evaluate(() => scrollY), priorScroll, 'Opening contents preserves reading position');
    assert.deepEqual(errors, []);
    assert.deepEqual(forbidden, []);
    await writeFile(path.join(evidence, 'browser-checks.json'), JSON.stringify({errors, forbidden, viewports: [1385, 1280, 390], anchors: 'visible below sticky controls', keyboard: 'skip, contents Enter/Escape, heading focus, horizontal table scroll', longContents: 'current item revealed in its own panel; reading position preserved', textEnlargement: '200%; no horizontal page overflow', nativeBrowserZoom: 'not tested'}, null, 2) + '\n');
  } finally {await browser.close(); await new Promise(resolve => server.close(resolve));}
});
