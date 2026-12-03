/**
 * Agent demo: a small mock application whose assistant is one resident head.
 *
 * Every screen reserves a slot for it somewhere different. Changing screens
 * is `agent.transition()`: the head breaks into its glyphs, they cover the
 * view while the screen swaps underneath, and the head re-forms in the new
 * screen's slot. Within a screen, `agent.flowTo()` carries it between things.
 */
import { createAgent } from '../src/agent/index.js';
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
const review = { agent, go, move, visit, rewrite, openThread, slotOf, ready: true };
(window as unknown as { __agentDemo: typeof review }).__agentDemo = review;
