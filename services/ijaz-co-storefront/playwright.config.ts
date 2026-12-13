import { defineConfig, devices } from '@playwright/test';
export default defineConfig({
  testDir: './tests/system', globalSetup: './tests/system/fixtures/auth.setup.ts', fullyParallel: false, workers: 1,
  timeout: 45000, expect: { timeout: 15000 }, retries: 0,
  outputDir: '../../reports/testing/browser-artifacts',
  reporter: [['list'], ['html', { outputFolder: '../../reports/testing/browser-report', open: 'never' }], ['junit', { outputFile: '../../reports/testing/system.xml' }]],
  use: { baseURL:'http://127.0.0.1:18766', trace:'retain-on-failure', screenshot:'only-on-failure' },
  projects:[
    {name:'chromium',use:{...devices['Desktop Chrome'],viewport:{width:1440,height:1000}}},
    {name:'firefox',testIgnore:'**/performance/**',use:{...devices['Desktop Firefox'],viewport:{width:1440,height:1000}}},
    {name:'webkit',testIgnore:'**/performance/**',use:{...devices['Desktop Safari'],viewport:{width:1440,height:1000}}}
  ],
  webServer:[
    { command:'python ../../scripts/start_system_api.py', url:'http://127.0.0.1:18765/api/products', reuseExistingServer:false, timeout:90000 },
    { command:'npm run dev -- --hostname 127.0.0.1 --port 18766', url:'http://127.0.0.1:18766/login', reuseExistingServer:false, timeout:120000, env:{API_PROXY_TARGET:'http://127.0.0.1:18765',NEXT_PUBLIC_API_BASE_URL:''} }
  ]
});
