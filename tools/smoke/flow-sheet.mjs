// Frame-sheet capture for the flow layer (dec.glyph-flow-presence).
//
// A flight is a pure function of one progress value, so it is reviewed by
// pausing the flow clock and seeking: this script starts an action on
// demo/agent.html, steps the progress, and writes one PNG per step.
//
//   bun run dev                      # in another terminal
//   bun tools/smoke/flow-sheet.mjs   # every scenario, into tools/smoke/out/flow/
//   bun tools/smoke/flow-sheet.mjs word rewrite
//
// PW_CHROMIUM names a Chromium binary when Playwright's own is not installed.
// HOLOGLYPH_URL overrides the dev-server base.
import { mkdir } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import { chromium } from 'playwright';

const BASE = process.env.HOLOGLYPH_URL ?? 'http://localhost:5173/hologlyph/';
const OUT = fileURLToPath(new URL('./out/flow/', import.meta.url));
const STEPS = [0.1, 0.22, 0.34, 0.5, 0.62, 0.74, 0.84, 0.93];

/** name -> [start (hash or ?query), action run with the demo hook as `d`, viewport]. */
const SCENARIOS = {
  curtain: ['#home', "await d.go('inbox', 'curtain')"],
  word: ['#home', "await d.go('inbox', 'word')"],
  marquee: ['#inbox', "await d.go('notes', 'marquee')"],
  stream: ['#inbox', "await d.openThread(document.querySelector('[data-thread=\"1\"]'))"],
  pour: ['#notes', "await d.move(document.querySelector('.doc h2'), 'pour')"],
  leap: ['#home', "await d.move(document.querySelector('.card:nth-child(2)'), 'leap')"],
  rewrite: ['#notes', 'await d.rewrite()'],
  via: ['#home', "await d.move(document.querySelector('.card:nth-child(3)'), 'stream', undefined, document.querySelector('.eyebrow'))"],
  light: ['?light', "await d.go('notes', 'word')"],
  phone: ['#notes', "await d.go('focus', 'marquee')", { width: 390, height: 800 }],
};

const wanted = process.argv.slice(2);
const names = wanted.length > 0 ? wanted : Object.keys(SCENARIOS);
const unknown = names.filter((name) => !(name in SCENARIOS));
if (unknown.length > 0) {
  console.error(`Unknown scenario: ${unknown.join(', ')}. Known: ${Object.keys(SCENARIOS).join(', ')}`);
  process.exit(2);
}

await mkdir(OUT, { recursive: true });
const browser = await chromium.launch({
  ...(process.env.PW_CHROMIUM ? { executablePath: process.env.PW_CHROMIUM } : {}),
  args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'],
});
let failed = false;

for (const name of names) {
  const [start, action, viewport = { width: 1280, height: 800 }] = SCENARIOS[name];
  const page = await browser.newPage({ viewport });
  const errors = [];
  page.on('pageerror', (error) => errors.push(error.message));
  await page.goto(`${BASE}agent.html${start}`);
  await page.waitForFunction(() => window.__agentDemo?.ready, null, { timeout: 90_000 });
  await page.waitForTimeout(2500);
  const shot = (label) => page.screenshot({ path: `${OUT}${name}-${label}.png` });
  await shot('000');
  await page.evaluate((source) => {
    const demo = window.__agentDemo;
    demo.agent.engine.flow.setPaused(true);
    window.__flowDone = false;
    new Function('d', `return (async () => { ${source} })()`)(demo).then(() => { window.__flowDone = true; });
  }, action);
  await page.waitForTimeout(700);
  for (const t of STEPS) {
    await page.evaluate((value) => window.__agentDemo.agent.engine.flow.seek(value), t);
    await page.waitForTimeout(900);
    await shot(String(Math.round(t * 100)).padStart(3, '0'));
  }
  await page.evaluate(() => {
    const flow = window.__agentDemo.agent.engine.flow;
    flow.seek(1);
    flow.setPaused(false);
  });
  const landed = await page.waitForFunction(() => window.__flowDone, null, { timeout: 30_000 }).then(() => true, () => false);
  await page.waitForTimeout(1500);
  await shot('100');
  const state = await page.evaluate(() => {
    const flow = window.__agentDemo.agent.engine.flow;
    return { active: flow.active, busy: window.__agentDemo.agent.busy };
  });
  const ok = landed && !state.active && !state.busy && errors.length === 0;
  failed ||= !ok;
  console.log(`${ok ? 'ok  ' : 'FAIL'} ${name}${errors.length ? ` errors: ${errors.join(' | ')}` : ''}${landed ? '' : ' (did not land)'}`);
  await page.close();
}

await browser.close();
console.log(`Frames in ${OUT}`);
process.exit(failed ? 1 : 0);
