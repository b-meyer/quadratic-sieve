import bundle from 'virtual:qsp-home-data';
import { decodeUiBundle } from '@/lib/uiBundle';
import type { Run, SweepDoc } from '@/metrics';

const decoded = decodeUiBundle(bundle);

/**
 * All recorded verification runs, compiled in at build time for the Home page.
 */
export const homeRuns: Run[] = decoded.doc.runs ?? [];

/**
 * Full warm sweep (with stage timings and parity counters), compiled in at build time.
 */
export const homeSweep: SweepDoc | null = decoded.sweep ?? null;

/**
 * Quick bench warm sweep, compiled in at build time.
 */
export const homeQuickSweep: SweepDoc | null = decoded.quickSweep ?? null;
