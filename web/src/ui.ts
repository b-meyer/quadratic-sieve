/**
 * Shared Tailwind Plus (Application UI) class strings, so every page and component uses the same
 * card, heading, button, badge and tab recipes.
 */

/** Card panel: white/panel surface, 8px radius, 1px ring, subtle shadow. */
export const CARD = "rounded-lg bg-panel shadow-card ring-1 ring-line dark:ring-white/10";
export const CARD_PAD = CARD + " p-5 sm:p-6";
/** Card section header (title + description on a divided strip), Tailwind Plus card headings. */
export const CARD_HEAD = "flex flex-wrap items-start gap-x-4 gap-y-3 border-b border-line px-5 py-4 sm:px-6";
export const CARD_TITLE = "text-base font-semibold text-fg";
export const CARD_SUB = "mt-1 text-sm text-dim";
export const CARD_BODY = "px-5 py-5 sm:px-6";

/** Page heading block. */
export const PAGE_TITLE = "text-2xl font-semibold tracking-tight text-fg sm:text-3xl";

/** Secondary button with a leading icon (Refresh / theme). */
export const BTN_ICON = "inline-flex items-center gap-x-1.5";

/** Status pill (Tailwind Plus rounded-full badge with dot). */
export const PILL = "inline-flex items-center gap-x-1.5 rounded-full px-2.5 py-1 text-xs font-medium font-mono ring-1 ring-inset";
export const PILL_NEUTRAL = PILL + " bg-elev-2 text-dim ring-line";
export const PILL_OK = PILL + " bg-pass-bg text-pass ring-pass/20";
export const PILL_BAD = PILL + " bg-fail-bg text-fail ring-fail/20";
export const PILL_WARN = PILL + " bg-xfail-bg text-xfail ring-xfail/20";
export const PILL_ACCENT = PILL + " bg-accent-soft text-accent ring-accent/20";

/** Underline tabs (Tailwind Plus tabs with underline). */
export const TABS = "-mb-px flex gap-x-6 overflow-x-auto";
export const TAB = "inline-flex items-center gap-x-1.5 whitespace-nowrap border-b-2 px-1 py-3 text-sm font-medium !bg-transparent !shadow-none !rounded-none";
export const TAB_ON = TAB + " border-accent !text-accent";
export const TAB_OFF = TAB + " border-transparent !text-dim hover:border-line hover:!text-fg";
