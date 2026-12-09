#!/usr/bin/env node
// Proofline / locators — count what each page-level locator of the red browser tests matches in the approved
// mockup, state by state, so an ambiguous locator is found before the tests are frozen.
//
//   node locators.mjs --mockup specs/001-x/mockup/index.html --request req.json --project . [--also web,e2e]
//
// req.json (written by factory.py from locators.py): { states: [{key, anchor}], locators: [{n, method, args}] }
// Prints { ok, playwright, counts: { "<n>": { "<state key>": <visible matches on the page in that state> } } }.
// Uses the project's own Playwright (@playwright/test or playwright in its node_modules): this script installs
// nothing and reads no test file. Arguments arrive as data and are never evaluated.
// Exit 3 with one line on stderr when Playwright or a browser is not available. Node 22+.
import { createRequire } from 'node:module';
import { existsSync, readFileSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { pathToFileURL } from 'node:url';

const argv = process.argv.slice(2);
const opt = (name, def) => { const i = argv.indexOf('--' + name); return i === -1 ? def : argv[i + 1]; };
const mockFile = opt('mockup'), reqFile = opt('request');
if (!mockFile || !reqFile) {
  console.error('usage: node locators.mjs --mockup <index.html> --request <file.json> --project <dir> [--also a,b]');
  process.exit(2);
}
const dirs = [opt('project', '.'), ...String(opt('also', '')).split(',')].filter(Boolean).map((d) => resolve(d));
const METHODS = ['getByRole', 'getByLabel', 'getByText', 'getByPlaceholder', 'getByTestId', 'getByTitle', 'getByAltText'];
const unavailable = (why) => { console.error(why); process.exit(3); };

function loadPlaywright() {
  for (const dir of dirs) {
    const req = createRequire(join(dir, 'package.json'));
    for (const name of ['@playwright/test', 'playwright', 'playwright-core']) {
      try {
        const m = req(name);
        if (!m || !m.chromium) continue;
        let version = '';
        try { version = req(name + '/package.json').version; } catch {}
        return { chromium: m.chromium, version, from: dir };
      } catch {}
    }
  }
  return null;
}

async function launch(chromium) {
  const errors = [];
  for (const o of [{}, { channel: 'msedge' }, { channel: 'chrome' }]) {
    try { return await chromium.launch({ headless: true, ...o }); } catch (e) { errors.push(String(e.message || e).split('\n')[0]); }
  }
  unavailable('no browser could be started for the locator check (' + errors[0] + '); run: npx playwright install chromium');
}

// {"$re": [source, flags]} -> RegExp; everything else is plain data
const revive = (v) => {
  if (Array.isArray(v)) return v.map(revive);
  if (v && typeof v === 'object') {
    if (Array.isArray(v.$re)) return new RegExp(v.$re[0], v.$re[1] || '');
    return Object.fromEntries(Object.entries(v).map(([k, x]) => [k, revive(x)]));
  }
  return v;
};

const VISIBLE = (els) => els.filter((el) => {
  const r = el.getBoundingClientRect(); const cs = getComputedStyle(el);
  return r.width > 0 && r.height > 0 && cs.visibility !== 'hidden' && cs.display !== 'none';
}).length;

const abs = resolve(mockFile);
if (!existsSync(abs)) { console.error('No such mockup: ' + abs); process.exit(2); }
// anything unexpected ends with one line of reason, never a stack
process.on('uncaughtException', (e) => { console.error('locators.mjs: ' + String((e && e.message) || e).split('\n')[0]); process.exit(1); });
process.on('unhandledRejection', (e) => { console.error('locators.mjs: ' + String((e && e.message) || e).split('\n')[0]); process.exit(1); });
const request = JSON.parse(readFileSync(resolve(reqFile), 'utf8'));
const pw = loadPlaywright();
if (!pw) unavailable('Playwright is not installed in this project (looked for @playwright/test and playwright in ' + dirs.join(', ') + ')');
const browser = await launch(pw.chromium);
const counts = {}, notes = [];
try {
  const context = await browser.newContext({ viewport: { width: 1440, height: 900 }, reducedMotion: 'reduce' });
  const base = pathToFileURL(abs).href;
  for (const st of request.states || []) {
    const id = String(st.anchor || '').replace(/^#/, '');
    const page = await context.newPage();
    try {
      await page.goto(base + (id ? '#' + encodeURIComponent(id) : ''), { waitUntil: 'load' });
      await page.waitForTimeout(300); // let the mockup's own script show the state
      // The mockup is one living page: the anchor puts the whole page into that state (signed in, on that screen),
      // which is what a page-level locator will meet in the built app. So the whole page is searched.
      const root = page;
      if (id && (await page.locator('[id=' + JSON.stringify(id) + ']').count()) === 0) notes.push(st.key + ': the mockup has no element with id ' + id);
      for (const l of request.locators || []) {
        counts[l.n] = counts[l.n] || {};
        if (!METHODS.includes(l.method)) { counts[l.n] = { error: 'unknown method ' + l.method }; continue; }
        if (counts[l.n].error) continue;
        try {
          counts[l.n][st.key] = await root[l.method](...(l.args || []).map(revive)).evaluateAll(VISIBLE);
        } catch (e) { counts[l.n] = { error: String(e.message || e).split('\n')[0].slice(0, 200) }; }
      }
    } finally { await page.close().catch(() => {}); }
  }
} finally { await browser.close().catch(() => {}); }
console.log(JSON.stringify({ ok: true, playwright: pw.version, from: pw.from, states: (request.states || []).length, notes, counts }));
process.exit(0);
