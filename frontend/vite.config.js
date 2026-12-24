import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
  },
  build: {
    rollupOptions: {
      output: {
        // Separate heavy, independent vendor libraries from app routes.
        // React/router stay in one core vendor chunk; Cytoscape and Recharts
        // (plus Recharts-only deps) are isolated so they load on demand.
        manualChunks(id) {
          if (!id.includes('node_modules')) return undefined;
          const path = id.replace(/\\/g, '/');

          if (path.includes('/cytoscape/')) return 'vendor-cytoscape';

          if (
            path.includes('/recharts/') ||
            path.includes('/victory-vendor/') ||
            path.includes('/react-smooth/') ||
            path.includes('/recharts-scale/') ||
            path.includes('/lodash/') ||
            path.includes('/eventemitter3/') ||
            path.includes('/tiny-invariant/') ||
            path.includes('/react-is/') ||
            path.includes('/clsx/')
          ) {
            return 'vendor-recharts';
          }

          if (
            path.includes('/react/') ||
            path.includes('/react-dom/') ||
            path.includes('/scheduler/') ||
            path.includes('/react-router/') ||
            path.includes('/react-router-dom/') ||
            path.includes('/@remix-run/router/')
          ) {
            return 'vendor-react';
          }

          if (path.includes('/axios/')) return 'vendor-axios';
          if (path.includes('/lucide-react/')) return 'vendor-icons';
          return undefined;
        },
      },
    },
  },
  test: {
    environment: 'jsdom',
    globals: true,
    setupFiles: './src/test/setup.js',
    css: false,
    clearMocks: true,
  },
});
