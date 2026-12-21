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
   * Production origin: scheme + host, no trailing slash. CHANGEME: the real Static Web App URL.
   */
  url: 'https://qsp.example.com',
} as const;
