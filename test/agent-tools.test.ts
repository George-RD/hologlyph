import { beforeEach, describe, expect, it } from 'vitest';
import type { Agent } from '../src/agent/index';
import { createAgentTools } from '../src/agent/tools';

interface Call {
  readonly method: string;
  readonly args: unknown[];
}

function fakeAgent(): { agent: Agent; calls: Call[]; state: { busy: boolean; mood: string } } {
  const calls: Call[] = [];
  const state = { busy: false, mood: 'neutral' };
  const log = (method: string) => async (...args: unknown[]): Promise<void> => {
    calls.push({ method, args });
  };
  const agent = {
    engine: { setEmotion: (mood: string) => { state.mood = mood; } },
    get busy() { return state.busy; },
    flowTo: log('flowTo'),
    say: log('say'),
    spell: log('spell'),
    async workOn(target: unknown, work: () => void | Promise<void>) {
      calls.push({ method: 'workOn', args: [target] });
      await work();
    },
    async transition(swap: () => void | Promise<void>, options: unknown) {
      calls.push({ method: 'transition', args: [options] });
      await swap();
    },
  } as unknown as Agent;
  return { agent, calls, state };
}

function place(name: string, laidOut = true): HTMLElement {
  const element = document.createElement('p');
  element.setAttribute('data-agent-target', name);
  element.textContent = `old ${name}`;
  element.getBoundingClientRect = () => ({ width: laidOut ? 10 : 0, height: laidOut ? 10 : 0 }) as DOMRect;
  document.body.appendChild(element);
  return element;
}

describe('agent tools', () => {
  beforeEach(() => {
    document.body.innerHTML = '';
  });

  it('offers only laid-out, opted-in places, by name', () => {
    place('summary');
    place('hidden', false);
    const tools = createAgentTools(fakeAgent().agent, { targets: { corner: { left: 0, top: 0, width: 5, height: 5 } } });
    expect(tools.targets().sort()).toEqual(['corner', 'summary']);
    const move = tools.definitions().find((tool) => tool.name === 'avatar_move_to');
    const offered = move?.input_schema.properties.target as { enum: string[] } | undefined;
    expect([...(offered?.enum ?? [])].sort()).toEqual(['corner', 'summary']);
  });

  it('leaves out tools that have nothing to act on', () => {
    const names = createAgentTools(fakeAgent().agent).definitions().map((tool) => tool.name);
    expect(names).toEqual(['avatar_say', 'avatar_show_text', 'avatar_set_mood']);
  });

  it('mirrors every definition in the function shape', () => {
    place('summary');
    const tools = createAgentTools(fakeAgent().agent);
    const functions = tools.functions();
    expect(functions.map((entry) => entry.function.name)).toEqual(tools.definitions().map((tool) => tool.name));
    expect(functions.every((entry) => entry.type === 'function' && entry.function.parameters.type === 'object')).toBe(true);
  });

  it('moves to a named place, threading through another', async () => {
    const summary = place('summary');
    const title = place('title');
    const { agent, calls } = fakeAgent();
    const result = await createAgentTools(agent).call('avatar_move_to', { target: 'summary', style: 'leap', via: 'title' });
    expect(result.ok).toBe(true);
    expect(calls).toEqual([{ method: 'flowTo', args: [summary, { style: 'leap', via: title }] }]);
  });

  it('answers an unknown place with the places there are, and does nothing', async () => {
    place('summary');
    const { agent, calls } = fakeAgent();
    const result = await createAgentTools(agent).call('avatar_move_to', { target: '#app > div' });
    expect(result.ok).toBe(false);
    expect(result.message).toContain('summary');
    expect(calls).toEqual([]);
  });

  it('rewrites text under cover of the avatar, through the host writer when given', async () => {
    const summary = place('summary');
    const { agent, calls } = fakeAgent();
    await createAgentTools(agent).call('avatar_rewrite', { target: 'summary', text: 'new words' });
    expect(calls[0]?.method).toBe('workOn');
    expect(summary.textContent).toBe('new words');
    const written: string[] = [];
    await createAgentTools(agent, { write: (_node, text) => { written.push(text); } })
      .call('avatar_rewrite', { target: 'summary', text: 'via state' });
    expect(written).toEqual(['via state']);
    expect(summary.textContent).toBe('new words');
  });

  it('runs a host job on a place', async () => {
    const chart = place('chart');
    const seen: Array<[Element, string]> = [];
    const { agent } = fakeAgent();
    const tools = createAgentTools(agent, { work: { redraw: { description: 'redraw the chart', run: (el, detail) => { seen.push([el, detail]); } } } });
    expect(tools.definitions().some((tool) => tool.name === 'avatar_work_on')).toBe(true);
    expect((await tools.call('avatar_work_on', { target: 'chart', job: 'redraw', detail: 'by month' })).ok).toBe(true);
    expect(seen).toEqual([[chart, 'by month']]);
    expect((await tools.call('avatar_work_on', { target: 'chart', job: 'explode' })).ok).toBe(false);
  });

  it('speaks, spells and sets a mood, clamping what a model sends', async () => {
    const { agent, calls, state } = fakeAgent();
    const tools = createAgentTools(agent);
    await tools.call('avatar_say', { text: '  hello  ' });
    await tools.call('avatar_show_text', { text: 'x'.repeat(80), seconds: 999 });
    await tools.call('avatar_set_mood', { mood: 'thinking' });
    expect(calls[0]).toEqual({ method: 'say', args: ['hello'] });
    expect(calls[1]).toEqual({ method: 'spell', args: ['x'.repeat(24), { seconds: 6 }] });
    expect(state.mood).toBe('thinking');
    expect((await tools.call('avatar_set_mood', { mood: 'furious' })).ok).toBe(false);
    expect((await tools.call('avatar_say', { text: '' })).ok).toBe(false);
  });

  it('changes screen only to a screen the host listed', async () => {
    const shown: string[] = [];
    const { agent, calls } = fakeAgent();
    const tools = createAgentTools(agent, { screens: { names: ['home', 'inbox'], show: (name) => { shown.push(name); } } });
    expect((await tools.call('avatar_change_screen', { screen: 'inbox' })).ok).toBe(true);
    expect(shown).toEqual(['inbox']);
    expect((calls[0]?.args[0] as { label: string; style: string })).toMatchObject({ label: 'INBOX', style: 'word' });
    expect((await tools.call('avatar_change_screen', { screen: 'admin' })).ok).toBe(false);
    expect(shown).toEqual(['inbox']);
  });

  it('never throws: busy, unknown tools and host failures come back as results', async () => {
    place('summary');
    const { agent, state } = fakeAgent();
    const tools = createAgentTools(agent, { write: () => { throw new Error('store rejected the edit'); } });
    expect((await tools.call('something_else', {})).ok).toBe(false);
    expect((await tools.call('avatar_fly', {})).ok).toBe(false);
    expect((await tools.call('avatar_rewrite', { target: 'summary', text: 'x' })).message).toBe('store rejected the edit');
    state.busy = true;
    expect((await tools.call('avatar_say', { text: 'hi' })).message).toContain('still moving');
    expect((await tools.call('avatar_say', null)).ok).toBe(false);
  });
});
