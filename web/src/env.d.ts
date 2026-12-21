/// <reference types="vite-plus/client" />

interface ImportMetaEnv {
  /**
   * Base URL of the public blob container holding qsp-ui-bundle.json / qsp-dataset-full.json
   * (defaults to the site's own /data).
   */
  readonly VITE_DATA_BASE_URL?: string;
}

declare module '*.vue' {
  import type { DefineComponent } from 'vue';
  const component: DefineComponent;
  export default component;
}
