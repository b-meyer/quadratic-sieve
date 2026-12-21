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
   * Production origin: scheme + host, no trailing slash (the Static Web App default hostname).
   */
  url: 'https://purple-dune-055a73910.5.azurestaticapps.net',
} as const;
