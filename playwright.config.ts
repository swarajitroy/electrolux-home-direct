import { defineConfig } from '@playwright/test';

const frontendPort = process.env.E2E_FRONTEND_PORT ?? '5173';
const backendPort = process.env.E2E_BACKEND_PORT ?? '9000';

export default defineConfig({
  testDir: './tests/e2e',
  retries: 0,
  workers: 1,
  timeout: Number(process.env.E2E_TEST_TIMEOUT ?? 30_000),
  reporter: [['list'], ['junit', { outputFile: 'test-results/e2e-junit.xml' }]],
  use: {
    baseURL: `http://127.0.0.1:${frontendPort}`,
    actionTimeout: Number(process.env.E2E_ACTION_TIMEOUT ?? 10_000),
    navigationTimeout: Number(process.env.E2E_NAVIGATION_TIMEOUT ?? 15_000),
  },
  webServer: [
    {
      command: 'bash tests/e2e/support/start-backend.sh',
      cwd: '.',
      env: { E2E_BACKEND_PORT: backendPort },
      url: `http://127.0.0.1:${backendPort}/health`,
      reuseExistingServer: false,
      timeout: 180_000,
      stdout: 'pipe',
      stderr: 'pipe',
    },
    {
      cwd: 'frontend',
      command: `npm run dev -- --host 127.0.0.1 --port ${frontendPort} --strictPort`,
      env: { BACKEND_PORT: backendPort },
      url: `http://127.0.0.1:${frontendPort}`,
      reuseExistingServer: false,
      timeout: 180_000,
      stdout: 'pipe',
      stderr: 'pipe',
    },
  ],
});
