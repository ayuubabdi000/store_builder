import { defineConfig } from "@playwright/test";
import { MAILBOX } from "./letters";
import { OPERATOR } from "./operator";

// Uses the separate test database, and its own ports so that a running copy is left alone.
const mongo = "127.0.0.1:27018/?directConnection=true";
const origin = "http://localhost:3100";

export const settings = {
  APP_ENV: "test",
  MONGODB_URI: `mongodb://sb_app:local-only@${mongo}`,
  MONGODB_ADMIN_URI: `mongodb://sb_migrate:local-only@${mongo}`,
  MONGODB_DATABASE: "store_builder_test",
  WORKSPACE_ORIGIN: origin,
  PREVIEW_ORIGIN: "http://preview.localhost:8101",
  // Named here so that a test never uses, or pays for, a real service from .env.
  CODING_MODEL_PROVIDER: "stand_in",
  IMAGE_MODEL_PROVIDER: "stand_in",
  SEEING_MODEL_PROVIDER: "stand_in",
  MARKETPLACE_PROVIDER: "fake",
  DEPLOYMENT_PROVIDER: "fake",
  PUBLIC_API_URL: "http://127.0.0.1:8100",
  PAYMENT_PROVIDER: "pretend",
  LANGUAGES: "en,so",
  OPERATOR_ACCOUNT: OPERATOR.email,
  OPERATOR_SECRET: OPERATOR.secret,
  ACCOUNT_SECRET: "only-for-tests-only-for-tests-only-for-tests",
  MAIL_PROVIDER: "pretend",
  MAIL_FOLDER: MAILBOX,
};

export default defineConfig({
  testDir: ".",
  testIgnore: ["one-text.spec.ts", "example.spec.ts", "visitors.spec.ts", "receipts.spec.ts", "discounts.spec.ts", "shopping.spec.ts", "selling.spec.ts", "buying.spec.ts", "help.spec.ts", "speed.spec.ts", "order.spec.ts", "accessibility.spec.ts", "menu.spec.ts", "closing.spec.ts", "account.spec.ts", "plan.spec.ts", "trust.spec.ts", "operator.spec.ts", "sign-up.spec.ts", "traffic.spec.ts"], // they need published.config.ts
  timeout: 45_000,
  workers: 1,
  // On GitHub, a failure is also written beside the run, where it can be read without the log.
  reporter: process.env.CI ? [["list"], ["github"]] : "list",
  use: { baseURL: origin, channel: "chrome", trace: "retain-on-failure" },
  webServer: [
    {
      command:
        "uv run --directory ../../apps/api python -m tests.reset_database && " +
        "uv run --directory ../../apps/api python -m migrations.run && " +
        "uv run --directory ../../apps/api uvicorn store_builder.app:create_app --factory --timeout-keep-alive 75 --port 8100",
      url: "http://127.0.0.1:8100/health",
      env: settings,
    },
    {
      // Started after the API, which prepares the database.
      command: "uv run --directory ../../apps/api python -m store_builder.jobs.worker",
      wait: { stderr: /worker started/ },
      env: settings,
    },
    {
      command:
        "uv run --directory ../../apps/api uvicorn store_builder.previews.gateway:create_gateway --factory --timeout-keep-alive 75 --port 8101",
      url: "http://127.0.0.1:8101/_health",
      env: settings,
    },
    {
      // The production build, because that is what people use. API_URL is fixed when it is built.
      command:
        "npm --prefix ../../apps/workspace run build && " +
        "npm --prefix ../../apps/workspace run start -- --port 3100",
      url: `${origin}/sign-in`,
      timeout: 120_000,
      env: { API_URL: "http://127.0.0.1:8100", PREVIEW_ORIGIN: settings.PREVIEW_ORIGIN, LANGUAGES: "en,so", LEGAL_DRAFTS: "show", OPERATOR_NAME: "Test Operator", OPERATOR_COUNTRY: "Testland", OPERATOR_EMAIL: "operator@example.com", NEXT_TELEMETRY_DISABLED: "1", NEXT_DIST_DIR: ".next/e2e" },
    },
  ],
});
