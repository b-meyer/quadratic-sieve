import { onMounted, ref } from 'vue';

export type Theme = 'dark' | 'light';

const KEY = 'qsp-theme';
const theme = ref<Theme>('dark');

function apply(t: Theme) {
  if (typeof document === 'undefined') return;
  document.documentElement.setAttribute('data-theme', t);
}

export function useTheme() {
  onMounted(() => {
    let saved: Theme | null = null;
    try {
      const raw = localStorage.getItem(KEY);
      if (raw === 'dark' || raw === 'light') saved = raw;
    } catch {
      /* no storage */
    }
    if (saved === 'dark' || saved === 'light') {
      theme.value = saved;
    } else if (window.matchMedia?.('(prefers-color-scheme: light)').matches) {
      theme.value = 'light';
    }
    apply(theme.value);
  });

  function toggle() {
    theme.value = theme.value === 'dark' ? 'light' : 'dark';
    apply(theme.value);
    try {
      localStorage.setItem(KEY, theme.value);
    } catch {
      /* no storage */
    }
  }

  return { theme, toggle };
}
