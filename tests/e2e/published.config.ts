/** The journeys that need a store which is really published, on the server's own program for shops. */

import { defineConfig } from "@playwright/test";
import base from "./playwright.config";

const shops = "http://shops.localhost:8103";
const settings = {
  DEPLOYMENT_PROVIDER: "server",
  SHOPS_ORIGIN: shops,
  SHOPS_ADDRESS: "http://127.0.0.1:8103",
};
const programs = [base.webServer ?? []].flat();
const [api, ...others] = programs.map((one) => ({ ...one, env: { ...one.env, ...settings } }));

export default defineConfig({
  ...base,
  testMatch: ["order.spec.ts", "accessibility.spec.ts"],
  testIgnore: [],
  webServer: [
    api!,
    {
      command:
        "uv run --directory ../../apps/api uvicorn store_builder.deployments.gateway:create_shops --factory --port 8103",
      url: "http://127.0.0.1:8103/_health",
      env: api!.env,
    },
    ...others,
  ],
});
