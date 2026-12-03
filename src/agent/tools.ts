/**
 * Agent tools: the head, as functions an application's own AI can call.
 *
 * A site that already runs a language model hands it these tool definitions
 * and routes the model's tool calls to `call()`. The model can then walk the
 * head to things on the page, have it speak, turn it into a word, show it
 * working on an element while that element changes, and change screens.
 *
 * The model never names a CSS selector. It names targets, and a target is
 * something the page opted in with `data-agent-target="name"` (or supplied
 * through `targets`). That keeps the surface small enough to describe in a
 * prompt and stops a model from pointing the head at arbitrary DOM.
 */
import type { Expression, FlowStyle } from '../contracts';
import type { Agent, AgentTarget } from './index';

/** A JSON-schema tool definition in the shape the Claude Messages API takes. */
export interface AgentToolDefinition {
  readonly name: string;
  readonly description: string;
  readonly input_schema: {
    readonly type: 'object';
    readonly properties: Record<string, unknown>;
    readonly required: readonly string[];
    readonly additionalProperties: false;
  };
}

/** The same definition in the `function` shape other chat APIs take. */
export interface AgentFunctionDefinition {
  readonly type: 'function';
  readonly function: { readonly name: string; readonly description: string; readonly parameters: AgentToolDefinition['input_schema'] };
}

export interface AgentToolResult {
  readonly ok: boolean;
  /** One line for the model: what happened, or why nothing did. */
  readonly message: string;
}

export interface AgentScreens {
  /** Screen names the model may ask for. */
  readonly names: readonly string[] | (() => readonly string[]);
  /** Show a screen. Runs while the glyphs cover the view. */
  show(name: string): void | Promise<void>;
  /** Where the head sits on a screen. Defaults to the target of the same name. */
  slot?(name: string): AgentTarget | null;
}

export interface AgentToolsOptions {
  /** Named targets beyond those the page marks with `data-agent-target`. */
  readonly targets?: Record<string, AgentTarget> | (() => Record<string, AgentTarget>);
  /** Where marked targets are looked up. Default `document`. */
  readonly root?: ParentNode;
  /** Enables `change_screen`. */
  readonly screens?: AgentScreens;
  /**
   * Named pieces of work the application can do to a target, such as
   * `redraw` for a chart. Enables `work_on`; the head covers the target for
   * as long as the function takes.
   */
  readonly work?: Record<string, { readonly description: string; run(target: Element, detail: string): void | Promise<void> }>;
  /**
   * How `rewrite` changes a target's text. Default sets `textContent`.
   * Supply this to route the edit through the application's own state.
   */
  readonly write?: (target: Element, text: string) => void | Promise<void>;
  /** Tool name prefix. Default `avatar_`. */
  readonly prefix?: string;
}

export interface AgentTools {
  /** Tool definitions for the Claude Messages API `tools` parameter. Re-read them when the page's targets change. */
  definitions(): AgentToolDefinition[];
  /** The same tools in the `function` shape. */
  functions(): AgentFunctionDefinition[];
  /** Names of the targets the model can currently use. */
  targets(): string[];
  /** Run one tool call. Never throws: a failure is a result the model can read. */
  call(name: string, input: unknown): Promise<AgentToolResult>;
}

const MOVE_STYLES: ReadonlyArray<Extract<FlowStyle, 'stream' | 'pour' | 'leap'>> = ['stream', 'pour', 'leap'];
const SCREEN_STYLES: ReadonlyArray<Extract<FlowStyle, 'curtain' | 'marquee' | 'word'>> = ['word', 'curtain', 'marquee'];
const MOODS: readonly Expression[] = ['neutral', 'friendly', 'thinking'];
const MAX_WORD = 24;
const MAX_LINE = 600;

const text = (value: unknown): string => (typeof value === 'string' ? value.trim() : '');
const oneOf = <T extends string>(value: unknown, allowed: readonly T[]): T | undefined =>
  allowed.find((item) => item === value);

export function createAgentTools(agent: Agent, options: AgentToolsOptions = {}): AgentTools {
  const prefix = options.prefix ?? 'avatar_';
  const root = (): ParentNode | null => options.root ?? (typeof document !== 'undefined' ? document : null);

  const extra = (): Record<string, AgentTarget> =>
    (typeof options.targets === 'function' ? options.targets() : options.targets) ?? {};

  const marked = (): Map<string, Element> => {
    const found = new Map<string, Element>();
    const scope = root();
    if (!scope) return found;
    for (const element of scope.querySelectorAll('[data-agent-target]')) {
      const name = element.getAttribute('data-agent-target')?.trim();
      // Hidden screens keep their targets in the DOM; only offer what is laid out.
      if (!name || found.has(name)) continue;
      const box = element.getBoundingClientRect();
      if (box.width > 0 && box.height > 0) found.set(name, element);
    }
    return found;
  };

  const targetNames = (): string[] => [...new Set([...Object.keys(extra()), ...marked().keys()])];

  const resolve = (name: string): AgentTarget | null => extra()[name] ?? marked().get(name) ?? null;

  const elementOf = (target: AgentTarget | null): Element | null => {
    const value = typeof target === 'function' ? target() : target;
    return typeof Element !== 'undefined' && value instanceof Element ? value : null;
  };

  const screenNames = (): readonly string[] => {
    const names = options.screens?.names;
    return (typeof names === 'function' ? names() : names) ?? [];
  };

  const define = (
    name: string,
    description: string,
    properties: Record<string, unknown>,
    required: readonly string[],
  ): AgentToolDefinition => ({
    name: prefix + name,
    description,
    input_schema: { type: 'object', properties, required, additionalProperties: false },
  });

  const definitions = (): AgentToolDefinition[] => {
    const names = targetNames();
    const target = { type: 'string', enum: names, description: 'A named place on the page.' };
    const tools: AgentToolDefinition[] = [];
    if (names.length > 0) {
      tools.push(define(
        'move_to',
        'Move the avatar to a named place on the page. It dissolves into a stream of letters, travels, and re-forms there. Use it to draw attention to what you are talking about.',
        {
          target,
          style: { type: 'string', enum: MOVE_STYLES, description: 'stream: a ribbon. pour: falls and gathers. leap: an arc. Default stream.' },
          via: { type: 'string', enum: names, description: 'Optional place to thread through on the way.' },
        },
        ['target'],
      ));
      tools.push(define(
        'rewrite',
        'Replace the text of a named place while the avatar visibly works on it: its letters cover the text, the text changes underneath, and the avatar re-forms.',
        { target, text: { type: 'string', description: 'The new text.' } },
        ['target', 'text'],
      ));
    }
    const work = options.work ?? {};
    const jobs = Object.keys(work);
    if (names.length > 0 && jobs.length > 0) {
      tools.push(define(
        'work_on',
        `Have the avatar visibly work on a named place while the application changes it. Jobs: ${jobs.map((job) => `${job} (${work[job]?.description ?? ''})`).join('; ')}.`,
        {
          target,
          job: { type: 'string', enum: jobs },
          detail: { type: 'string', description: 'Anything the job needs to know, in plain words.' },
        },
        ['target', 'job'],
      ));
    }
    tools.push(define(
      'say',
      'Speak a short line aloud through the avatar, lips in time. Keep it to a sentence or two.',
      { text: { type: 'string' } },
      ['text'],
    ));
    tools.push(define(
      'show_text',
      `Turn the avatar into a word or short phrase for a moment: its letters spell the text across the view, hold, then re-form the avatar. At most ${MAX_WORD} characters.`,
      {
        text: { type: 'string' },
        seconds: { type: 'number', description: 'How long the text is held. Default 1.2.' },
        within: { type: 'string', enum: names, description: 'Optional place to confine the text to.' },
      },
      ['text'],
    ));
    tools.push(define(
      'set_mood',
      'Set the avatar\'s facial expression.',
      { mood: { type: 'string', enum: MOODS } },
      ['mood'],
    ));
    const screens = screenNames();
    if (options.screens && screens.length > 0) {
      tools.push(define(
        'change_screen',
        'Change which screen of the application is showing. The avatar\'s letters cover the view, the screen changes underneath, and the avatar re-forms in its place on the new screen.',
        {
          screen: { type: 'string', enum: screens },
          style: { type: 'string', enum: SCREEN_STYLES, description: 'word: spells the screen name. curtain: a wall of letters. marquee: a band. Default word.' },
        },
        ['screen'],
      ));
    }
    return tools;
  };

  const fail = (message: string): AgentToolResult => ({ ok: false, message });
  const done = (message: string): AgentToolResult => ({ ok: true, message });

  const run = async (name: string, input: Record<string, unknown>): Promise<AgentToolResult> => {
    const known = (): string => `Known places: ${targetNames().join(', ') || 'none'}.`;
    switch (name) {
      case 'move_to': {
        const where = text(input.target);
        const target = resolve(where);
        if (!target) return fail(`No place called "${where}". ${known()}`);
        const via = resolve(text(input.via));
        const style = oneOf(input.style, MOVE_STYLES);
        await agent.flowTo(target, { ...(style ? { style } : {}), ...(via ? { via } : {}) });
        return done(`The avatar is now at "${where}".`);
      }
      case 'rewrite': {
        const where = text(input.target);
        const element = elementOf(resolve(where));
        if (!element) return fail(`No place called "${where}" that holds text. ${known()}`);
        if (typeof input.text !== 'string') return fail('`text` must be a string.');
        const next = input.text;
        const write = options.write ?? ((node: Element, value: string) => { node.textContent = value; });
        await agent.workOn(element, () => write(element, next));
        return done(`Rewrote "${where}".`);
      }
      case 'work_on': {
        const where = text(input.target);
        const element = elementOf(resolve(where));
        if (!element) return fail(`No place called "${where}". ${known()}`);
        const job = options.work?.[text(input.job)];
        if (!job) return fail(`No job called "${text(input.job)}". Jobs: ${Object.keys(options.work ?? {}).join(', ') || 'none'}.`);
        await agent.workOn(element, () => job.run(element, text(input.detail)));
        return done(`Finished "${text(input.job)}" on "${where}".`);
      }
      case 'say': {
        const line = text(input.text).slice(0, MAX_LINE);
        if (!line) return fail('`text` is empty.');
        await agent.say(line);
        return done('Said.');
      }
      case 'show_text': {
        const word = text(input.text).replace(/\s+/g, ' ').slice(0, MAX_WORD);
        if (!word) return fail('`text` is empty.');
        const seconds = typeof input.seconds === 'number' && Number.isFinite(input.seconds)
          ? Math.min(6, Math.max(0.2, input.seconds))
          : undefined;
        const within = resolve(text(input.within));
        await agent.spell(word, { ...(seconds !== undefined ? { seconds } : {}), ...(within ? { within } : {}) });
        return done(`Showed "${word}".`);
      }
      case 'set_mood': {
        const mood = oneOf(input.mood, MOODS);
        if (!mood) return fail(`Unknown mood. Moods: ${MOODS.join(', ')}.`);
        agent.engine.setEmotion(mood);
        return done(`Mood is ${mood}.`);
      }
      case 'change_screen': {
        const screens = options.screens;
        const screen = text(input.screen);
        if (!screens || !screenNames().includes(screen)) {
          return fail(`No screen called "${screen}". Screens: ${screenNames().join(', ') || 'none'}.`);
        }
        const style = oneOf(input.style, SCREEN_STYLES) ?? 'word';
        // The new screen's slot only exists once it is shown, so it is looked up lazily.
        const to: AgentTarget = () => {
          const slot = screens.slot?.(screen) ?? resolve(screen);
          const value = typeof slot === 'function' ? slot() : slot;
          return value ?? null;
        };
        await agent.transition(() => screens.show(screen), { to, style, label: screen.toUpperCase().slice(0, MAX_WORD) });
        return done(`Now showing "${screen}". ${known()}`);
      }
      default:
        return fail(`Unknown tool "${prefix}${name}".`);
    }
  };

  return {
    definitions,
    functions: () => definitions().map((tool) => ({
      type: 'function' as const,
      function: { name: tool.name, description: tool.description, parameters: tool.input_schema },
    })),
    targets: targetNames,
    async call(name, input) {
      if (!name.startsWith(prefix)) return fail(`Unknown tool "${name}".`);
      if (agent.busy) return fail('The avatar is still moving. Wait for the previous call to finish.');
      const fields = input && typeof input === 'object' ? input as Record<string, unknown> : {};
      try {
        return await run(name.slice(prefix.length), fields);
      } catch (error) {
        return fail(error instanceof Error ? error.message : String(error));
      }
    },
  };
}
