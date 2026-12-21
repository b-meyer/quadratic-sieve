import { createSSGApp } from '@quickwire/qssg';
import { routes } from 'vue-router/auto-routes';
import App from './App.vue';
import { legacyHashTarget } from './lib/legacyHash';
import './styles/main.css';

// A deploy replaces the hashed chunks an open tab still points at; reload once per session to pick
// up the new build instead of leaving a page whose lazy routes fail to load.
if (typeof window !== 'undefined') {
  window.addEventListener('vite:preloadError', (event) => {
    try {
      if (window.sessionStorage.getItem('qsp:preload-reloaded')) return;
      window.sessionStorage.setItem('qsp:preload-reloaded', '1');
    } catch {
      return; // no sessionStorage: do not risk a reload loop
    }
    event.preventDefault();
    window.location.reload();
  });
}

export const createApp = createSSGApp(
  App,
  {
    routes,
    scrollBehavior(to, from, savedPosition) {
      if (savedPosition) return savedPosition;
      if (to.hash) return { el: to.hash, top: 80 };
      // Query-only updates (filters, selected trace) must not jump the page.
      if (to.path === from.path) return false;
      return { top: 0 };
    },
  },
  ({ router, isClient }) => {
    if (!isClient) return;
    // Old bookmarks used hash routes (#algorithm?..., #log?..., #metrics/...): land on the path route.
    router.beforeEach((to) => {
      const legacy = legacyHashTarget(to.hash);
      if (legacy) return legacy;
      // The former /diagnostics page is now Home with Detailed mode on.
      if (to.path.replace(/\/+$/, '') === '/diagnostics')
        return { path: '/', query: { ...to.query, detailed: '1' }, hash: to.hash };
      return true;
    });
  },
);
