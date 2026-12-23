import { defineConfig } from '@playwright/test';

const port = 4190;

export default defineConfig({
  testDir: './tests-product',
  timeout: 45000,
  use: {
    baseURL: `http://127.0.0.1:${port}`,
    headless: true,
    trace: 'retain-on-failure',
  },
  webServer: {
    command: `node node_modules/serve/build/main.js out -l tcp://127.0.0.1:${port} --no-port-switching`,
    url: `http://127.0.0.1:${port}`,
    timeout: 15000,
  },
});
