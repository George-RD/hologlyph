/**
 * Agent demo: a small mock application whose assistant is one resident head.
 *
 * Every screen reserves a slot for it somewhere different. Changing screens
 * is `agent.transition()`: the head breaks into its glyphs, they cover the
 * view while the screen swaps underneath, and the head re-forms in the new
 * screen's slot. Within a screen, `agent.flowTo()` carries it between things.
 */
import { createAgent, createAgentTools } from '../src/agent/index.js';
import type { FlowStyle } from '../src/contracts.js';

type ScreenName = 'home' | 'inbox' | 'notes' | 'focus';
type ScreenStyle = 'curtain' | 'marquee' | 'word';
type MoveStyle = Extract<FlowStyle, 'stream' | 'pour' | 'leap'>;

const LINES: Record<ScreenName, string> = {
  home: 'I read everything overnight. Start with the inbox.',
  inbox: 'Two of these need you. Pick one and I will draft it.',
  notes: 'Section three is the weak one. Point me at it.',
  focus: 'I will keep watch from down here.',
};

function need<T extends Element>(selector: string, root: ParentNode = document): T {
  const node = root.querySelector<T>(selector);
  if (!node) throw new Error(`Agent demo: missing ${selector}`);
  return node;
}

const screens = new Map<ScreenName, HTMLElement>();
for (const section of document.querySelectorAll<HTMLElement>('[data-screen]')) {
  screens.set(section.dataset.screen as ScreenName, section);
}
const slotOf = (name: ScreenName): HTMLElement => need(`[data-agent-slot="${name}"]`);
const screenStyle = need<HTMLSelectElement>('#screenStyle');
const moveStyle = need<HTMLSelectElement>('#moveStyle');

const agent = createAgent();
let current: ScreenName = 'home';
let screenTurn = 0;
let moveTurn = 0;
let typing = 0;

function nextScreenStyle(): ScreenStyle {
  if (screenStyle.value !== 'auto') return screenStyle.value as ScreenStyle;
  return (['word', 'curtain', 'marquee'] as const)[screenTurn++ % 3] ?? 'curtain';
}

function nextMoveStyle(): MoveStyle {
  if (moveStyle.value !== 'auto') return moveStyle.value as MoveStyle;
  return (['stream', 'pour', 'leap'] as const)[moveTurn++ % 3] ?? 'stream';
}

/** Type a line into the screen's caption and move the lips to it. */
function say(name: ScreenName, line: string, aloud = true): void {
  const target = need<HTMLElement>(`[data-says="${name}"]`);
  window.clearInterval(typing);
  let shown = 0;
  target.textContent = '';
  typing = window.setInterval(() => {
    shown += 2;
    target.textContent = line.slice(0, shown);
    if (shown >= line.length) window.clearInterval(typing);
  }, 24);
  if (aloud) void agent.engine.speak(line);
}

/** Put the page in the state a screen starts from. */
function show(name: ScreenName): void {
  for (const [key, section] of screens) section.hidden = key !== name;
  for (const button of document.querySelectorAll<HTMLElement>('.rail [data-go]')) {
    if (button.dataset.go === name) button.setAttribute('aria-current', 'page');
    else button.removeAttribute('aria-current');
  }
  for (const thread of document.querySelectorAll('.thread.open')) thread.classList.remove('open');
  for (const para of document.querySelectorAll('.doc p.marked')) para.classList.remove('marked');
  for (const caption of document.querySelectorAll<HTMLElement>('[data-says]')) caption.textContent = '';
  current = name;
  history.replaceState(null, '', `#${name}`);
}

async function go(name: ScreenName, style: ScreenStyle = nextScreenStyle()): Promise<void> {
  if (name === current || agent.busy || !screens.has(name)) return;
  agent.engine.speech.cancel();
  await agent.transition(() => show(name), { to: slotOf(name), style, label: name.toUpperCase() });
  say(name, LINES[name]);
}

async function move(
  target: HTMLElement,
  style: MoveStyle = nextMoveStyle(),
  padding?: number,
  via?: HTMLElement,
): Promise<void> {
  if (agent.busy) return;
  agent.engine.speech.cancel();
  await agent.flowTo(target, { style, ...(padding !== undefined ? { padding } : {}), ...(via ? { via } : {}) });
}

// --- navigation --------------------------------------------------------------

for (const control of document.querySelectorAll<HTMLElement>('[data-go]')) {
  control.addEventListener('click', () => void go(control.dataset.go as ScreenName));
}

// --- inbox: the head goes to sit beside the conversation it is drafting -----

async function openThread(thread: HTMLElement): Promise<void> {
  if (agent.busy) return;
  const wasOpen = thread.classList.contains('open');
  for (const other of document.querySelectorAll('.thread.open')) other.classList.remove('open');
  if (wasOpen) {
    await move(slotOf('inbox'));
    say('inbox', LINES.inbox);
    return;
  }
  thread.classList.add('open');
  await move(need<HTMLElement>('[data-thread-slot]', thread), undefined, 0);
  say('inbox', 'Drafted. Edit it or send it as it stands.');
}

for (const thread of document.querySelectorAll<HTMLElement>('.thread')) {
  thread.addEventListener('click', () => void openThread(thread));
}

// --- notes: the head leaves its panel to stand beside a paragraph -----------

const paraSlot = need<HTMLElement>('[data-para-slot]');

async function visit(which: string): Promise<void> {
  if (agent.busy) return;
  for (const para of document.querySelectorAll('.doc p.marked')) para.classList.remove('marked');
  if (which === 'home') {
    // Home the long way: threaded through the gap under the title.
    await move(slotOf('notes'), 'stream', undefined, need<HTMLElement>('#notesTitle'));
    say('notes', LINES.notes);
    return;
  }
  const para = need<HTMLElement>(`[data-para="${which}"]`);
  const notes = need<HTMLElement>('[data-screen="notes"]');
  para.classList.add('marked');
  const box = para.getBoundingClientRect();
  const frame = notes.getBoundingClientRect();
  paraSlot.hidden = false;
  paraSlot.style.left = `${box.left - frame.left + notes.scrollLeft + 4}px`;
  paraSlot.style.top = `${box.top - frame.top + notes.scrollTop + (box.height - paraSlot.offsetHeight) / 2}px`;
  await move(paraSlot, undefined, 0);
  say('notes', which === '2' ? 'This one. It lists excuses; say what changes.' : 'Good. Lead with this, it is your finding.');
}

/**
 * The head rewrites a paragraph: its glyphs cover just that paragraph, the
 * text changes underneath them, and it re-forms beside its work.
 */
const REWRITE =
  'Section three: on the next visit we sound each northern site twice, a week apart, and calibrate against a hand-lead line. '
  + 'The comparison table below sets this year against last, site by site.';

async function rewrite(): Promise<void> {
  if (agent.busy) return;
  const para = need<HTMLElement>('[data-para="2"]');
  agent.engine.speech.cancel();
  for (const marked of document.querySelectorAll('.doc p.marked')) marked.classList.remove('marked');
  await agent.transition(() => {
    para.textContent = REWRITE;
    para.classList.add('rewritten');
  }, { cover: para, to: slotOf('notes'), duration: 2.4 });
  say('notes', 'Rewritten. It says what changes now.');
}

need<HTMLElement>('[data-rewrite]').addEventListener('click', () => void rewrite());

for (const button of document.querySelectorAll<HTMLElement>('[data-visit]')) {
  button.addEventListener('click', () => void visit(button.dataset.visit ?? 'home'));
}

// --- chart: something to work on that is not text --------------------------------

const bars = need<SVGGElement>('[data-bars]');
const chartCaption = need<HTMLElement>('[data-chart-caption]');
const THIS_YEAR = [34, 52, 41, 66, 58];
const LAST_YEAR = [30, 47, 44, 39, 36];

function drawChart(compare: boolean): void {
  const SVG = 'http://www.w3.org/2000/svg';
  bars.replaceChildren();
  THIS_YEAR.forEach((value, i) => {
    const slot = 300 / THIS_YEAR.length;
    const width = compare ? slot * 0.3 : slot * 0.6;
    const series = compare ? [LAST_YEAR[i] ?? 0, value] : [value];
    series.forEach((height, k) => {
      const bar = document.createElementNS(SVG, 'rect');
      bar.setAttribute('x', String(i * slot + slot * 0.2 + k * width));
      bar.setAttribute('y', String(88 - height));
      bar.setAttribute('width', String(width - 2));
      bar.setAttribute('height', String(height));
      bar.setAttribute('rx', '2');
      if (k === series.length - 1) bar.classList.add('now');
      bars.appendChild(bar);
    });
  });
  chartCaption.textContent = compare
    ? 'Depth readings by site: last year (grey) against this year'
    : 'Depth readings by site, this year';
}
drawChart(false);

// --- tools: the head as functions an application's own model can call -----------
//
// This is the whole integration a site needs. `tools.definitions()` goes to the
// model with the conversation; each tool call it makes comes back to
// `tools.call()`. Here a fixed script stands in for the model.

const tools = createAgentTools(agent, {
  screens: {
    names: [...screens.keys()],
    show: (name) => show(name as ScreenName),
    slot: (name) => slotOf(name as ScreenName),
  },
  work: {
    compare: {
      description: 'redraw the chart as this year against last year',
      run: () => new Promise<void>((resolve) => {
        // Stand in for work that takes a while; the head stays on it throughout.
        window.setTimeout(() => {
          drawChart(true);
          resolve();
        }, 1400);
      }),
    },
  },
});

const SCRIPT: ReadonlyArray<readonly [string, Record<string, unknown>]> = [
  ['avatar_say', { text: 'Let me tidy up the field report.' }],
  ['avatar_change_screen', { screen: 'notes', style: 'word' }],
  ['avatar_move_to', { target: 'paragraph-three', style: 'stream' }],
  ['avatar_rewrite', { target: 'paragraph-three', text: REWRITE }],
  ['avatar_work_on', { target: 'chart', job: 'compare', detail: 'this year against last' }],
  ['avatar_show_text', { text: 'DONE', seconds: 0.9 }],
  ['avatar_move_to', { target: 'notes', style: 'leap', via: 'report-title' }],
];

const callLog = need<HTMLOListElement>('[data-calls]');

async function runScript(script = SCRIPT): Promise<void> {
  if (agent.busy) return;
  callLog.hidden = false;
  callLog.replaceChildren();
  for (const [name, input] of script) {
    const line = document.createElement('li');
    line.className = 'live';
    line.textContent = `${name}(${JSON.stringify(input)})`;
    callLog.appendChild(line);
    while (callLog.children.length > 5) callLog.firstElementChild?.remove();
    const result = await tools.call(name, input);
    line.className = result.ok ? '' : 'failed';
    if (!result.ok) line.textContent += `  -> ${result.message}`;
    current = [...screens.entries()].find(([, section]) => !section.hidden)?.[0] ?? current;
  }
}

need<HTMLElement>('[data-script]').addEventListener('click', () => void runScript());

/**
 * Lip-sync to sound alone, as a voice agent would supply it. A synthesised
 * run of vowel-like tones stands in for the voice; it is analysed, not played.
 */
function voiceTest(seconds = 3): () => void {
  const context = agent.engine.audio.context ?? new AudioContext();
  const out = context.createGain();
  const stop = agent.lipSync(out);
  const now = context.currentTime;
  // Rough vowel centres: ah, ee, oh, oo, with gaps between as between words.
  const centres = [1250, 2300, 800, 400];
  const step = 0.38;
  for (let i = 0; i * step < seconds; i++) {
    const gain = context.createGain();
    gain.gain.setValueAtTime(0, now + i * step);
    gain.gain.linearRampToValueAtTime(0.5, now + i * step + 0.04);
    gain.gain.linearRampToValueAtTime(0, now + i * step + step * 0.75);
    gain.connect(out);
    const centre = centres[i % centres.length] ?? 1000;
    for (const ratio of [0.8, 1, 1.2]) {
      const voice = context.createOscillator();
      voice.type = 'sawtooth';
      voice.frequency.value = centre * ratio;
      voice.connect(gain);
      voice.start(now + i * step);
      voice.stop(now + i * step + step);
    }
  }
  window.setTimeout(stop, seconds * 1000 + 300);
  return stop;
}

// --- boot ----------------------------------------------------------------------

agent.engine.on('error', (error) => {
  // A cancelled or unavailable speech synthesiser is routine here: every move
  // cuts the previous line short. Anything else is worth seeing.
  if (error.message === 'synthesis-failed') return;
  console.error('[hologlyph]', error);
});
// `?light` flips the mock application to a light theme, to see the glyph ink adapt.
if (new URLSearchParams(location.search).has('light')) document.documentElement.classList.add('light');
const initial = location.hash.slice(1) as ScreenName;
if (screens.has(initial)) show(initial);
await agent.mount();
agent.dock(slotOf(current));
say(current, LINES[current], false);

// Demo-only hook for headless review; the library never sets window globals.
const review = { agent, tools, go, move, visit, rewrite, openThread, slotOf, runScript, voiceTest, ready: true };
(window as unknown as { __agentDemo: typeof review }).__agentDemo = review;
