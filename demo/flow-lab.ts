// Undeployed review page for the flow layer: three slots, every style, and a
// scrub hook so a flight can be inspected frame by frame.
import { createAgent } from '../src/agent/index.js';
import type { FlowStyle } from '../src/contracts.js';

const agent = createAgent();
const slots = ['a', 'b', 'c'].map((id) => document.getElementById(id) as HTMLElement);
const bar = document.getElementById('bar') as HTMLElement;
let at = 0;

agent.engine.on('error', (error) => console.error(error));
await agent.mount();
agent.dock(slots[0] as HTMLElement);

for (const style of ['stream', 'pour', 'leap', 'curtain', 'marquee'] as FlowStyle[]) {
  const button = document.createElement('button');
  button.textContent = style;
  button.addEventListener('click', () => {
    at = (at + 1) % slots.length;
    void agent.flowTo(slots[at] as HTMLElement, { style });
  });
  bar.append(button);
}

const review = {
  agent,
  slots,
  ready: true,
  /** Begin a paused flight to a slot; drive it with `agent.engine.flow.seek`. */
  begin(slot: number, style: FlowStyle): void {
    agent.engine.flow.setPaused(true);
    void agent.flowTo(slots[slot] as HTMLElement, { style, anticipate: false });
  },
};
(window as unknown as { __flowLab: typeof review }).__flowLab = review;
