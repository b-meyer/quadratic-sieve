import { createSSGApp } from '@quickwire/qssg';
import { routes } from 'vue-router/auto-routes';
import App from './App.vue';
import { legacyHashTarget } from './lib/legacyHash';
import './styles/main.css';

export const createApp = createSSGApp(
  App,
  {
    routes,
    scrollBehavior(to, from, savedPosition) {
      if (savedPosition) return savedPosition;
      // Query-only updates (filters, selected trace) must not jump the page.
      if (to.path === from.path) return false;
      return { top: 0 };
    },
  },
  ({ router, isClient }) => {
    if (!isClient) return;
    // Old bookmarks used hash routes (#algorithm?..., #log?..., #metrics/...): land on the path route.
    router.beforeEach((to) => legacyHashTarget(to.hash) ?? true);
  },
);
