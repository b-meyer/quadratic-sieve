import { onMounted, ref } from "vue";

export type Theme = "dark" | "light";

const KEY = "qsp-theme";
const theme = ref<Theme>("dark");

function apply(t: Theme) {
  document.documentElement.setAttribute("data-theme", t);
}

export function useTheme() {
  onMounted(() => {
    const saved = localStorage.getItem(KEY) as Theme | null;
    if (saved === "dark" || saved === "light") {
      theme.value = saved;
    } else if (window.matchMedia?.("(prefers-color-scheme: light)").matches) {
      theme.value = "light";
    }
    apply(theme.value);
  });

  function toggle() {
    theme.value = theme.value === "dark" ? "light" : "dark";
    apply(theme.value);
    localStorage.setItem(KEY, theme.value);
  }

  return { theme, toggle };
}
