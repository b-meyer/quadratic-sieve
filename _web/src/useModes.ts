import { onMounted, reactive, ref, type Ref } from 'vue';

/**
 * Declares one site mode. Every mode is a shared on/off flag; persistence, a system-preference
 * fallback and a root-element attribute are optional and driven entirely by this declaration.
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
   * Attribute on `<html>` kept in sync with the mode once the app has mounted.
   */
  attribute?: {
    name: string;
    active: string;
    inactive: string;
  };
}

/**
 * Every site mode, declared once. Add a mode by adding an entry here and calling `useMode` with its
 * name; no new hook is needed.
 */
const MODES = {
  /**
   * Detailed view. Not persisted: every fresh load starts in the simple view.
   */
  detailed: {},
  /**
   * Light theme (active = light, inactive = dark, the default). Persisted as `qsp-theme` = `light`
   * | `dark`; with nothing saved it follows the system preference.
   */
  light: {
    persist: { key: 'qsp-theme', active: 'light', inactive: 'dark' },
    systemActiveQuery: '(prefers-color-scheme: light)',
    attribute: { name: 'data-theme', active: 'light', inactive: 'dark' },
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
  const attr = definition(name).attribute;
  if (!attr || typeof document === 'undefined') return;
  document.documentElement.setAttribute(
    attr.name,
    modeState(name).value ? attr.active : attr.inactive,
  );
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
 * Restores saved or system-preferred modes and applies their attributes, once, after mount.
 */
function initModes() {
  if (initialized || typeof window === 'undefined') return;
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

function setMode(name: ModeName, value: boolean) {
  modeState(name).value = value;
  apply(name);
  writeSaved(name);
}

/**
 * The shared on/off state of one declared site mode: `active` (a boolean), `toggle()` and
 * `set(value)`. Every component that calls it shares the same state.
 */
export function useMode(name: ModeName) {
  onMounted(initModes);

  function toggle() {
    setMode(name, !modeState(name).value);
  }

  function set(value: boolean) {
    setMode(name, value);
  }

  return reactive({ active: modeState(name), toggle, set });
}
