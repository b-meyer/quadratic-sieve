/**
 * Site-wide facts. `vite.config.ts` reads `url` for the sitemap, so the canonical origin lives only
 * here.
 */
export const SITE = {
  /**
   * Site name, used in page titles.
   */
  name: 'QSP',
  /**
   * Production origin: scheme + host, no trailing slash (GitHub Pages). The site itself is served
   * under the /quadratic-sieve/ base path, which the sitemap generator appends after this origin.
   */
  url: 'https://b-meyer.github.io',
} as const;
