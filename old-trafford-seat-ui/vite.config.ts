import { defineConfig } from 'vite';

export default defineConfig({
  server: {
    port: 3010,
    host: '0.0.0.0',
    allowedHosts: true,
  },
  preview: {
    port: 3010,
    host: '0.0.0.0',
    allowedHosts: true,
  },
});
