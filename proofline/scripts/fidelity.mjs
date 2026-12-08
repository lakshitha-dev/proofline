#!/usr/bin/env node
// Proofline / fidelity — capture the approved mockup screen and the built screen at each width, so
// ui.py can compare them (visible text blocks, actions by role and name, and where blocks sit).
//
//   node fidelity.mjs --mockup specs/001-x/mockup/v2.html --anchor #my-leave --url http://localhost:3000/leave
//                     --id SCR-1 --out specs/001-x/ui/fidelity [--widths 1440,768,390] [--storage-state e2e/.auth/user.json]
//
// Writes <id>-<width>-mockup.json / -built.json (snapshots) and -mockup.png / -built.png (screenshots).
// The mockup is served from a throwaway local server and opened at its anchor; the built screen is opened
// with the cookies and localStorage of a Playwright storage state, so a screen behind sign-in can be checked.
// Zero dependencies: drives an installed Edge, Chrome or Chromium over the DevTools protocol. Node 22+.
import { spawn, spawnSync } from 'node:child_process';
import { createServer } from 'node:http';
import { existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, statSync, writeFileSync, createReadStream } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, extname, join, relative, resolve, sep } from 'node:path';

const argv = process.argv.slice(2);
const opt = (name, def) => { const i = argv.indexOf('--' + name); return i === -1 ? def : argv[i + 1]; };
const mockFile = opt('mockup'), anchor = opt('anchor', ''), builtUrl = opt('url'), id = opt('id', 'SCR');
const outDir = resolve(opt('out', 'fidelity'));
const widths = opt('widths', '1440,768,390').split(',').map(Number).filter(Boolean);
const storage = opt('storage-state');
if (!mockFile || !builtUrl) {
  console.error('usage: node fidelity.mjs --mockup <file.html> --anchor #id --url <built url> --id SCR-n --out DIR');
  process.exit(2);
}
if (typeof WebSocket === 'undefined') { console.error('Node 22+ is required (built-in WebSocket)'); process.exit(2); }
const HEIGHT = { 1440: 900, 1280: 800, 1024: 768, 768: 1024, 390: 844, 375: 812 };
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

function findBrowser() {
  const env = process.env.CHROME_PATH;
  if (env && existsSync(env)) return env;
  const pf = process.env.PROGRAMFILES || 'C:\\Program Files', pf86 = process.env['PROGRAMFILES(X86)'] || 'C:\\Program Files (x86)';
  const local = process.env.LOCALAPPDATA || '';
  return [join(pf86, 'Microsoft/Edge/Application/msedge.exe'), join(pf, 'Microsoft/Edge/Application/msedge.exe'),
    join(pf, 'Google/Chrome/Application/chrome.exe'), join(pf86, 'Google/Chrome/Application/chrome.exe'),
    join(local, 'Google/Chrome/Application/chrome.exe'),
    '/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge',
    '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
    '/usr/bin/microsoft-edge', '/usr/bin/google-chrome', '/usr/bin/chromium', '/usr/bin/chromium-browser']
    .find((p) => p && existsSync(p)) || null;
}

// ---------------------------------------------------------------- a minimal DevTools protocol client
class Cdp {
  static async launch() {
    const exe = findBrowser();
    if (!exe) throw new Error('No Edge, Chrome or Chromium found; set CHROME_PATH');
    const profile = mkdtempSync(join(tmpdir(), 'fde-fidelity-'));
    const proc = spawn(exe, ['--headless=new', '--remote-debugging-port=0', `--user-data-dir=${profile}`,
      '--no-first-run', '--no-default-browser-check', '--hide-scrollbars', '--mute-audio',
      '--force-color-profile=srgb', '--disable-features=Translate', 'about:blank'], { stdio: ['ignore', 'ignore', 'pipe'] });
    const stop = () => {
      try { if (process.platform === 'win32') spawnSync('taskkill', ['/pid', String(proc.pid), '/T', '/F'], { stdio: 'ignore' }); else proc.kill('SIGKILL'); } catch {}
      try { rmSync(profile, { recursive: true, force: true, maxRetries: 5, retryDelay: 100 }); } catch {}
    };
    process.once('exit', stop);
    const ws = await new Promise((ok, bad) => {
      let buf = '';
      const t = setTimeout(() => bad(new Error('the browser did not start in 20s')), 20000);
      proc.stderr.on('data', (d) => { buf += d; const m = buf.match(/DevTools listening on (ws:\/\/\S+)/); if (m) { clearTimeout(t); ok(m[1]); } });
      proc.on('exit', (c) => { clearTimeout(t); bad(new Error('the browser exited early (' + c + ')')); });
    });
    const c = new Cdp();
    c.next = 1; c.pending = new Map(); c.events = [];
    c.ws = new WebSocket(ws);
    await new Promise((ok, bad) => { c.ws.onopen = ok; c.ws.onerror = () => bad(new Error('DevTools socket failed')); });
    c.ws.onmessage = (ev) => {
      const msg = JSON.parse(typeof ev.data === 'string' ? ev.data : Buffer.from(ev.data).toString());
      if (msg.id && c.pending.has(msg.id)) {
        const p = c.pending.get(msg.id); c.pending.delete(msg.id); clearTimeout(p.t);
        msg.error ? p.bad(new Error(msg.error.message)) : p.ok(msg.result);
      } else if (msg.method) { for (const w of [...c.events]) if (w.method === msg.method && w.session === msg.sessionId) w.fn(msg.params); }
    };
    return c;
  }
  send(method, params = {}, sessionId) {
    const id = this.next++;
    return new Promise((ok, bad) => {
      const t = setTimeout(() => { this.pending.delete(id); bad(new Error('timeout: ' + method)); }, 45000);
      this.pending.set(id, { ok, bad, t });
      this.ws.send(JSON.stringify(sessionId ? { id, method, params, sessionId } : { id, method, params }));
    });
  }
  once(method, session, ms = 30000) {
    return new Promise((ok) => {
      const w = { method, session, fn: (p) => { this.events = this.events.filter((x) => x !== w); clearTimeout(t); ok(p); } };
      const t = setTimeout(() => { this.events = this.events.filter((x) => x !== w); ok(null); }, ms);
      this.events.push(w);
    });
  }
  async page(width) {
    const { targetId } = await this.send('Target.createTarget', { url: 'about:blank' });
    const { sessionId } = await this.send('Target.attachToTarget', { targetId, flatten: true });
    const s = (m, p) => this.send(m, p, sessionId);
    await s('Page.enable'); await s('Runtime.enable'); await s('Network.enable');
    await s('Emulation.setDeviceMetricsOverride', { width, height: HEIGHT[width] || 900, deviceScaleFactor: 1, mobile: width < 600 });
    await s('Emulation.setEmulatedMedia', { features: [{ name: 'prefers-reduced-motion', value: 'reduce' }] });
    return { s, sessionId, targetId, close: () => this.send('Target.closeTarget', { targetId }) };
  }
}

async function go(cdp, pg, url) {
  const loaded = cdp.once('Page.loadEventFired', pg.sessionId);
  await pg.s('Page.navigate', { url });
  await loaded;
  await pg.s('Runtime.evaluate', { expression: 'document.fonts ? document.fonts.ready.then(() => 1) : 1', awaitPromise: true });
  await sleep(600); // let client rendering and data fetches settle
}

// ---------------------------------------------------------------- what is on the screen
const SNAPSHOT = (sel) => `(() => {
  const root = ${sel ? `document.getElementById(${JSON.stringify(sel)})` : 'null'} || document.querySelector('main') || document.body;
  if (${sel ? 'true' : 'false'} && root) { root.scrollIntoView({ block: 'start' }); }
  const rb = root.getBoundingClientRect();
  const visible = (el) => { const r = el.getBoundingClientRect(); const cs = getComputedStyle(el);
    return r.width > 0 && r.height > 0 && cs.visibility !== 'hidden' && cs.display !== 'none' && +cs.opacity !== 0; };
  const texts = [];
  const walker = document.createTreeWalker(root, NodeFilter.SHOW_ELEMENT);
  for (let el = walker.currentNode; el; el = walker.nextNode()) {
    if (['SCRIPT', 'STYLE', 'NOSCRIPT', 'TEMPLATE', 'SVG'].includes(el.tagName) || !visible(el)) continue;
    const own = [...el.childNodes].filter((n) => n.nodeType === 3).map((n) => n.textContent).join(' ').replace(/\\s+/g, ' ').trim();
    if (own.length < 2) continue;
    const r = el.getBoundingClientRect();
    texts.push({ text: own.slice(0, 200), tag: el.tagName.toLowerCase(), x: Math.round(r.left - rb.left), y: Math.round(r.top - rb.top), w: Math.round(r.width), h: Math.round(r.height) });
  }
  const actions = [];
  for (const el of root.querySelectorAll('button, a[href], [role=button], [role=link], input[type=submit], input[type=button], [role=tab], [role=menuitem]')) {
    if (!visible(el)) continue;
    const role = el.getAttribute('role') || (el.tagName === 'A' ? 'link' : 'button');
    const name = (el.getAttribute('aria-label') || el.innerText || el.value || el.title || '').replace(/\\s+/g, ' ').trim();
    if (name) actions.push({ role, name: name.slice(0, 80) });
  }
  return { texts, actions, width: innerWidth, height: Math.round(rb.height),
           overflow_x: document.documentElement.scrollWidth > innerWidth + 1, title: document.title };
})()`;

async function capture(cdp, url, sel, width, name) {
  const pg = await cdp.page(width);
  try {
    if (storage && !url.startsWith('http://127.0.0.1:' + server?.address()?.port)) await signIn(pg, url);
    await go(cdp, pg, url);
    const r = await pg.s('Runtime.evaluate', { expression: SNAPSHOT(sel), returnByValue: true });
    if (r.exceptionDetails) throw new Error('snapshot failed: ' + r.exceptionDetails.text);
    const snap = { ...r.result.value, url, at: new Date().toISOString() };
    writeFileSync(join(outDir, `${name}.json`), JSON.stringify(snap, null, 1));
    const shot = await pg.s('Page.captureScreenshot', { format: 'png', captureBeyondViewport: true });
    writeFileSync(join(outDir, `${name}.png`), Buffer.from(shot.data, 'base64'));
    return snap;
  } finally { await pg.close().catch(() => {}); }
}

async function signIn(pg, url) {
  const st = JSON.parse(readFileSync(resolve(storage), 'utf8'));
  if (Array.isArray(st.cookies) && st.cookies.length) {
    await pg.s('Network.setCookies', { cookies: st.cookies.map((c) => ({ name: c.name, value: c.value, domain: c.domain,
      path: c.path || '/', secure: !!c.secure, httpOnly: !!c.httpOnly, sameSite: c.sameSite, expires: c.expires > 0 ? c.expires : undefined })) });
  }
  const origin = new URL(url).origin;
  const ls = (st.origins || []).find((o) => o.origin === origin)?.localStorage || [];
  if (ls.length) {
    await pg.s('Page.navigate', { url: origin });
    await sleep(500);
    await pg.s('Runtime.evaluate', { expression: `(${JSON.stringify(ls)}).forEach(i => localStorage.setItem(i.name, i.value))` });
  }
}

// ---------------------------------------------------------------- serve the mockup over http
let server = null;
async function serveMockup(file) {
  const abs = resolve(file);
  if (!existsSync(abs)) throw new Error('No such mockup: ' + abs);
  const root = dirname(abs);
  const MIME = { '.html': 'text/html; charset=utf-8', '.css': 'text/css', '.js': 'text/javascript', '.mjs': 'text/javascript',
    '.json': 'application/json', '.svg': 'image/svg+xml', '.png': 'image/png', '.jpg': 'image/jpeg', '.webp': 'image/webp',
    '.woff2': 'font/woff2', '.woff': 'font/woff' };
  server = createServer((req, res) => {
    try {
      const f = resolve(join(root, decodeURIComponent(new URL(req.url, 'http://x').pathname)));
      if (f !== root && !f.startsWith(root + sep)) { res.writeHead(403); return res.end(); }
      statSync(f);
      res.writeHead(200, { 'content-type': MIME[extname(f).toLowerCase()] || 'application/octet-stream', 'cache-control': 'no-store' });
      createReadStream(f).pipe(res);
    } catch { res.writeHead(404); res.end(); }
  });
  await new Promise((r) => server.listen(0, '127.0.0.1', r));
  return `http://127.0.0.1:${server.address().port}/${relative(root, abs).split(sep).map(encodeURIComponent).join('/')}`;
}

mkdirSync(outDir, { recursive: true });
const mockUrl = await serveMockup(mockFile);
const cdp = await Cdp.launch();
const sel = anchor.replace(/^#/, '');
const results = [];
try {
  for (const w of widths) {
    const m = await capture(cdp, mockUrl + (sel ? '#' + encodeURIComponent(sel) : ''), sel, w, `${id}-${w}-mockup`);
    const b = await capture(cdp, builtUrl, '', w, `${id}-${w}-built`);
    results.push({ width: w, mockup_texts: m.texts.length, built_texts: b.texts.length, built_overflow_x: b.overflow_x });
  }
} finally { server?.close(); }
console.log(JSON.stringify({ ok: true, id, out: outDir, results }, null, 1));
process.exit(0);
