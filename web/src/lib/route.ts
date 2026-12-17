import { onBeforeUnmount, onMounted, ref } from "vue";

export type Page = "metrics" | "algorithm" | "log";
export const PAGES: { id: Page; label: string }[] = [
  { id: "metrics", label: "Metrics" },
  { id: "algorithm", label: "Algorithm" },
  { id: "log", label: "Log" },
];

/**
 * Tiny hash router: `#metrics`, `#metrics/timings`, `#algorithm`, `#algorithm?n=10403&fb=qr`.
 * Page switches push a history entry; parameter updates use replaceState so the back
 * button stays meaningful and a refresh in VS Code's Integrated Browser stays put.
 */
export interface RouteState {
  page: Page;
  sub: string;
  params: Record<string, string>;
}

function parse(): RouteState {
  const raw = window.location.hash.replace(/^#/, "");
  const [path, query = ""] = raw.split("?");
  const [p, sub = ""] = path.split("/");
  const page: Page = p === "algorithm" || p === "log" ? (p as Page) : "metrics";
  const params: Record<string, string> = {};
  new URLSearchParams(query).forEach((v, k) => {
    params[k] = v;
  });
  return { page, sub, params };
}

function format(s: RouteState): string {
  const q = Object.entries(s.params)
    .filter(([, v]) => v !== "")
    .map(([k, v]) => encodeURIComponent(k) + "=" + encodeURIComponent(v))
    .join("&");
  return "#" + s.page + (s.sub ? "/" + s.sub : "") + (q ? "?" + q : "");
}

const state = ref<RouteState>(parse());

export function useRoute() {
  const onHash = () => {
    state.value = parse();
  };
  onMounted(() => window.addEventListener("hashchange", onHash));
  onBeforeUnmount(() => window.removeEventListener("hashchange", onHash));

  /** Switch page (pushes history). */
  function go(page: Page) {
    if (state.value.page === page) return;
    window.location.hash = format({ page, sub: "", params: {} }).slice(1);
  }

  /** Update sub-tab / params of the current page without adding history entries. */
  function patch(sub: string | null, params?: Record<string, string>) {
    const next: RouteState = {
      page: state.value.page,
      sub: sub ?? state.value.sub,
      params: params ?? state.value.params,
    };
    state.value = next;
    window.history.replaceState(null, "", format(next));
  }

  return { route: state, go, patch };
}
