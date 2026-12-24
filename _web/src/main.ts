import { createSSGApp } from '@quickwire/qssg';
import { routes } from 'vue-router/auto-routes';
import App from './App.vue';
import './styles/main.css';
import { initModes } from './useModes';

// Resolve the mode classes on <html> before the app is created and renders or hydrates.
initModes();

export const createApp = createSSGApp(App, {
  routes,
  scrollBehavior(to, _from, savedPosition) {
    if (savedPosition) return savedPosition;
    // In-page anchors are plain links: leave the scrolling to the browser.
    if (to.hash) return false;
    return { top: 0 };
  },
});
