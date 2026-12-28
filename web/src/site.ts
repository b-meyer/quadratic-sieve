/**
 * Site-wide facts. `vite.config.ts` reads `url` for the sitemap, so the canonical origin lives only
 * here.
 */
export const SITE = {
  /**
   * Site name, used in page titles.
   */
  name: 'QSP — Quadratic Sieve Portable',
  /**
   * Production origin: scheme + host, no trailing slash.
   */
  url: 'https://www.example.com',
} as const;
