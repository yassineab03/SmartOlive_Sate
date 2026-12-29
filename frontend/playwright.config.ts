import { defineConfig, devices } from '@playwright/test';

const demo = 'http://127.0.0.1:3100';
const gatewayFrontend = 'http://127.0.0.1:3101';
const upstreamStub = 'http://127.0.0.1:3102';
const browser = process.env.PLAYWRIGHT_CHROME_CHANNEL || undefined;

export default defineConfig({
  testDir: './tests',
  use: { trace: 'retain-on-failure' },
  projects: [
    { name: 'bureau', testMatch: ['demo.spec.ts', 'forecasts.spec.ts'], use: { ...devices['Desktop Chrome'], baseURL: demo, channel: browser } },
    { name: 'mobile', testMatch: ['demo.spec.ts', 'forecasts.spec.ts'], use: { ...devices['Pixel 7'], baseURL: demo, channel: browser } },
    { name: 'passerelle simulée', testMatch: ['gateway.spec.ts', 'admin.spec.ts'], use: { baseURL: gatewayFrontend } },
  ],
  webServer: [
    { command: 'npm run start -- --hostname 127.0.0.1 --port 3100', url: demo,
      env: { OLIVESMART_MODE: 'demo', OLIVESMART_ORIGIN: '' } },
    { command: 'node tests/gateway-fixture.mjs', url: upstreamStub },
    { command: 'npm run start -- --hostname 127.0.0.1 --port 3101', url: gatewayFrontend,
      env: { OLIVESMART_MODE: 'gateway', OLIVESMART_ORIGIN: gatewayFrontend, OLIVESMART_GATEWAY_URL: upstreamStub } },
  ],
});
