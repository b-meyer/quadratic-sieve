import { ref } from 'vue';

/**
 * Detailed mode (header toggle next to the theme switch). Off = the simple Home preset; on = the
 * extra benchmark filters, leaderboard toggles and the expanded testing sections on Home.
 * Deliberately not persisted: every fresh load starts in the simple view.
 */
const detailed = ref(false);

export function useDetailedMode() {
  return { detailed };
}

export function setDetailedMode(v: boolean): void {
  detailed.value = v;
}
