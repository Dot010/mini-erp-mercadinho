import { defineConfig } from "@playwright/test";

// Teste de ponta a ponta: liga a API e a tela de verdade e usa um Chrome de verdade.
// Rode com: npm run e2e  (o banco precisa ter o popular_demo com a senha mercadinho-demo)
const chrome = process.env.CHROME_PATH;

export default defineConfig({
  testDir: "e2e",
  testMatch: "**/*.e2e.ts",
  timeout: 30_000,
  retries: process.env.CI ? 1 : 0,
  reporter: process.env.CI ? "github" : "list",
  use: {
    baseURL: "http://localhost:5173",
    trace: "retain-on-failure",
    launchOptions: chrome ? { executablePath: chrome } : {},
  },
  webServer: [
    {
      command: "python manage.py runserver 8000",
      cwd: "..",
      url: "http://localhost:8000/api/health/",
      reuseExistingServer: !process.env.CI,
    },
    {
      command: "npm run dev",
      url: "http://localhost:5173",
      reuseExistingServer: !process.env.CI,
    },
  ],
});
