import { defineConfig } from '@playwright/test';

export default defineConfig({
  testDir: './tests-product',
  timeout: 45000,
  use: {
    baseURL: 'http://127.0.0.1:3000',
    headless: true,
    trace: 'retain-on-failure',
  },
  webServer: {
    command: 'node node_modules/serve/build/main.js out -l 3000 --no-port-switching',
    url: 'http://127.0.0.1:3000',
    timeout: 15000,
  },
});
