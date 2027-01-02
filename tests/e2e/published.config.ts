/** The journeys that need a store which is really published, and others for which the sign-up limit has no room. */

import { defineConfig } from "@playwright/test";
import base from "./playwright.config";

const shops = "http://shops.localhost:8103";
const settings = {
  DEPLOYMENT_PROVIDER: "server",
  SHOPS_ORIGIN: shops,
  SHOPS_ADDRESS: "http://127.0.0.1:8103",
  MOST_SHOPS: "30", // each journey publishes a store of its own, and they all stay online
};
const programs = [base.webServer ?? []].flat();
const [api, ...others] = programs.map((one) => ({ ...one, env: { ...one.env, ...settings } }));

export default defineConfig({
  ...base,
  testMatch: ["one-text.spec.ts", "example.spec.ts", "visitors.spec.ts", "receipts.spec.ts", "discounts.spec.ts", "shopping.spec.ts", "selling.spec.ts", "buying.spec.ts", "help.spec.ts", "speed.spec.ts", "order.spec.ts", "accessibility.spec.ts", "menu.spec.ts", "closing.spec.ts", "account.spec.ts", "plan.spec.ts", "trust.spec.ts", "operator.spec.ts", "sign-up.spec.ts", "traffic.spec.ts"],
  testIgnore: [],
  webServer: [
    api!,
    {
      command:
        "uv run --directory ../../apps/api uvicorn store_builder.deployments.gateway:create_shops --factory --timeout-keep-alive 75 --port 8103",
      url: "http://127.0.0.1:8103/_health",
      // Only here, because the privacy page of a store exists once there are terms.
      env: { ...api!.env, TERMS_VERSION: "2026-01-01" },
    },
    ...others,
  ],
});
