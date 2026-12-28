import { createSSGApp } from '@quickwire/qssg';
import { routes } from 'vue-router/auto-routes';
import App from './App.vue';
import 'virtual:uno.css';
import './styles/fonts.css';
import { initModes } from './useModes';

// Resolve the mode classes on <html> before the app is created and renders or hydrates.
initModes();

function hashTarget(hash: string): HTMLElement | null {
  if (hash.length < 2 || typeof document === 'undefined') return null;
  let id = hash.slice(1);
  try {
    id = decodeURIComponent(id);
  } catch {
    // Keep the raw fragment when it is not valid percent-encoding.
  }
  return document.getElementById(id);
}

export const createApp = createSSGApp(
  App,
  {
    routes,
    scrollBehavior(to, _from, savedPosition) {
      if (savedPosition) return savedPosition;
      if (hashTarget(to.hash)) {
        // vue-router positions the element itself and ignores scroll-margin-top, so apply the
        // same offset the sections already declare: the sticky header plus 24px.
        const navH =
          Number.parseFloat(
            getComputedStyle(document.documentElement).getPropertyValue('--nav-h'),
          ) || 0;
        return { el: to.hash, top: navH + 24 };
      }
      return { top: 0 };
    },
  },
  ({ isClient }) => {
    if (!isClient) return;
    // In dev the page is rendered on the client after the router's first scroll, so a hash URL
    // opened directly has no target yet at that point. Scroll to it once it has been rendered.
    if (location.hash) {
      let frames = 0;
      const scrollToInitialHash = () => {
        const el = hashTarget(location.hash);
        if (el) el.scrollIntoView({ block: 'start' });
        else if (++frames < 120) requestAnimationFrame(scrollToInitialHash);
      };
      requestAnimationFrame(scrollToInitialHash);
    }
    // Clicking a fragment link whose hash is already in the address does not navigate, so the
    // browser may leave the page where it is. Scroll to that section again.
    document.addEventListener('click', (event) => {
      if (
        event.defaultPrevented ||
        event.button !== 0 ||
        event.metaKey ||
        event.ctrlKey ||
        event.shiftKey ||
        event.altKey
      )
        return;
      const anchor = (event.target as Element | null)?.closest?.('a');
      const href = anchor?.getAttribute('href');
      if (!href || !href.startsWith('#') || href !== location.hash) return;
      hashTarget(href)?.scrollIntoView({ block: 'start' });
    });
  },
);
