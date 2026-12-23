import { reactive, ref, type Ref } from 'vue';

/**
 * Declares one site mode. Every mode is a shared on/off flag; persistence, a system-preference
 * fallback and a root-element class are optional and driven entirely by this declaration.
 */
interface ModeDefinition {
  /**
   * Initial state on a fresh load before storage or the system preference applies. Default: off.
   */
  defaultActive?: boolean;
  /**
   * When set, the mode is saved under `key` and restored on the next load. Omit: not persisted.
   */
  persist?: {
    key: string;
    /**
     * Stored value while the mode is active.
     */
    active: string;
    /**
     * Stored value while the mode is inactive.
     */
    inactive: string;
  };
  /**
   * Media query that turns the mode on when nothing valid is saved.
   */
  systemActiveQuery?: string;
  /**
   * Class on `<html>` added while the mode is active and removed while it is inactive. The
   * machinery only toggles the class; CSS decides what it looks like.
   */
  className?: string;
}

/**
 * Every site mode, declared once. Add a mode by adding an entry here and calling `useMode` with its
 * name; no new hook is needed.
 */
const MODES = {
  /**
   * Detailed view. Not persisted: every fresh load starts in the simple view. Adds `detail` to
   * `<html>`; detail-only elements are hidden by default and shown by CSS under `.detail`. Turning
   * it off runs the hooks registered with `onModeHook('detailed', 'off', ...)`.
   */
  detailed: { className: 'detail' },
  /**
   * Dark theme (active = dark, inactive = light, the default). Persisted as `qsp-theme` = `dark` |
   * `light`; with nothing saved it follows the system preference. Adds `dark` to `<html>`; light is
   * the default with no theme class.
   */
  dark: {
    persist: { key: 'qsp-theme', active: 'dark', inactive: 'light' },
    systemActiveQuery: '(prefers-color-scheme: dark)',
    className: 'dark',
  },
} as const satisfies Record<string, ModeDefinition>;

/**
 * Name of a declared site mode.
 */
export type ModeName = keyof typeof MODES;

function isModeName(name: string): name is ModeName {
  return name in MODES;
}

const names = Object.keys(MODES).filter(isModeName);

const state = new Map<ModeName, Ref<boolean>>(
  names.map((name) => [name, ref<boolean>(definition(name).defaultActive ?? false)]),
);

function modeState(name: ModeName): Ref<boolean> {
  const s = state.get(name);
  if (!s) throw new Error('Unknown mode: ' + name);
  return s;
}

function definition(name: ModeName): ModeDefinition {
  return MODES[name];
}

function apply(name: ModeName) {
  const cls = definition(name).className;
  if (!cls || typeof document === 'undefined') return;
  document.documentElement.classList.toggle(cls, modeState(name).value);
}

function readSaved(name: ModeName): boolean | null {
  const persist = definition(name).persist;
  if (!persist) return null;
  try {
    const raw = localStorage.getItem(persist.key);
    if (raw === persist.active) return true;
    if (raw === persist.inactive) return false;
  } catch {
    /* no storage */
  }
  return null;
}

function writeSaved(name: ModeName) {
  const persist = definition(name).persist;
  if (!persist) return;
  try {
    localStorage.setItem(persist.key, modeState(name).value ? persist.active : persist.inactive);
  } catch {
    /* no storage */
  }
}

let initialized = false;

/**
 * Restores saved or system-preferred modes and applies their classes, once.
 */
export function initModes() {
  if (initialized || import.meta.env.SSR || typeof document === 'undefined') return;
  initialized = true;
  for (const name of names) {
    const def = definition(name);
    const saved = readSaved(name);
    if (saved !== null) {
      modeState(name).value = saved;
    } else if (def.systemActiveQuery && window.matchMedia?.(def.systemActiveQuery).matches) {
      modeState(name).value = true;
    }
    apply(name);
  }
}

/**
 * Which edge of a mode change a hook runs on.
 */
export type ModeEdge = 'on' | 'off';

/**
 * Hooks registered per mode and edge, keyed `<mode>:<edge>`.
 */
const modeHooks = new Map<string, Array<() => void>>();

function runHooks(name: ModeName, edge: ModeEdge) {
  for (const hook of modeHooks.get(name + ':' + edge) ?? []) hook();
}

function setMode(name: ModeName, value: boolean) {
  const wasActive = modeState(name).value;
  modeState(name).value = value;
  apply(name);
  writeSaved(name);
  if (wasActive !== value) runHooks(name, value ? 'on' : 'off');
}

/**
 * The shared on/off state of one declared site mode: `active` (a boolean), `toggle()` and
 * `set(value)`. Every component that calls it shares the same state.
 */
export function useMode(name: ModeName) {
  function toggle() {
    setMode(name, !modeState(name).value);
  }

  function set(value: boolean) {
    setMode(name, value);
  }

  return reactive({ active: modeState(name), toggle, set });
}

/**
 * Registers a hook that runs whenever the mode `name` turns `edge` (`'on'` or `'off'`), for any
 * declared mode. Returns a function that unregisters it, e.g. on unmount. Example: a page resets
 * its filters and views when Detailed mode turns off with `onModeHook('detailed', 'off', reset)`
 * (Home: picked, metric, view and selected run; Variants: an open details drawer).
 */
export function onModeHook(name: ModeName, edge: ModeEdge, hook: () => void): () => void {
  const key = name + ':' + edge;
  const hooks = modeHooks.get(key) ?? [];
  modeHooks.set(key, hooks);
  hooks.push(hook);
  return () => {
    const i = hooks.indexOf(hook);
    if (i >= 0) hooks.splice(i, 1);
  };
}
