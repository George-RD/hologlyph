/**
 * The live Rive head as tools an application's own AI can call, in the shape
 * of `createAgentTools` (src/agent/tools.ts), and as a mouth any voice agent
 * can move. Nothing here knows about Rive: it writes named values through a
 * port, which in a page is a few lines over the runtime's view model instance.
 */
export interface HeadPort {
  /** Write a property of the Head view model, such as `be` or `mouth/aa`. */
  set(path: string, value: string | number | boolean): void;
  /** Read `phase`: held, leaving, loose, arriving or travelling. */
  phase(): string;
}

/** A place on the stage: centre as a share of its width and height, size as a share of its height. */
export interface HeadPlace { readonly x: number; readonly y: number; readonly size: number }

export interface HeadToolsOptions {
  /** Places the model may name. A function is re-read on every call, for places that move. */
  readonly places: Record<string, HeadPlace> | (() => Record<string, HeadPlace>);
  /** How long to wait for the head to arrive before saying so. Default 12000. */
  readonly timeoutMs?: number;
  readonly wait?: (ms: number) => Promise<void>;
}

const WEATHER = ['wind', 'storm', 'water'] as const;
const FORMS = ['face', ...WEATHER, 'listen', 'think'] as const;
const MOODS = ['calm', 'warm', 'curious', 'serious', 'surprised', 'concerned', 'playful'] as const;
const VISEMES = ['sil', 'aa', 'ee', 'ih', 'oh', 'ou', 'pp', 'ff', 'th', 'dd', 'kk', 'ch', 'ss', 'nn', 'rr'] as const;

export interface HeadToolResult { readonly ok: boolean; readonly message: string }

export function createHeadTools(port: HeadPort, options: HeadToolsOptions) {
  const wait = options.wait ?? ((ms: number) => new Promise<void>((done) => setTimeout(done, ms)));
  const places = (): Record<string, HeadPlace> => (typeof options.places === 'function' ? options.places() : options.places);
  const tool = (name: string, description: string, properties: Record<string, unknown>, required: readonly string[]) =>
    ({ name: `avatar_${name}`, description, input_schema: { type: 'object' as const, properties, required, additionalProperties: false as const } });
  const pick = <T extends string>(value: unknown, from: readonly T[]): T | undefined => from.find((item) => item === value);

  const put = (place: HeadPlace): void => {
    port.set('x', place.x);
    port.set('y', place.y);
    port.set('size', place.size);
  };
  /** Wait for the head to set off, then to get there. */
  const settle = async (goal: 'held' | 'loose'): Promise<boolean> => {
    const step = 50;
    let left = options.timeoutMs ?? 12000;
    for (let grace = 400; grace > 0 && port.phase() === goal; grace -= step) await wait(step);
    for (; left > 0; left -= step) {
      if (port.phase() === goal) return true;
      await wait(step);
    }
    return false;
  };

  return {
    definitions: () => [
      tool('go_to', 'Travel to a named place: the head comes apart into letters, flies there and re-forms.', {
        place: { type: 'string', enum: Object.keys(places()) },
        as: { type: 'string', enum: WEATHER, description: 'wind arcs over, water pours under, storm goes nearly straight. Default wind.' },
      }, ['place']),
      tool('become', 'Change what the avatar is. face: ready to talk. listen: an orb that answers sound. think: a turning galaxy. wind, storm, water: the head let go into weather.', {
        form: { type: 'string', enum: FORMS },
        through: { type: 'string', enum: WEATHER, description: 'Weather to pass through on the way.' },
      }, ['form']),
      tool('set_mood', 'Set the expression.', { mood: { type: 'string', enum: MOODS } }, ['mood']),
      tool('look', 'Look towards a side of the screen. 0, 0 is the person.', { x: { type: 'number', minimum: -1, maximum: 1 }, y: { type: 'number', minimum: -1, maximum: 1 } }, ['x', 'y']),
    ],

    /** Run one tool call. Never throws: a failure is a result the model can read. */
    async call(name: string, input: unknown): Promise<HeadToolResult> {
      const given = (input && typeof input === 'object' ? input : {}) as Record<string, unknown>;
      const fail = (message: string): HeadToolResult => ({ ok: false, message });
      const late = fail('The avatar is still on its way.');
      if (name === 'avatar_go_to') {
        const known = places();
        const where = typeof given.place === 'string' && Object.hasOwn(known, given.place) ? known[given.place] : undefined;
        if (!where) return fail(`No such place. Places: ${Object.keys(known).join(', ')}.`);
        port.set('via', pick(given.as, WEATHER) ?? 'wind');
        port.set('be', 'face');
        put(where);
        return (await settle('held')) ? { ok: true, message: `Now at "${String(given.place)}".` } : late;
      }
      if (name === 'avatar_become') {
        const form = pick(given.form, FORMS);
        if (!form) return fail(`No such form. Forms: ${FORMS.join(', ')}.`);
        port.set('via', pick(given.through, WEATHER) ?? 'auto');
        port.set('be', form);
        return (await settle(form === 'face' ? 'held' : 'loose')) ? { ok: true, message: `Now ${form}.` } : late;
      }
      if (name === 'avatar_set_mood') {
        const mood = pick(given.mood, MOODS);
        if (!mood) return fail(`No such mood. Moods: ${MOODS.join(', ')}.`);
        port.set('mood', mood);
        return { ok: true, message: `Mood is ${mood}.` };
      }
      if (name === 'avatar_look') {
        const { x, y } = given;
        if (typeof x !== 'number' || typeof y !== 'number' || !Number.isFinite(x + y)) return fail('`x` and `y` must be numbers from -1 to 1.');
        port.set('lookX', x);
        port.set('lookY', y);
        return { ok: true, message: 'Looking there.' };
      }
      return fail(`Unknown tool "${name}".`);
    },

    /**
     * One moment of speech, as often as the voice agent can give it. Takes the
     * `viseme_*` weights that `SpectralLipSync` or any viseme source gives.
     * If calls stop, the head closes its mouth by itself within a third of a second.
     */
    speak(weights: Record<string, number>, energy: number): void {
      for (const viseme of VISEMES) port.set(`mouth/${viseme}`, weights[`viseme_${viseme}`] ?? 0);
      port.set('voice', energy);
    },
  };
}
